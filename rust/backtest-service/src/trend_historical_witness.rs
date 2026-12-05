//! Engineering replay of selected historical trend accounts from signed targets.
//!
//! The caller authenticates the original plan, account manifest, and table
//! references before invoking this adapter. Historical orders and account
//! outputs are never replay inputs. This does not regenerate strategy signals
//! and is not an admitted service runner.
use crate::{error::{Error, Result}, trend_replay::{self, DeclaredPolicy},
    trend_signal_source::{SourceProjection, SourceQuote}, wire};
use bytes::Bytes;
use chrono::{Duration, NaiveDate};
use parquet::{file::reader::{FileReader, SerializedFileReader}, record::{Field, Row}};
use serde_json::{json, Map, Value};
use std::{collections::{BTreeMap, BTreeSet}, fs, path::Path};

fn bad() -> Error { Error::bad("historical_trend_witness_invalid") }
fn pinned(reference: &Value) -> Result<Vec<u8>> {
    let path = reference["path"].as_str().ok_or_else(bad)?;
    let digest = reference["sha256"].as_str().ok_or_else(bad)?;
    let size = reference["bytes"].as_u64().ok_or_else(bad)?;
    let raw = fs::read(Path::new(path)).map_err(|_| bad())?;
    if !wire::digest(digest) || wire::sha256(&raw) != digest || raw.len() as u64 != size { return Err(bad()); }
    Ok(raw)
}
fn field<'a>(row: &'a Row, name: &str) -> Result<&'a Field> {
    row.get_column_iter().find_map(|(key, value)| (key == name).then_some(value)).ok_or_else(bad)
}
fn number(row: &Row, name: &str) -> Result<f64> {
    match field(row,name)? { Field::Double(v) if v.is_finite() => Ok(*v), _ => Err(bad()) }
}
fn optional(row: &Row, name: &str) -> Result<Option<f64>> {
    match field(row,name)? { Field::Null => Ok(None), Field::Double(v) if v.is_finite() => Ok(Some(*v)), _ => Err(bad()) }
}
fn quote_date(row: &Row) -> Result<String> {
    let Field::Long(ns) = field(row,"trade_date")? else { return Err(bad()); };
    const DAY: i64 = 86_400_000_000_000;
    if ns % DAY != 0 { return Err(bad()); }
    Ok(NaiveDate::from_ymd_opt(1970,1,1).ok_or_else(bad)?
        .checked_add_signed(Duration::days(ns/DAY)).ok_or_else(bad)?.to_string())
}
fn identity_date(value: &Value) -> Result<String> {
    let raw=value.as_str().ok_or_else(bad)?;
    let date=if raw.len()==10 { raw } else if raw.len()==19 && raw.ends_with(" 00:00:00") { &raw[..10] }
        else { return Err(bad()); };
    let parsed=NaiveDate::parse_from_str(date,"%Y-%m-%d").map_err(|_| bad())?;
    if parsed.to_string()!=date { return Err(bad()); }
    Ok(date.to_owned())
}
fn text<'a>(value: &'a Value, name: &str) -> Result<&'a str> {
    value.get(name).and_then(Value::as_str).filter(|s| !s.is_empty()).ok_or_else(bad)
}
fn ratio(value: &Value, name: &str) -> Result<String> {
    match value.get(name).ok_or_else(bad)? {
        Value::String(s) if !s.is_empty() => Ok(s.clone()),
        Value::Number(n) => Ok(n.to_string()),
        _ => Err(bad()),
    }
}

pub struct Prepared {
    input: Value,
    policy: DeclaredPolicy,
    source: SourceProjection,
    cohort: String,
}

