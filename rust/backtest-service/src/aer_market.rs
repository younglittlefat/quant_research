//! Build ETF account inputs from the pinned AER reconstruction market.

use crate::{aer_formation::{self, Formation}, etf_account::{self, Clock, Dividend, DividendBasis, Input, Quote, Session, SessionMark, Split}, wire};
use bytes::Bytes;
use chrono::{DateTime, NaiveDate, Utc};
use parquet::{file::reader::{FileReader, SerializedFileReader}, record::{Field, Row}};
use serde_json::{json, Value};
use std::{collections::{BTreeMap, BTreeSet}, fs, path::Path};

type Result<T> = std::result::Result<T, &'static str>;
const DAY_NS: i64 = 86_400_000_000_000;

fn object(bytes: &[u8]) -> Result<Value> { wire::parse(bytes).map_err(|_| "aer_market_contract") }

fn entry(root: &Path, manifest: &Value, name: &str) -> Result<Vec<u8>> {
    let item = &manifest["entries"][name];
    let filename = item["file"].as_str().filter(|s| !s.is_empty() && !s.contains(['/', '\\', ':']))
        .ok_or("aer_market_contract")?;
    let digest = item["sha256"].as_str().filter(|s| wire::digest(s)).ok_or("aer_market_contract")?;
    let data = fs::read(root.join(filename)).map_err(|_| "aer_market_source_missing")?;
    if wire::sha256(&data) != digest { return Err("aer_market_source_changed"); }
    Ok(data)
}

fn cell<'a>(row: &'a Row, name: &str) -> Result<&'a Field> {
    row.get_column_iter().find_map(|(key, value)| (key == name).then_some(value)).ok_or("aer_market_schema")
}

fn code(row: &Row) -> Result<&str> {
    match cell(row, "ts_code")? { Field::Str(value) if !value.is_empty() => Ok(value), _ => Err("aer_market_schema") }
}

fn date(row: &Row) -> Result<i64> {
    match cell(row, "trade_date")? { Field::Long(value) if value.rem_euclid(DAY_NS) == 0 => Ok(*value),
        _ => Err("aer_market_schema") }
}

fn numeric(row: &Row, key: &str) -> Result<Option<f64>> {
    match cell(row, key)? { Field::Double(value) if value.is_finite() => Ok(Some(*value)),
        Field::Double(_) | Field::Null => Ok(None), _ => Err("aer_market_schema") }
}

fn rows(bytes: Vec<u8>) -> Result<impl Iterator<Item = Result<Row>>> {
    let reader = SerializedFileReader::new(Bytes::from(bytes)).map_err(|_| "aer_market_parquet")?;
    let rows = reader.get_row_iter(None).map_err(|_| "aer_market_parquet")?
        .map(|r| r.map_err(|_| "aer_market_parquet")).collect::<Vec<_>>();
    Ok(rows.into_iter())
}

fn projection(item: &Value, names: &[&str]) -> Result<Value> {
    let source = item.as_object().ok_or("aer_market_contract")?;
    let mut out = serde_json::Map::new();
    for name in names {
        out.insert((*name).to_owned(), source.get(*name).ok_or("aer_market_contract")?.clone());
    }
    Ok(Value::Object(out))
}

fn normalized_date(value: &Value) -> Result<String> {
    let text = value.as_str().ok_or("aer_market_contract")?;
    let format = match text.len() { 8 => "%Y%m%d", 10 => "%Y-%m-%d", _ => return Err("aer_market_contract") };
    let date = NaiveDate::parse_from_str(text, format).map_err(|_| "aer_market_contract")?;
    if date.format(format).to_string() != text { return Err("aer_market_contract"); }
    Ok(date.format("%Y-%m-%d").to_string())
}

