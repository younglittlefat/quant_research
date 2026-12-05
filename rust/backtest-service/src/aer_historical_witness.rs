//! Recompute selected historical ETF accounts from their signed formations.
//!
//! The caller must authenticate the original service plan and the references
//! as members of its signed account before using this engineering adapter.
//! It does not claim to regenerate the candidate signal or authorize a runner.
use crate::{aer_formation,aer_market,etf_account::Input,wire};
use bytes::Bytes;
use chrono::{DateTime,NaiveDate,Utc};
use parquet::{file::reader::{FileReader,SerializedFileReader},record::Field};
use serde_json::Value;
use std::{collections::BTreeSet,path::{Path,PathBuf}};

type Result<T> = std::result::Result<T,&'static str>;
const DAY_NS:i64=86_400_000_000_000;

fn document(reference:&Value)->Result<Value> {
    wire::parse(&aer_formation::pinned(reference)?).map_err(|_|"aer_witness_source")
}

fn identity_date(value:&Value)->Result<String> {
    let raw=value.as_str().ok_or("aer_witness_source")?;
    let text=if raw.len()==10 {raw} else if raw.len()==19 && raw.ends_with(" 00:00:00") {&raw[..10]}
        else {return Err("aer_witness_source");};
    let day=NaiveDate::parse_from_str(text,"%Y-%m-%d").map_err(|_|"aer_witness_source")?;
    if day.format("%Y-%m-%d").to_string()!=text {return Err("aer_witness_source");}
    Ok(text.to_owned())
}

pub(crate) fn targets(reference:&Value)->Result<(Vec<i64>,Vec<String>,Vec<Vec<f64>>)> {
    let reader=SerializedFileReader::new(Bytes::from(aer_formation::pinned(reference)?))
        .map_err(|_|"aer_witness_targets")?;
    let mut dates=Vec::new();let mut codes:Vec<String>=Vec::new();let mut values=Vec::new();
    for row in reader.get_row_iter(None).map_err(|_|"aer_witness_targets")? {
        let row=row.map_err(|_|"aer_witness_targets")?;
        let fields=row.get_column_iter().collect::<Vec<_>>();
        if fields.len()<2 || fields[0].0!="formation_date" {return Err("aer_witness_targets");}
        let day=match fields[0].1 {Field::Long(v) if v.rem_euclid(DAY_NS)==0=>*v,_=>return Err("aer_witness_targets")};
        if dates.last().is_some_and(|v|*v>=day) {return Err("aer_witness_targets");}
        if codes.is_empty() {
            codes=fields[1..].iter().map(|(name,_)|name.to_string()).collect();
            if codes.iter().any(|x|x.is_empty()) || codes.iter().collect::<BTreeSet<_>>().len()!=codes.len() {
                return Err("aer_witness_targets");
            }
        }
        if fields.len()!=codes.len()+1 {return Err("aer_witness_targets");}
        let mut row=Vec::with_capacity(codes.len());
        for ((name,value),code) in fields[1..].iter().zip(&codes) {
            if *name!=code {return Err("aer_witness_targets");}
            row.push(match value {Field::Double(v) if v.is_finite() && *v>=0.0=>*v,_=>return Err("aer_witness_targets")});
        }
        dates.push(day);values.push(row);
    }
    if dates.is_empty() {return Err("aer_witness_targets");}
    Ok((dates,codes,values))
}

