//! Frozen 2020 T43 native signal and cash/share-account engineering adapter.
//!
//! This path forms every target from verified source history and each account
//! builds orders from its own holdings. It never reads old orders or targets.
//! It is not registered, independently audited or signed by the service.
use crate::{aer_blas::AerBlas, error::{Error, Result}, trend_replay::{self, DeclaredPolicy},
            trend_signal_t43::{self, Arm, SYMBOLS}, wire};
use bytes::Bytes;
use chrono::{Duration, NaiveDate};
use parquet::{file::reader::{FileReader, SerializedFileReader}, record::{Field,Row}};
use serde_json::{json, Map, Value};
use std::{collections::{BTreeMap, BTreeSet},fs,path::Path};

const QUOTES: &str = "ae9212a1ba12a01f1c858452fe145e38c5d0ed4a398ef88cf00c0b2a39ff5be0";
const RUNTIME: &str = "9b476f1c8bfe8a5f7e9fb3d6c3f4471a177598a39f0a3c01b2744d1e707de03e";
const ADMISSION: &str = "01dd0a1b97675b245b15d555010fc1e3d2a6f70afe49c405f35ca24333450ef9";
const EVENTS: &str = "09d3d85a5d0ad7afce61d64805058fd19aa36e539f00998635d182b421a31de9";

fn bad() -> Error { Error::bad("t43_frozen_account_invalid") }
fn known(path: &Path, digest: &str, size: usize) -> Result<Vec<u8>> {
    let bytes = fs::read(path).map_err(|_| bad())?;
    if bytes.len() != size || wire::sha256(&bytes) != digest { return Err(bad()); }
    Ok(bytes)
}
fn field<'a>(row: &'a Row, key: &str) -> Result<&'a Field> {
    row.get_column_iter().find_map(|(name,value)| (name == key).then_some(value)).ok_or_else(bad)
}
fn number(row: &Row, key: &str) -> Result<f64> {
    match field(row,key)? { Field::Double(v) if v.is_finite() => Ok(*v), _ => Err(bad()) }
}
fn optional(row: &Row, key: &str) -> Result<Option<f64>> {
    match field(row,key)? {
        Field::Null => Ok(None), Field::Double(v) if v.is_finite() => Ok(Some(*v)), _ => Err(bad()),
    }
}
fn date(row: &Row) -> Result<String> {
    let Field::Long(nanos) = field(row,"trade_date")? else { return Err(bad()); };
    const DAY: i64 = 86_400_000_000_000;
    if nanos % DAY != 0 { return Err(bad()); }
    Ok(NaiveDate::from_ymd_opt(1970,1,1).ok_or_else(bad)?
        .checked_add_signed(Duration::days(nanos/DAY)).ok_or_else(bad)?.to_string())
}
fn text<'a>(value: &'a Value, key: &str) -> Result<&'a str> {
    value.get(key).and_then(Value::as_str).filter(|s| !s.is_empty()).ok_or_else(bad)
}
fn ratio(value: &Value, key: &str) -> Result<String> {
    match value.get(key).ok_or_else(bad)? {
        Value::String(s) if !s.is_empty() => Ok(s.clone()),
        Value::Number(n) => Ok(n.to_string()),
        _ => Err(bad()),
    }
}