/// Translate the pinned market into a single independently funded ETF account.
/// The caller must supply a trusted, approved plan and computation identity.
pub fn account_input(plan: &Value, contract: &Value, formed: &Formation,
    role: &str, scenario: &str, account_id: &str) -> Result<Input> {
    if !wire::digest(account_id) || plan["runner"] != "aer_reconstruction" || plan["lane"] != "adaptive_etf_rotation"
        || contract["cohort"] != plan["execution"]["cohort"] { return Err("aer_market_contract"); }
    let targets = formed.roles.get(role).ok_or("aer_market_contract")?.clone();
    let market = object(&aer_formation::pinned(&plan["execution"]["market_plan_ref"])? )?;
    let execution = &market["execution"];
    let source = object(&aer_formation::pinned(&execution["aer_inputs_ref"])? )?;
    let catalog = object(&aer_formation::pinned(&contract["market_catalog_ref"])? )?;
    if source["schema"] != "backtest_historical_aer_inputs_v1" || source["cohort"] != contract["cohort"]
        // A registered unpaired reconstruction may select a different market
        // plan/catalog. Both catalogs must still bind the same snapshot below.
        || (plan["execution"]["original_comparison"] == true
            && source["catalog_sha256"] != contract["market_catalog_ref"]["sha256"])
        || source["snapshot_identity"] != catalog["snapshot_identity"]
        || source["engine_ref"]["sha256"] != execution["aer_account_source_sha256"]
        || catalog["exact_original_representative"] == true {
        return Err("aer_market_contract");
    }
    // Verify the old calculation source identity but do not execute it.
    aer_formation::pinned(&source["engine_ref"])?;
    let root = Path::new(source["snapshot_root"].as_str().ok_or("aer_market_contract")?);
    account_from_snapshot(root, source["snapshot_identity"].as_str().ok_or("aer_market_contract")?,
        formed.dates(),formed.codes(),targets,None,scenario,account_id,true)
}

/// Build an account from a caller-authenticated snapshot and formed targets.
/// A historical packet without execution marks uses its original raw quotes.
pub(crate) fn account_from_snapshot(root: &Path, snapshot_identity: &str, dates: &[i64], codes: &[String],
    targets: Vec<Vec<f64>>, decisions: Option<Vec<String>>, scenario: &str, account_id: &str,
    use_execution_marks: bool) -> Result<Input> {
    if !wire::digest(account_id) || !wire::digest(snapshot_identity) { return Err("aer_market_contract"); }
    let (cost_bps, execution_lag) = match scenario {
        "normal" => (5,1), "cost" => (20,1), "delay" => (5,2), _ => return Err("aer_market_contract"),
    };
    let manifest = object(&fs::read(root.join("manifest.json")).map_err(|_| "aer_market_source_missing")?)?;
    if manifest["schema"] != "quant_snapshot.v1" || manifest["domain"] != "etf"
        || wire::hash(&manifest).map_err(|_| "aer_market_contract")? != snapshot_identity {
        return Err("aer_market_contract");
    }
    if dates.len() != targets.len() || codes.is_empty() { return Err("aer_market_contract"); }
    let sessions = dates.iter().map(|value| {
        if value.rem_euclid(DAY_NS) != 0 { return Err("aer_market_contract"); }
        DateTime::<Utc>::from_timestamp(value / 1_000_000_000, 0)
            .map(|date| date.date_naive().format("%Y-%m-%d").to_string()).ok_or("aer_market_contract")
    }).collect::<Result<Vec<_>>>()?;
    let day_index = dates.iter().enumerate().map(|(i, d)| (*d,i)).collect::<BTreeMap<_,_>>();
    let code_index = codes.iter().enumerate().map(|(i, c)| (c.as_str(),i)).collect::<BTreeMap<_,_>>();
    let session_set = sessions.iter().map(String::as_str).collect::<BTreeSet<_>>();
    let mut quotes = vec![vec![Quote::default(); codes.len()]; dates.len()];
    let mut marks = if use_execution_marks {
        vec![vec![SessionMark { eligible:false, valuation_open:None, valuation_close:None }; codes.len()]; dates.len()]
    } else { Vec::new() };
    let mut quote_keys = BTreeSet::new();
    let mut seen_codes = BTreeSet::new();
    for row in rows(entry(root, &manifest, "base_quotes")?)? {
        let row = row?;
        let symbol = code(&row)?;
        let Some(&j) = code_index.get(symbol) else { continue; };
        seen_codes.insert(j);
        let Some(&i) = day_index.get(&date(&row)?) else { continue; };
        if !quote_keys.insert((i,j)) { return Err("aer_market_duplicate_quote"); }
        quotes[i][j] = Quote { open:numeric(&row,"open")?, close:numeric(&row,"close")?,
            pre_close:numeric(&row,"pre_close")?, volume:numeric(&row,"volume")?, ..Quote::default() };
    }
    // Markets containing codes only in the extra ETF source need another adapter.
    if seen_codes.len() != codes.len() { return Err("aer_market_extra_carrier_unsupported"); }
    if use_execution_marks {
        let mut mark_keys = BTreeSet::new();
        for row in rows(entry(root, &manifest, "execution_marks")?)? {
            let row = row?;
            let Some(&j) = code_index.get(code(&row)?) else { continue; };
            let Some(&i) = day_index.get(&date(&row)?) else { continue; };
            if !mark_keys.insert((i,j)) { return Err("aer_market_duplicate_mark"); }
            let eligible = match cell(&row,"eligible")? { Field::Bool(value) => *value, Field::Null => false,
                _ => return Err("aer_market_schema") };
            marks[i][j] = SessionMark { eligible, valuation_open:numeric(&row,"valuation_open")?,
                valuation_close:numeric(&row,"valuation_close")? };
        }
    }
    let cash = object(&entry(root, &manifest, "base_cash_events")?)?;
    let mut dividends: Vec<Dividend> = Vec::new();
    for item in cash.as_array().ok_or("aer_market_contract")? {
        if !item["ts_code"].as_str().is_some_and(|c| code_index.contains_key(c)) { continue; }
        let record = normalized_date(&item["record_date"])?;
        if !session_set.contains(record.as_str()) { continue; }
        let mut value = projection(item, &["event_id","ts_code","record_date","ex_date","pay_date","cash_per_share","status","action_type"])?;
        value["record_date"] = json!(record);
        value["ex_date"] = json!(normalized_date(&item["ex_date"])?);
        value["pay_date"] = json!(normalized_date(&item["pay_date"])?);
        dividends.push(serde_json::from_value(value).map_err(|_| "aer_market_contract")?);
    }
    let split_data = object(&entry(root, &manifest, "base_share_actions")?)?;
    let mut splits: Vec<Split> = Vec::new();
    for item in split_data.as_array().ok_or("aer_market_contract")? {
        if !item["ts_code"].as_str().is_some_and(|c| code_index.contains_key(c))
            || !item["record_date"].as_str().is_some_and(|d| session_set.contains(d))
            || !item["effective_date"].as_str().is_some_and(|d| session_set.contains(d)) { continue; }
        let mut value = projection(item, &["event_id","ts_code","record_date","effective_date","known_date","status","source_uri","source_sha256","ratio"])?;
        value["rounding"] = match item["rounding"].as_str() {
            Some("exact_integer") if item["ratio"].as_i64().is_some_and(|n| n >= 2) => Value::Null,
            Some(_) => item["rounding"].clone(), None => Value::Null,
        };
        splits.push(serde_json::from_value(value).map_err(|_| "aer_market_contract")?);
    }
    let basis_data = object(&entry(root, &manifest, "post_split_dividend_basis")?)?;
    let mut basis = BTreeMap::<String,DividendBasis>::new();
    for (id,item) in basis_data.as_object().ok_or("aer_market_contract")? {
        let mut value = projection(item, &["ts_code","record_date","ratio"])?;
        value["rounding"] = item.get("rounding").cloned().unwrap_or(Value::Null);
        basis.insert(id.clone(),serde_json::from_value(value).map_err(|_| "aer_market_contract")?);
    }
    if targets.iter().any(|row| row.len()!=codes.len()) { return Err("aer_market_contract"); }
    Ok(Input { opening_clock:Default::default(), sessions:sessions.clone(), codes:codes.to_vec(), targets, quotes,
        target_event_dates:decisions.unwrap_or(sessions), dividends, split_events:splits, dividend_share_actions:basis,
        cost_bps, item_id:account_id.to_owned(), initial_cash:50_000.0, execution_lag,
        allow_decimal_share_actions:true, execution_policy:None,
        session:use_execution_marks.then_some(Session { clock:Clock::FirstTradablePrint, marks }) })
}