/// Verify the bound witnesses and project their raw market without executing an account.
pub fn prepare(plan: &Value, account_id: &str, manifest_ref: &Value, target_ref: &Value,
               runtime_ref: &Value, quotes_ref: &Value, events_ref: &Value) -> Result<Prepared> {
    let execution=&plan["execution"];
    let _comparison=text(execution,"comparison_id")?;
    if plan["runner"]!="historical" || plan["lane"]!="trend_following"
        || execution["schema"]!="historical_legacy_campaign_replay_v1" || !wire::digest(account_id) { return Err(bad()); }
    let manifest=wire::parse(&pinned(manifest_ref)?)?;
    let identity=&manifest["identity"];
    if wire::hash(identity)?!=account_id || identity["engine"]!="PeriodTrend"
        || identity["initial_cash"]!=100_000.0 || identity["cost"]!=1.0 || identity["delay"]!=1
        || identity["withdrawal"]!=false || identity["fire"]!=false
        || manifest["tables"]["targets"]["sha256"]!=target_ref["sha256"]
        || identity["sources"]["native_runtime"]!=runtime_ref["sha256"]
        || identity["sources"]["quotes"]!=quotes_ref["sha256"]
        || identity["sources"]["events"]!=events_ref["sha256"] { return Err(bad()); }
    let runtime=wire::parse(&pinned(runtime_ref)?)?;
    if runtime["initial_cash"]!=100_000.0 || runtime["sources"]["quotes"]["sha256"]!=quotes_ref["sha256"]
        || runtime["sources"]["events"]["sha256"]!=events_ref["sha256"] { return Err(bad()); }
    let sessions=runtime["dates"].as_array().ok_or_else(bad)?.iter().map(identity_date).collect::<Result<Vec<_>>>()?;
    if sessions.len()<2 || !sessions.windows(2).all(|pair| pair[0]<pair[1])
        || identity["account_window"]["start"]!=sessions[0]
        || identity["account_window"]["end"]!=sessions[sessions.len()-1] { return Err(bad()); }
    let rebalance=identity["decision_dates"].as_array().ok_or_else(bad)?.iter().map(identity_date)
        .collect::<Result<BTreeSet<_>>>()?;
    if rebalance!=sessions.iter().take(sessions.len()-1).step_by(20).cloned().collect() { return Err(bad()); }
    let reader=SerializedFileReader::new(Bytes::from(pinned(target_ref)?)).map_err(|_| bad())?;
    let mut targets=BTreeMap::<String,Vec<(String,f64)>>::new();
    for row in reader.get_row_iter(None).map_err(|_| bad())? {
        let row=row.map_err(|_| bad())?;
        let (Field::Str(day),Field::Str(symbol))=(field(&row,"formation_date")?,field(&row,"ts_code")?) else { return Err(bad()); };
        let weight=number(&row,"target_weight")?;
        if weight<0.0 || symbol.is_empty() || sessions.binary_search(day).is_err() || day==sessions.last().ok_or_else(bad)? { return Err(bad()); }
        targets.entry(day.clone()).or_default().push((symbol.clone(),weight));
    }
    if targets.len()!=sessions.len()-1 { return Err(bad()); }
    let symbols:Vec<String>=targets.get(&sessions[0]).ok_or_else(bad)?.iter().map(|(s,_)|s.clone()).collect();
    let allowed:BTreeSet<_>=symbols.iter().cloned().collect();
    if symbols.is_empty() || allowed.len()!=symbols.len() || targets.values().any(|items|
        items.len()!=symbols.len() || items.iter().zip(&symbols).any(|((name,_),expected)|name!=expected)) { return Err(bad()); }
    targets.insert(sessions.last().ok_or_else(bad)?.clone(),targets.get(&sessions[sessions.len()-2]).ok_or_else(bad)?.clone());

    let reader=SerializedFileReader::new(Bytes::from(pinned(quotes_ref)?)).map_err(|_| bad())?;
    let days:BTreeSet<_>=sessions.iter().map(String::as_str).collect();
    let mut quotes=BTreeMap::<String,BTreeMap<String,SourceQuote>>::new();
    for row in reader.get_row_iter(None).map_err(|_| bad())? {
        let row=row.map_err(|_| bad())?;
        let Field::Bool(admitted)=field(&row,"source_admitted")? else { return Err(bad()); };
        if !admitted { continue; }
        let Field::Str(symbol)=field(&row,"ts_code")? else { return Err(bad()); };
        let day=quote_date(&row)?;
        if !days.contains(day.as_str()) { continue; }
        let Field::Bool(valuation_only)=field(&row,"valuation_only")? else { return Err(bad()); };
        let quote=SourceQuote { open:number(&row,"open")?, close:number(&row,"close")?,
            high:number(&row,"high")?, low:number(&row,"low")?, pre_close:number(&row,"pre_close")?,
            volume:number(&row,"volume_shares")?, valuation_only:*valuation_only,
            up_limit:optional(&row,"up_limit")?, down_limit:optional(&row,"down_limit")? };
        if quotes.entry(day).or_default().insert(symbol.clone(),quote).is_some() { return Err(bad()); }
    }
    if quotes.len()!=sessions.len() { return Err(bad()); }
    let raw_events=wire::parse(&pinned(events_ref)?)?;
    let mut original_events=Vec::new(); let mut input_events=Vec::new();
    for event in raw_events.as_array().ok_or_else(bad)? {
        let symbol=text(event,"symbol")?;
        let kind=text(event,"kind")?; let ex=text(event,"ex_date")?;
        let item=match kind {
            "split" => json!({"kind":"split","symbol":symbol,"ex_date":ex,
                "basis":{"ratio":ratio(event,"share_ratio")?,"rounding":text(event,"rounding")?}}),
            "cash_dividend" => {
                let basis=match event.get("entitlement_basis") {
                    None | Some(Value::Null) => Value::Null,
                    Some(value) => {
                        if value["status"]!="confirmed" || value["effective_date"]!=ex { return Err(bad()); }
                        json!({"ratio":ratio(value,"ratio")?,"rounding":text(value,"rounding")?})
                    }
                };
                json!({"kind":"cash_dividend","symbol":symbol,"ex_date":ex,
                    "record_date":text(event,"record_date")?,"pay_date":text(event,"pay_date")?,
                    "cash_per_share":event["cash_per_share"],"entitlement_basis":basis})
            },
            _ => return Err(Error::bad("unsupported_historical_trend_event")),
        };
        input_events.push(item);
        let overlaps=match kind {"split" => sessions[0].as_str()<=ex && ex<=sessions.last().ok_or_else(bad)?.as_str(),
            _ => ex<=sessions.last().ok_or_else(bad)?.as_str() && text(event,"pay_date")?>=sessions[0].as_str()};
        if overlaps { original_events.push(event.clone()); }
    }
    let mut target_map=Map::new();
    for (day,sequence) in &targets {
        target_map.insert(day.clone(),serde_json::to_value(sequence.iter().cloned().collect::<BTreeMap<_,_>>()).map_err(|_| bad())?);
    }
    let mut quote_map=Map::new();
    for (day,rows) in &quotes {
        let mut map=Map::new();
        for (symbol,q) in rows { map.insert(symbol.clone(),json!({"open":q.open,"close":q.close,"high":q.high,"low":q.low,
            "pre_close":q.pre_close,"volume":q.volume,"valuation_only":q.valuation_only,"up_limit":q.up_limit,"down_limit":q.down_limit})); }
        quote_map.insert(day.clone(),Value::Object(map));
    }
    let input=json!({"schema":"qr-trend-v2-close-targets-v1","initial_cash":100_000.0,"delay":1,"slippage_bps":5.0,
        "sessions":sessions,"quotes":quote_map,"targets":target_map,"corporate_actions":input_events});
    let source=SourceProjection {sessions,quotes,series:Vec::new(),events:Value::Array(original_events)};
    Ok(Prepared {input,policy:DeclaredPolicy {scenario:"normal".to_owned(),targets,rebalance},source,
        cohort:text(execution,"cohort")?.to_owned()})
}

/// Independently start an engineering account and reconstruct its ledger.
pub fn replay_and_audit(prepared: Prepared) -> Result<(Value,Value)> {
    let book=trend_replay::from_declared_policy(prepared.input,prepared.policy)?;
    let audit=trend_replay::audit::audit_verified_source(&book,&prepared.source,&prepared.cohort,"normal")?;
    Ok((book,audit))
}

/// Audit existing signed ledger rows without creating a new account.
pub fn audit_existing(prepared: Prepared, book: &Value) -> Result<Value> {
    trend_replay::audit::audit_verified_source(book,&prepared.source,&prepared.cohort,"normal")
}
