//! Independent source reload and ledger audit for the frozen T43 2020 sample.
//!
//! This reader is separate from the account adapter. It validates actual raw
//! objects, projects only executable-session quotes, then reconstructs cash,
//! positions, orders, actions and NAV from persisted tables. It does not
//! independently implement the T43 selection/risk signal or issue a signature.
use crate::{error::{Error, Result}, trend_replay, trend_signal_source::{SourceProjection, SourceQuote}, wire};
use bytes::Bytes;
use chrono::{Duration, NaiveDate};
use parquet::{file::reader::{FileReader, SerializedFileReader},record::{Field,Row}};
use serde_json::{json,Value};
use std::{collections::{BTreeMap,BTreeSet},fs,path::Path};

const QUOTES: &str = "ae9212a1ba12a01f1c858452fe145e38c5d0ed4a398ef88cf00c0b2a39ff5be0";
const RUNTIME: &str = "9b476f1c8bfe8a5f7e9fb3d6c3f4471a177598a39f0a3c01b2744d1e707de03e";
const ADMISSION: &str = "01dd0a1b97675b245b15d555010fc1e3d2a6f70afe49c405f35ca24333450ef9";
const EVENTS: &str = "09d3d85a5d0ad7afce61d64805058fd19aa36e539f00998635d182b421a31de9";

fn bad() -> Error { Error::bad("t43_independent_source_audit_failed") }
fn read(path: &Path, sha: &str, size: usize) -> Result<Vec<u8>> {
    let bytes=fs::read(path).map_err(|_| bad())?;
    if bytes.len()!=size || wire::sha256(&bytes)!=sha { return Err(bad()); }
    Ok(bytes)
}
fn column<'a>(row: &'a Row,name: &str) -> Result<&'a Field> {
    row.get_column_iter().find_map(|(key,value)| (key==name).then_some(value)).ok_or_else(bad)
}
fn number(row: &Row,name: &str) -> Result<f64> {
    match column(row,name)? { Field::Double(v) if v.is_finite() => Ok(*v), _ => Err(bad()) }
}
fn optional(row: &Row,name: &str) -> Result<Option<f64>> {
    match column(row,name)? { Field::Null => Ok(None),Field::Double(v) if v.is_finite() => Ok(Some(*v)),_ => Err(bad()) }
}
fn date(row: &Row) -> Result<String> {
    let Field::Long(ns)=column(row,"trade_date")? else { return Err(bad()); };
    const DAY: i64=86_400_000_000_000;
    if ns % DAY != 0 { return Err(bad()); }
    Ok(NaiveDate::from_ymd_opt(1970,1,1).ok_or_else(bad)?
        .checked_add_signed(Duration::days(ns/DAY)).ok_or_else(bad)?.to_string())
}

pub fn audit_frozen(book: &Value, quotes_path: &Path, runtime_path: &Path, admission_path: &Path,
                    events_path: &Path, scenario: &str) -> Result<Value> {
    let runtime=wire::parse(&read(runtime_path,RUNTIME,21_063)?)?;
    let admission=wire::parse(&read(admission_path,ADMISSION,21_627)?)?;
    if runtime["sources"]["quotes"]["sha256"]!=QUOTES || runtime["sources"]["events"]["sha256"]!=EVENTS
        || admission["runtime_ref"]["sha256"]!=RUNTIME || admission["status"]!="passed"
        || runtime["initial_cash"]!=100_000.0 { return Err(bad()); }
    let sessions: Vec<String>=runtime["dates"].as_array().ok_or_else(bad)?.iter().map(|x|
        x.as_str().map(str::to_owned).ok_or_else(bad)).collect::<Result<_>>()?;
    if sessions.len()!=243 || sessions.first().map(String::as_str)!=Some("2020-01-02")
        || sessions.last().map(String::as_str)!=Some("2020-12-31")
        || !sessions.windows(2).all(|x|x[0]<x[1]) { return Err(bad()); }
    let admitted: BTreeSet<_>=admission["ready_symbols"].as_array().ok_or_else(bad)?.iter()
        .map(|x|x.as_str().ok_or_else(bad)).collect::<Result<_>>()?;
    let days: BTreeSet<_>=sessions.iter().map(String::as_str).collect();
    let raw=read(quotes_path,QUOTES,12_788_561)?;
    let reader=SerializedFileReader::new(Bytes::from(raw)).map_err(|_| bad())?;
    if reader.metadata().file_metadata().num_rows()!=160_494 { return Err(bad()); }
    let mut quotes=BTreeMap::<String,BTreeMap<String,SourceQuote>>::new();
    for row in reader.get_row_iter(None).map_err(|_| bad())? {
        let row=row.map_err(|_| bad())?;
        let Field::Bool(accepted)=column(&row,"source_admitted")? else { return Err(bad()); };
        if !accepted { continue; }
        let Field::Str(symbol)=column(&row,"ts_code")? else { return Err(bad()); };
        if !admitted.contains(symbol.as_str()) { continue; }
        let day=date(&row)?;
        if !days.contains(day.as_str()) { continue; }
        let Field::Bool(valuation_only)=column(&row,"valuation_only")? else { return Err(bad()); };
        let quote=SourceQuote {open:number(&row,"open")?,close:number(&row,"close")?,
            high:number(&row,"high")?,low:number(&row,"low")?,pre_close:number(&row,"pre_close")?,
            volume:number(&row,"volume_shares")?,valuation_only:*valuation_only,
            up_limit:optional(&row,"up_limit")?,down_limit:optional(&row,"down_limit")?};
        if quotes.entry(day).or_default().insert(symbol.clone(),quote).is_some() { return Err(bad()); }
    }
    if quotes.len()!=sessions.len() { return Err(bad()); }
    let raw=wire::parse(&read(events_path,EVENTS,43_064)?)?;
    let first=sessions.first().ok_or_else(bad)?.as_str();
    let last=sessions.last().ok_or_else(bad)?.as_str();
    let mut events=Vec::new();
    for event in raw.as_array().ok_or_else(bad)? {
        let symbol=event["symbol"].as_str().ok_or_else(bad)?;
        if !admitted.contains(symbol) { continue; }
        let ex=event["ex_date"].as_str().ok_or_else(bad)?;
        let overlaps=match event["kind"].as_str().ok_or_else(bad)? {
            "split" => first<=ex && ex<=last,
            "cash_dividend" => ex<=last && event["pay_date"].as_str().ok_or_else(bad)? >= first,
            _ => return Err(Error::bad("unsupported_t43_audit_event")),
        };
        if overlaps { events.push(event.clone()); }
    }
    let source=SourceProjection {sessions,quotes,series:Vec::new(),events:Value::Array(events)};
    let result=trend_replay::audit::audit_verified_source(book,&source,"cash_start_2020",scenario)?;
    Ok(json!({"schema":"qr-t43-independent-ledger-audit-v1","status":"passed",
        "account_audit":result,"source":{"quotes_sha256":QUOTES,"runtime_sha256":RUNTIME,
            "admission_sha256":ADMISSION,"events_sha256":EVENTS},
        "limitations":["no independent signal rederivation", "2020 corporate actions are zero-entitlement in the tested account",
                       "not a service signature or live/PIT qualification"]}))
}
