//! Source-bound adapter for the admitted AER255 historical candidate path.
//!
//! This currently forms candidate inputs only; service admission, the other
//! roles, evaluation and signing are separate responsibilities.
use crate::{aer_blas::AerBlas, aer_core_signal::{self, Panels, Policy, Role}, aer_formation,
    aer_market, etf_account::Input, wire};
use bytes::Bytes;
use chrono::{DateTime,NaiveDate,Utc};
use parquet::{file::reader::{FileReader,SerializedFileReader},record::Field};
use serde_json::Value;
use std::{collections::{BTreeMap,BTreeSet},path::Path};

type Result<T> = std::result::Result<T,&'static str>;
const CORE_SOURCE: &str = "3baa9d292da2be487f7df738f006016c50de7f6cc11e7922b5a049fa47014c44";
const DAY_NS: i64 = 86_400_000_000_000;

fn document(reference:&Value) -> Result<Value> {
    wire::parse(&aer_formation::pinned(reference)?).map_err(|_|"aer_core_source")
}

fn strings(value:&Value) -> Result<Vec<String>> {
    let rows=value.as_array().filter(|v|!v.is_empty()).ok_or("aer_core_source")?;
    let out=rows.iter().map(|v|v.as_str().filter(|s|!s.is_empty()).map(str::to_owned)
        .ok_or("aer_core_source")).collect::<Result<Vec<_>>>()?;
    if out.iter().collect::<BTreeSet<_>>().len()!=out.len() {return Err("aer_core_source");}
    Ok(out)
}

struct Frame<T> { dates:Vec<i64>, values:Vec<Vec<T>> }

fn frame<T:Clone>(reference:&Value, date_name:&str, codes:&[String], missing:T,
    convert:impl Fn(&Field)->Result<T>) -> Result<Frame<T>> {
    let reader=SerializedFileReader::new(Bytes::from(aer_formation::pinned(reference)?))
        .map_err(|_|"aer_core_parquet")?;
    let mut dates=Vec::new();
    let mut values=Vec::new();
    for row in reader.get_row_iter(None).map_err(|_|"aer_core_parquet")? {
        let row=row.map_err(|_|"aer_core_parquet")?;
        let fields=row.get_column_iter().collect::<Vec<_>>();
        if fields.is_empty() || fields[0].0!=date_name {return Err("aer_core_parquet");}
        let date=match fields[0].1 {Field::Long(v) if v.rem_euclid(DAY_NS)==0=>*v,_=>return Err("aer_core_parquet")};
        if dates.last().is_some_and(|v|*v>=date) {return Err("aer_core_parquet");}
        let mut by_name=BTreeMap::new();
        for (name,value) in &fields[1..] {
            if name.is_empty() || by_name.insert(name.as_str(),*value).is_some() {return Err("aer_core_parquet");}
        }
        let mut row=Vec::with_capacity(codes.len());
        for code in codes {
            row.push(match by_name.get(code.as_str()) {Some(value)=>convert(value)?,None=>missing.clone()});
        }
        dates.push(date);values.push(row);
    }
    if dates.is_empty() {return Err("aer_core_parquet");}
    Ok(Frame {dates,values})
}

fn option_float(value:&Field) -> Result<Option<f64>> {
    match value {Field::Double(v) if v.is_finite()=>Ok(Some(*v)),Field::Double(_)|Field::Null=>Ok(None),
        _=>Err("aer_core_parquet")}
}
fn boolean(value:&Field) -> Result<bool> {
    match value {Field::Bool(v)=>Ok(*v),Field::Null=>Ok(false),_=>Err("aer_core_parquet")}
}
fn dates(values:&[i64]) -> Result<Vec<String>> {
    values.iter().map(|v| DateTime::<Utc>::from_timestamp(*v/1_000_000_000,0)
        .map(|d|d.date_naive().format("%Y-%m-%d").to_string()).ok_or("aer_core_parquet")).collect()
}