/// Caller supplies the account from the original verified envelope. Resolve
/// both witnesses using the evidence attached to this logical account.
pub fn account(plan:&Value, target_ref:&Value, manifest_ref:&Value, account:&Value)->Result<Input> {
    let account_id=account["computation_id"].as_str().ok_or("aer_witness_source")?;
    if plan["runner"]!="historical" || plan["lane"]!="adaptive_etf_rotation" || !wire::digest(account_id) {
        return Err("aer_witness_source");
    }
    let x=&plan["execution"];
    let comparison=x["comparison_id"].as_str().ok_or("aer_witness_source")?;
    let item=comparison.rsplit(':').next().filter(|item| !item.is_empty()).ok_or("aer_witness_source")?;
    if account["role"]!="candidate" || account["scenario"]!="normal" || account["cohort"]!=x["cohort"] ||
        !plan["accounts"].as_array().is_some_and(|rows| rows.iter().any(|row|
            ["role","scenario","cohort"].iter().all(|field| row[*field]==account[*field]))) {
        return Err("aer_witness_source");
    }
    let evidence=account["evidence"].as_array().ok_or("aer_witness_source")?;
    for (name,reference) in [("manifest.json",manifest_ref),("frozen_targets.parquet",target_ref)] {
        let path=format!("accounts/{account_id}/{name}");
        let mut matches=evidence.iter().filter(|member| member["path"]==path);
        let member=matches.next().ok_or("aer_witness_source")?;
        if matches.next().is_some() || member["sha256"]!=reference["sha256"] || member["bytes"]!=reference["bytes"] {
            return Err("aer_witness_source");
        }
    }
    let manifest=document(manifest_ref)?;
    let identity=&manifest["identity"];
    if wire::hash(identity).map_err(|_|"aer_witness_source")?!=account_id
        || identity["initial_cash"]!=50_000.0 || identity["cost"]!=1.0 || identity["delay"]!=1
        || identity["withdrawal"]!=false || identity["fire"]!=false || identity["execution_session"]["clock"]!="first_tradable_print"
        || manifest["tables"]["frozen_targets"]["sha256"]!=target_ref["sha256"]
        || manifest["tables"]["frozen_targets"]["file"]!="frozen_targets.parquet" {
        return Err("aer_witness_source");
    }
    let (root,snapshot): (PathBuf,String)=if x["schema"]=="historical_legacy_campaign_replay_v1" && identity["engine"]=="FiniteC889PeriodAER" {
        let source=document(&x["aer_inputs_ref"])?;
        if source["schema"]!="backtest_historical_aer_inputs_v1" || source["engine"]!="FiniteC889PeriodAER"
            || source["cohort"]!=x["cohort"] || source["engine_ref"]["sha256"]!=x["aer_account_source_sha256"] {
            return Err("aer_witness_source");
        }
        aer_formation::pinned(&source["engine_ref"])?;
        (PathBuf::from(source["snapshot_root"].as_str().ok_or("aer_witness_source")?),
         source["snapshot_identity"].as_str().ok_or("aer_witness_source")?.to_owned())
    } else if x["schema"]=="historical_campaign_replay_v1" && identity["engine"]=="ActualDailyETF" {
        let research=document(&x["plan_ref"])?;
        let request=document(&x["request_ref"])?;
        let provider=&request["providers"]["candidate"];
        let config=&provider["config"];
        let packet=document(&config["packet_ref"])?;
        let cohort=config["cohort"].as_str().ok_or("aer_witness_source")?;
        let frozen=&packet["cohorts"][cohort];
        let role=&frozen["roles"]["candidate"];
        let reconstruction_source=match role["mechanism"].as_str() {
            Some("quant_research_signals.aer.bond_bad_gold_response")=>Some("aer253_source_reconstruction_v1"),
            Some("quant_research_signals.aer_cost_router.cost_admitted")=>None,
            _=>return Err("aer_witness_source"),
        };
        if x["comparison_id"]!=format!("campaign:{}:{item}",wire::hash(&research).map_err(|_|"aer_witness_source")?)
            || research["evaluation_inputs"]["providers"]["candidate"]!=wire::hash(provider).map_err(|_|"aer_witness_source")?
            || request["request"]["window"]!=frozen["window"] || config["role"]!="candidate"
            || packet["schema"]!="signal_aer_provider_v1" || role["definition"]["item_id"]!=item
            || identity["account_window"]!=frozen["window"] || x["cohort"]!=cohort {
            return Err("aer_witness_source");
        }
        if let Some(schema)=reconstruction_source {
            let source=document(&x["independent_signal_source_ref"])?;
            if source["schema"]!=schema || source["item"]!=item
                || source["cohorts"][cohort]["window"]!=frozen["window"] {return Err("aer_witness_source");}
        } else if x.get("independent_signal_source_ref").is_some() {
            return Err("aer_witness_source");
        }
        (PathBuf::from(frozen["base_config"]["snapshot_root"].as_str().ok_or("aer_witness_source")?),
         frozen["base_config"]["snapshot_identity"].as_str().ok_or("aer_witness_source")?.to_owned())
    } else {return Err("aer_witness_source");};
    if !root.is_absolute() || identity["sources"]["etf"]!=snapshot {return Err("aer_witness_source");}
    let (times,codes,values)=targets(target_ref)?;
    let dates=times.iter().map(|v|DateTime::<Utc>::from_timestamp(*v/1_000_000_000,0)
        .map(|d|d.date_naive().format("%Y-%m-%d").to_string()).ok_or("aer_witness_targets"))
        .collect::<Result<Vec<_>>>()?;
    if identity["account_window"]["start"]!=*dates.first().ok_or("aer_witness_targets")?
        || identity["account_window"]["end"]!=*dates.last().ok_or("aer_witness_targets")? {
        return Err("aer_witness_source");
    }
    let decisions=identity["decision_dates"].as_array().ok_or("aer_witness_source")?.iter()
        .map(identity_date).collect::<Result<Vec<_>>>()?;
    if decisions.is_empty() || decisions.windows(2).any(|pair|pair[0]>=pair[1])
        || decisions.iter().any(|d|dates.binary_search(d).is_err()) {return Err("aer_witness_source");}
    aer_market::account_from_snapshot(Path::new(&root),&snapshot,&times,&codes,values,Some(decisions),"normal",account_id,true)
}