pub fn replay(input: &Input) -> Result<Value> {
    let book = etf_account::replay(input).map_err(|_| "aer_account_replay_failed")?;
    serde_json::to_value(book).map_err(|_| "aer_account_output_invalid")
}

/// Reuse immutable market facts while independently funding a different role
/// or scenario. Targets and identity are never copied from an old ledger.
pub fn account_from_market(market: &Input, formed: &Formation, role: &str,
    scenario: &str, account_id: &str) -> Result<Input> {
    if !wire::digest(account_id) || market.codes != formed.codes() || market.sessions.len() != formed.dates().len()
        || market.sessions.iter().zip(formed.dates()).any(|(day,value)|
            DateTime::<Utc>::from_timestamp(value / 1_000_000_000,0)
                .map(|date|date.date_naive().format("%Y-%m-%d").to_string()).as_deref() != Some(day.as_str())) {
        return Err("aer_market_contract");
    }
    let (cost_bps, execution_lag) = match scenario {
        "normal" => (5,1), "cost" => (20,1), "delay" => (5,2), _ => return Err("aer_market_contract"),
    };
    let targets = formed.roles.get(role).ok_or("aer_market_contract")?;
    if targets.len()!=market.sessions.len() || targets.iter().any(|r|r.len()!=market.codes.len()) {
        return Err("aer_market_contract");
    }
    let mut input = market.clone();
    input.targets = targets.clone();
    input.cost_bps = cost_bps;
    input.execution_lag = execution_lag;
    input.item_id = account_id.to_owned();
    Ok(input)
}