/// Caller must authenticate the registered service plan before entering here.
/// The five supported definitions consume the same pinned market contract.
pub fn candidate(plan:&Value, scenario:&str, account_id:&str, blas:&AerBlas) -> Result<Input> {
    if plan["runner"]!="historical" || plan["lane"]!="adaptive_etf_rotation"
        || plan["execution"]["schema"]!="historical_campaign_replay_v1" || !wire::digest(account_id) {
        return Err("aer_core_source");
    }
    let execution=&plan["execution"];
    let research=document(&execution["plan_ref"])?;
    let request_bundle=document(&execution["request_ref"])?;
    let request=&request_bundle["request"];
    let provider=&request_bundle["providers"]["candidate"];
    let config=&provider["config"];
    let packet=document(&config["packet_ref"])?;
    let cohort=config["cohort"].as_str().ok_or("aer_core_source")?;
    let frozen=&packet["cohorts"][cohort];
    let role=&frozen["roles"]["candidate"];
    let item=role["definition"]["item_id"].as_str().ok_or("aer_core_source")?;
    let policy=match role["mechanism"].as_str() {
        Some("quant_research_signals.aer_core.model_participation")=>Policy::Model,
        Some("quant_research_signals.aer_core.trend_participation")=>Policy::Trend,
        Some("quant_research_signals.aer_core.style_leadership")=>Policy::Leadership,
        Some("quant_research_signals.aer_core.weak_market_recovery")=>Policy::WeakMarket,
        Some("quant_research_signals.aer_core.core_relative_risk")=>Policy::RiskShare,
        _=>return Err("aer_core_source"),
    };
    let research_hash=wire::hash(&research).map_err(|_|"aer_core_source")?;
    if execution["comparison_id"]!=format!("campaign:{research_hash}:{item}")
        || request["lane"]!="adaptive_etf_rotation" || research["lane"]!="adaptive_etf_rotation"
        || request["window"]!=frozen["window"] || request["execution"]["initial_cash"]!=50_000.0
        || research["initial_cash"]!=50_000.0 || config["role"]!="candidate" || execution["cohort"]!=cohort
        || packet["schema"]!="signal_aer_provider_v1" || role["roles"]!=serde_json::json!(["information"])
        || role["code_files"]["quant_research_signals.aer_core"]!=CORE_SOURCE
        || role["parameters"].as_object().is_none_or(|params| !params.is_empty())
        || role["preparation"]!="quant_research_signals.aer_core.prepare"
        || !wire::fields(&role["preparation_parameters"], &["execution_codes","window"])
        || role["preparation_parameters"]["execution_codes"]!=frozen["base_config"]["execution_codes"]
        || role["preparation_parameters"]["window"]!=frozen["window"]
        || role["clock"]!=serde_json::json!({"execution":"T+1","information_cutoff":"23:59","timezone":"Asia/Shanghai"})
        || research["evaluation_inputs"]["providers"]["candidate"]!=wire::hash(provider).map_err(|_|"aer_core_source")?
        || frozen["base_config"].get("execution_access_ref").is_some() {
        return Err("aer_core_source");
    }
    let refs=&frozen["references"];
    for key in ["returns","observed","eligible","base"] {
        if role["input_hashes"][key]!=refs[key]["sha256"] {return Err("aer_core_source");}
    }
    let codes=strings(&frozen["base_config"]["execution_codes"])?;
    let returns=frame(&refs["returns"],"trade_date",&codes,None,option_float)?;
    let observed=frame(&refs["observed"],"trade_date",&codes,false,boolean)?;
    let eligible=frame(&refs["eligible"],"trade_date",&codes,false,boolean)?;
    let base=frame(&refs["base"],"formation_date",&codes,0.0,|v|option_float(v)?.ok_or("aer_core_source"))?;
    if returns.dates!=observed.dates || returns.dates!=eligible.dates || returns.dates!=base.dates {
        return Err("aer_core_source");
    }
    let panels=Panels {codes,dates:dates(&returns.dates)?,returns:returns.values,observed:observed.values,
        eligible:eligible.values,base:base.values};
    let start=frozen["window"]["start"].as_str().ok_or("aer_core_source")?;
    let end=frozen["window"]["end"].as_str().ok_or("aer_core_source")?;
    let formed=aer_core_signal::form(&panels,policy,Role::Information,start,end,blas)?;
    let (sessions,targets):(Vec<_>,Vec<_>)=formed.targets.into_iter().unzip();
    let calendar=document(&frozen["base_config"]["calendar_ref"])?;
    let mut official=BTreeSet::new();
    for row in calendar["rows"].as_array().ok_or("aer_core_source")? {
        if row["is_open"].as_i64()!=Some(1) {continue;}
        let raw=row["cal_date"].as_str().ok_or("aer_core_source")?;
        let date=NaiveDate::parse_from_str(raw,"%Y%m%d").map_err(|_|"aer_core_source")?
            .format("%Y-%m-%d").to_string();
        if date.as_str()>=start && date.as_str()<=end {official.insert(date);}
    }
    if sessions.iter().map(String::as_str).ne(official.iter().map(String::as_str)) {
        return Err("aer_core_calendar");
    }
    let timestamps=sessions.iter().map(|day|NaiveDate::parse_from_str(day,"%Y-%m-%d")
        .ok().and_then(|d|d.and_hms_opt(0,0,0)).and_then(|d|d.and_utc().timestamp_nanos_opt())
        .ok_or("aer_core_calendar")).collect::<Result<Vec<_>>>()?;
    let root=Path::new(frozen["base_config"]["snapshot_root"].as_str().ok_or("aer_core_source")?);
    if !root.is_absolute() {return Err("aer_core_source");}
    aer_market::account_from_snapshot(root,frozen["base_config"]["snapshot_identity"].as_str().ok_or("aer_core_source")?,
        &timestamps,&panels.codes,targets,Some(formed.decisions),scenario,account_id,false)
}
