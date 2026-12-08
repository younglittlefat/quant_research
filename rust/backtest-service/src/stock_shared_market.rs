//! Fixed-width little-endian daily rows, chunked by security. Only the
//! parameters and targets are per account. Quote matrices have one owner.
use crate::{
    error::{Error, Result},
    stock_cash_account::{Input, Quote, StockInstrument, StockTrendMarket},
    wire,
};
use serde::Deserialize;
use serde_json::{json, Value};
use std::{
    collections::{BTreeMap, BTreeSet},
    io::{Cursor, Read},
    sync::Arc,
};
use zip::ZipArchive;

const STRIDE: usize = 74; // nine f64 and two status bytes
const CHUNK: usize = 64;
fn invalid() -> Error {
    Error::bad("invalid_trend_stock_market")
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Metadata {
    schema: String,
    sessions: Vec<String>,
    codes: Vec<String>,
    instruments: Vec<StockInstrument>,
    delisted: BTreeMap<String, String>,
    actions: Value,
    action_issues: Value,
    source_ref: Value,
    unlimited_evidence: BTreeMap<String, BTreeMap<String, String>>,
}

struct Shared {
    template: Input,
    bytes: usize,
}

fn member(zip: &mut ZipArchive<Cursor<Vec<u8>>>, name: &str) -> Result<Vec<u8>> {
    let mut bytes = Vec::new();
    zip.by_name(name)
        .map_err(|_| invalid())?
        .read_to_end(&mut bytes)
        .map_err(|_| invalid())?;
    Ok(bytes)
}

impl Shared {
    fn decode(raw: Vec<u8>) -> Result<Self> {
        let bytes = raw.len();
        let mut zip = ZipArchive::new(Cursor::new(raw)).map_err(|_| invalid())?;
        let meta: Metadata =
            serde_json::from_slice(&member(&mut zip, "metadata.json")?).map_err(|_| invalid())?;
        let (days, width) = (meta.sessions.len(), meta.codes.len());
        if meta.schema != "qr-stock-market-v1"
            || !crate::orders_admission::reference(&meta.source_ref)
            || days < 2
            || width == 0
            || meta.instruments.len() != width
            || zip.len() != width.div_ceil(CHUNK) + 1
            || !meta.sessions.windows(2).all(|a| a[0] < a[1])
            || meta.codes.iter().collect::<BTreeSet<_>>().len() != width
            || meta
                .instruments
                .iter()
                .map(|i| i.ledger_id)
                .collect::<BTreeSet<_>>()
                .len()
                != width
            || meta
                .instruments
                .iter()
                .any(|i| !i.face_value.is_finite() || i.face_value <= 0.0)
        {
            return Err(invalid());
        }
        let mut rows: Vec<Vec<Quote>> = (0..days).map(|_| Vec::with_capacity(width)).collect();
        let mut statuses: Vec<Vec<u8>> = (0..days).map(|_| Vec::with_capacity(width)).collect();
        let mut halts: Vec<Vec<u8>> = (0..days).map(|_| Vec::with_capacity(width)).collect();
        for first in (0..width).step_by(CHUNK) {
            let count = CHUNK.min(width - first);
            let raw = member(&mut zip, &format!("quotes/{first}.bin"))?;
            if raw.len() != days.checked_mul(count * STRIDE).ok_or_else(invalid)? {
                return Err(invalid());
            }
            for (idx, row) in raw.chunks_exact(STRIDE).enumerate() {
                let (day, code) = (idx / count, first + idx % count);
                let get = |i: usize| -> Result<Option<f64>> {
                    let v = f64::from_le_bytes(row[i * 8..i * 8 + 8].try_into().unwrap());
                    if v.is_infinite() {
                        return Err(invalid());
                    }
                    Ok((!v.is_nan()).then_some(v))
                };
                let q = Quote {
                    open: get(0)?,
                    close: get(3)?,
                    pre_close: get(4)?,
                    volume: get(5)?,
                    adv20: get(6)?,
                    up_limit: get(7)?,
                    down_limit: get(8)?,
                };
                let (high, low) = (get(1)?, get(2)?);
                if high.zip(low).is_some_and(|(h, l)| h < l) {
                    return Err(invalid());
                }
                match row[72] {
                    1 if q
                        .down_limit
                        .zip(q.up_limit)
                        .is_some_and(|(lo, hi)| lo > 0. && hi >= lo) => {}
                    2 if meta
                        .unlimited_evidence
                        .get(&meta.codes[code])
                        .and_then(|m| m.get(&meta.sessions[day]))
                        .is_some_and(|v| !v.trim().is_empty()) => {}
                    0 => {}
                    _ => return Err(invalid()),
                }
                if row[73] > 3 {
                    return Err(invalid());
                }
                halts[day].push(row[73]);
                rows[day].push(q);
                statuses[day].push(row[72]);
            }
        }
        let mut template:Input=serde_json::from_value(json!({
            "opening_clock":"pre_open_v2","valuation_halts":[],"sessions":meta.sessions,"codes":meta.codes,
            "stocks":meta.codes,"quotes":[],"actions":meta.actions,"action_issues":meta.action_issues,
            "suspensions":[],"delisted":meta.delisted,"pauses":{},"targets":[],
            "policy":"formation","start":meta.sessions[0],"end":meta.sessions[days-1],"execution_units":"a_share_board_v1",
            "initial_cash":100000.0,"cost_multiple":1.0,"delay":1,"dividend_income":true,"withdrawal":false,
            "statutory_fixed":true,"slippage_bps":25.0
        })).map_err(|_|invalid())?;
        template.trend_market = Some(Arc::new(StockTrendMarket {
            instruments: meta.instruments,
            actions: std::mem::take(&mut template.actions),
            issues: std::mem::take(&mut template.action_issues),
            delisted: std::mem::take(&mut template.delisted),
            quotes: rows,
            limit_status: statuses,
            halt_status: halts,
        }));
        Ok(Self { template, bytes })
    }
}

#[derive(Default)]
pub(crate) struct Cache {
    entries: BTreeMap<String, Shared>,
}

impl Cache {
    pub(crate) fn bind(
        &mut self,
        binding: &Value,
        read: impl FnOnce(&Value) -> Result<Vec<u8>>,
    ) -> Result<Input> {
        if !wire::fields(
            binding,
            &[
                "schema",
                "market_ref",
                "scenario",
                "targets",
                "slot_limit",
                "start",
                "end",
            ],
        ) || binding["schema"] != "qr-trend-stock-orders-v1"
        {
            return Err(invalid());
        }
        let reference = &binding["market_ref"];
        if !crate::orders_admission::reference(reference) {
            return Err(invalid());
        }
        let sha = wire::text(reference, "sha256");
        let entry = match self.entries.entry(sha.to_owned()) {
            std::collections::btree_map::Entry::Vacant(slot) => {
                let raw = read(reference)?;
                if raw.len() != reference["bytes"].as_u64().unwrap() as usize
                    || wire::sha256(&raw) != sha
                {
                    return Err(invalid());
                }
                slot.insert(Shared::decode(raw)?)
            }
            std::collections::btree_map::Entry::Occupied(slot) => slot.into_mut(),
        };
        if reference["bytes"] != entry.bytes {
            return Err(invalid());
        }
        let mut input = entry.template.clone();
        input.start = wire::text(binding, "start").to_owned();
        input.end = wire::text(binding, "end").to_owned();
        if input.sessions.binary_search(&input.start).is_err()
            || input.sessions.last() != Some(&input.end)
        {
            return Err(invalid());
        }
        input.slot_limit = Some(
            binding["slot_limit"]
                .as_u64()
                .filter(|n| *n > 0)
                .ok_or_else(invalid)? as usize,
        );
        input.targets =
            serde_json::from_value(binding["targets"].clone()).map_err(|_| invalid())?;
        match binding["scenario"].as_str() {
            Some("normal") => {}
            Some("cost") => input.slippage_bps = Some(50.0),
            Some("delay") => input.delay = 2,
            _ => return Err(invalid()),
        }
        Ok(input)
    }
}

pub(crate) fn form_batch(
    packet: &std::path::Path,
    manifest: &std::path::Path,
    digest: &str,
    inspect_books: bool,
) -> Result<()> {
    let raw = std::fs::read(crate::checked_file(manifest)?).map_err(|_| invalid())?;
    if wire::sha256(&raw) != digest {
        return Err(invalid());
    }
    let bindings: Vec<Value> = serde_json::from_slice(&raw).map_err(|_| invalid())?;
    let mut cache = Cache::default();
    let mut orders = Vec::new();
    let mut books = Vec::new();
    for binding in bindings {
        let input = cache.bind(&binding, |_| {
            std::fs::read(crate::checked_file(packet)?).map_err(|_| invalid())
        })?;
        let formed = crate::stock_cash_account::form_orders(&input).map_err(|err| {
                eprintln!("Stock trend formation: {err}");
                invalid()
            })?;
        if inspect_books {
            let book = crate::stock_cash_account::replay_formed_orders(&input, &formed)
                .map_err(|err| { eprintln!("Blind-world ledger: {err}"); invalid() })?;
            books.push(serde_json::to_value(book).map_err(|_| invalid())?);
        }
        orders.push(formed);
    }
    if inspect_books {
        println!("{}", json!({"orders":orders,"books":books}));
    } else {
        println!("{}", serde_json::to_string(&orders).map_err(|_| invalid())?);
    }
    Ok(())
}