/// Form from the pinned raw market, then independently start one selected
/// account from 100,000 cash. Only the three original cost/delay scenarios
/// and the 2020 cohort are supported. No historical result is an input.
pub fn account(quotes_path: &Path, runtime_path: &Path, admission_path: &Path, events_path: &Path,
               arm: Arm, scenario: &str, blas: &AerBlas) -> Result<Value> {
    let (delay,bps) = match scenario {
        "normal" => (1,5.0), "cost" => (1,10.0), "delay" => (2,5.0),
        _ => return Err(Error::bad("unsupported_t43_scenario")),
    };
    let market = trend_signal_t43::load_frozen(quotes_path,runtime_path,admission_path)?;
    let formed = trend_signal_t43::form(&market,arm,blas)?;
    let runtime = wire::parse(&known(runtime_path,RUNTIME,21_063)?)?;
    let admission = wire::parse(&known(admission_path,ADMISSION,21_627)?)?;
    if runtime["sources"]["quotes"]["sha256"] != QUOTES || runtime["sources"]["events"]["sha256"] != EVENTS
        || admission["runtime_ref"]["sha256"] != RUNTIME { return Err(bad()); }
    let admitted: BTreeSet<_> = admission["ready_symbols"].as_array().ok_or_else(bad)?.iter()
        .map(|v| v.as_str().ok_or_else(bad)).collect::<Result<_>>()?;
    let dates: Vec<String> = formed.dates.iter().map(ToString::to_string).collect();
    let sessions: BTreeSet<_> = dates.iter().map(String::as_str).collect();
    if sessions.len() != 243 { return Err(bad()); }
    let raw = known(quotes_path,QUOTES,12_788_561)?;
    let reader = SerializedFileReader::new(Bytes::from(raw)).map_err(|_| bad())?;
    if reader.metadata().file_metadata().num_rows() != 160_494 { return Err(bad()); }
    let mut quotes: BTreeMap<String,BTreeMap<String,Value>> = BTreeMap::new();
    for row in reader.get_row_iter(None).map_err(|_| bad())? {
        let row = row.map_err(|_| bad())?;
        let Field::Bool(yes) = field(&row,"source_admitted")? else { return Err(bad()); };
        if !yes { continue; }
        let Field::Str(symbol) = field(&row,"ts_code")? else { return Err(bad()); };
        if !admitted.contains(symbol.as_str()) { continue; }
        let day = date(&row)?;
        if !sessions.contains(day.as_str()) { continue; }
        let Field::Bool(valuation_only) = field(&row,"valuation_only")? else { return Err(bad()); };
        let quote = json!({"open":number(&row,"open")?,"close":number(&row,"close")?,
            "high":number(&row,"high")?,"low":number(&row,"low")?,"pre_close":number(&row,"pre_close")?,
            "volume":number(&row,"volume_shares")?,"valuation_only":valuation_only,
            "up_limit":optional(&row,"up_limit")?,"down_limit":optional(&row,"down_limit")?});
        if quotes.entry(day).or_default().insert(symbol.clone(),quote).is_some() { return Err(bad()); }
    }
    if quotes.len() != dates.len() { return Err(bad()); }
    let raw_events = wire::parse(&known(events_path,EVENTS,43_064)?)?;
    let mut events = Vec::new();
    for event in raw_events.as_array().ok_or_else(bad)? {
        let symbol = text(event,"symbol")?;
        if !admitted.contains(symbol) { continue; }
        let kind = text(event,"kind")?;
        let ex = text(event,"ex_date")?;
        let item = match kind {
            "split" => json!({"kind":"split","symbol":symbol,"ex_date":ex,
                "basis":{"ratio":ratio(event,"share_ratio")?,"rounding":text(event,"rounding")?}}),
            "cash_dividend" => {
                let basis = match event.get("entitlement_basis") {
                    None | Some(Value::Null) => Value::Null,
                    Some(value) => {
                        if value["status"] != "confirmed" || value["effective_date"] != ex { return Err(bad()); }
                        json!({"ratio":ratio(value,"ratio")?,"rounding":text(value,"rounding")?})
                    },
                };
                json!({"kind":"cash_dividend","symbol":symbol,"ex_date":ex,
                    "record_date":text(event,"record_date")?,"pay_date":text(event,"pay_date")?,
                    "cash_per_share":event["cash_per_share"],"entitlement_basis":basis})
            },
            _ => return Err(Error::bad("unsupported_t43_corporate_action")),
        };
        events.push(item);
    }
    let mut target_sequence = BTreeMap::new();
    let mut target_map = Map::new();
    for (day,weights) in dates.iter().zip(&formed.targets) {
        let sequence: Vec<_> = SYMBOLS.iter().zip(weights).map(|(s,v)| ((*s).to_owned(),*v)).collect();
        let targets: BTreeMap<_,_> = sequence.iter().cloned().collect();
        target_map.insert(day.clone(),serde_json::to_value(targets).map_err(|_| bad())?);
        target_sequence.insert(day.clone(),sequence);
    }
    let rebalance = formed.decisions.iter().map(|d| d.date.to_string()).collect();
    let input = json!({"schema":"qr-trend-v2-close-targets-v1","initial_cash":100_000.0,
        "delay":delay,"slippage_bps":bps,"sessions":dates,"quotes":quotes,"targets":target_map,
        "corporate_actions":events});
    trend_replay::from_declared_policy(input,DeclaredPolicy {scenario:scenario.to_owned(),
        targets:target_sequence,rebalance})
}
