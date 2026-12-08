//! A verified cohort market lives only for one formation process or service job.
use super::{invalid, Action, Input, ObservedOrders, Quote};
use crate::{error::Result, wire};
use serde::Deserialize;
use serde_json::Value;
use std::{collections::{BTreeMap, BTreeSet}, io::{Cursor, Read}, sync::Arc};
use zip::ZipArchive;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Metadata {
    schema: String,
    sessions: Vec<String>,
    symbols: Vec<String>,
    #[serde(default)] scopes: BTreeMap<String, Scope>,
    #[serde(default)] split_quotes: BTreeMap<String,BTreeMap<String,Quote>>,
    #[serde(default)] mark_starts: BTreeMap<String, usize>,
    // Match the legacy Value -> tagged Action decoder for decimal distributions.
    #[serde(deserialize_with = "actions")]
    corporate_actions: Vec<Action>,
}

fn actions<'de, D: serde::Deserializer<'de>>(raw: D) -> std::result::Result<Vec<Action>, D::Error> {
    serde_json::from_value(Value::deserialize(raw)?).map_err(serde::de::Error::custom)
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Scope {
    carriers: Vec<String>,
    target_symbols: Option<Vec<String>>,
}

struct SharedMarket {
    metadata: Metadata,
    quotes: Arc<BTreeMap<String, BTreeMap<String, Quote>>>,
}

fn member<T: serde::de::DeserializeOwned>(zip: &mut ZipArchive<Cursor<Vec<u8>>>, name: &str) -> Result<T> {
    let mut file = zip.by_name(name).map_err(|_| invalid())?;
    let mut data = Vec::new();
    file.read_to_end(&mut data).map_err(|_| invalid())?;
    serde_json::from_slice(&data).map_err(|_| invalid())
}

#[cfg(test)]
thread_local! { pub(super) static DECODES: std::cell::Cell<usize> = const { std::cell::Cell::new(0) }; }

impl SharedMarket {
    fn decode(bytes: Vec<u8>) -> Result<Self> {
        #[cfg(test)]
        DECODES.set(DECODES.get() + 1);
        let mut zip = ZipArchive::new(Cursor::new(bytes)).map_err(|_| invalid())?;
        let mut metadata: Metadata = member(&mut zip, "metadata.json")?;
        if metadata.schema != "qr-trend-market-v1" || metadata.sessions.len() < 2
            || !metadata.sessions.windows(2).all(|w| w[0] < w[1])
            || !metadata.symbols.windows(2).all(|w| w[0] < w[1])
            || zip.len() != metadata.symbols.len() + 1 { return Err(invalid()); }
        let mut days: Vec<BTreeMap<String, Quote>> = (0..metadata.sessions.len()).map(|_| BTreeMap::new()).collect();
        for (i, symbol) in metadata.symbols.iter().enumerate() {
            let rows: Vec<(usize, Quote)> = member(&mut zip, &i.to_string())?;
            for (day, quote) in rows {
                if quote.opening_halt != Some(quote.valuation_only) || quote.full_session_halt.is_none()
                    || (quote.full_session_halt == Some(true) && !quote.valuation_only)
                    || days.get_mut(day).ok_or_else(invalid)?.insert(symbol.clone(), quote).is_some() {
                    return Err(invalid());
                }
            }
        }
        for (day, quotes) in std::mem::take(&mut metadata.split_quotes) {
            let i = metadata.sessions.binary_search(&day).map_err(|_| invalid())?;
            for (symbol, quote) in quotes {
                let split = metadata.corporate_actions.iter().any(|event| matches!(event,
                    Action::Split { symbol: s, ex_date, .. } if s==&symbol && ex_date==&day));
                if !split || !super::positive(quote.close) || days[i].insert(symbol,quote).is_some() {
                    return Err(invalid());
                }
            }
        }
        let quotes = Arc::new(metadata.sessions.iter().cloned().zip(days).collect());
        Ok(Self { metadata, quotes })
    }

    fn bind(&self, parameters: Value, carriers: &Value) -> Result<ObservedOrders> {
        let scope_contract = carriers.as_str().map(|key| self.metadata.scopes.get(key).ok_or_else(invalid)).transpose()?;
        let names: Vec<String> = match scope_contract {
            Some(scope) => scope.carriers.clone(),
            None => serde_json::from_value(carriers.clone()).map_err(|_| invalid())?,
        };
        let scope: BTreeSet<_> = names.iter().cloned().collect();
        if scope.is_empty() || scope.len() != names.len()
            || scope.iter().any(|s| self.metadata.symbols.binary_search(s).is_err())
            || self.quotes.values().any(|q| !scope.iter().any(|s| q.contains_key(s)))
            || !wire::fields(&parameters, &["schema", "initial_cash", "delay", "slippage_bps",
                "opening_policy", "opening_buy_allocation", "targets"]) { return Err(invalid()); }
        let mut input: Input = serde_json::from_value(parameters).map_err(|_| invalid())?;
        input.sessions = self.metadata.sessions.clone();
        input.quotes = self.quotes.clone();
        let target_marks: Option<BTreeMap<String,usize>> = scope_contract.and_then(|s| s.target_symbols.as_ref())
            .map(|symbols| -> Result<_> {
                if names.len() != 1 || symbols.is_empty() { return Err(invalid()); }
                symbols.iter().map(|s| Ok((s.clone(), *self.metadata.mark_starts.get(s).ok_or_else(invalid)?))).collect()
            }).transpose()?;
        input.corporate_actions = self.metadata.corporate_actions.iter().filter(|event| {
            let symbol = match event { Action::Split { symbol, .. } | Action::CashDividend { symbol, .. } => symbol };
            target_marks.as_ref().map_or_else(||scope.contains(symbol), |m|m.contains_key(symbol))
        }).cloned().collect();
        input.cash_target_marks = target_marks;
        input.carriers = Some(scope);
        ObservedOrders::checked(input)
    }
}

#[derive(Default)]
pub(crate) struct MarketCache {
    // The byte count is checked even on a cache hit.
    entries: BTreeMap<String, (usize, SharedMarket)>,
}

impl MarketCache {
    pub(crate) fn bind(&mut self, binding: &Value, read: impl FnOnce(&Value) -> Result<Vec<u8>>) -> Result<ObservedOrders> {
        if !wire::fields(binding, &["schema","market_ref","carriers","account"])
            || binding["schema"] != "qr-trend-orders-v2" { return Err(invalid()); }
        let reference = &binding["market_ref"];
        let sha = wire::text(reference, "sha256");
        let size = reference["bytes"].as_u64().ok_or_else(invalid)?;
        if !wire::fields(reference, &["sha256","bytes"]) || !wire::digest(sha) || size == 0 { return Err(invalid()); }
        let entry = match self.entries.entry(sha.to_owned()) {
            std::collections::btree_map::Entry::Vacant(slot) => {
                let bytes = read(reference)?;
                if bytes.len() as u64 != size || wire::sha256(&bytes) != sha { return Err(invalid()); }
                slot.insert((bytes.len(), SharedMarket::decode(bytes)?))
            }
            std::collections::btree_map::Entry::Occupied(slot) => slot.into_mut(),
        };
        if entry.0 as u64 != size { return Err(invalid()); }
        let mut input = entry.1.bind(binding["account"].clone(), &binding["carriers"])?;
        input.0.shared_market_ref = Some(reference.clone());
        Ok(input)
    }
}
