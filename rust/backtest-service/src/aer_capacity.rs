//! Prior 20-session ETF amount audit for the frozen AER market contract.
use crate::{aer_formation,aer_ledger_audit,wire};
use bytes::Bytes;
use chrono::{DateTime,Utc};
use parquet::{file::reader::{FileReader,SerializedFileReader},record::Field};
use serde_json::{json,Value};
use std::{collections::{BTreeMap,BTreeSet},fs,path::Path};

type Result<T> = std::result::Result<T,&'static str>;
const DAY_NS:i64=86_400_000_000_000;

pub struct Capacity { averages:BTreeMap<(String,String),f64> }

/// Load the snapshot's raw daily amounts once; missing observations remain
/// missing and cannot be treated as a passed capacity check.
pub fn from_plan(plan:&Value)->Result<Capacity> {
    let market=wire::parse(&aer_formation::pinned(&plan["execution"]["market_plan_ref"])?).map_err(|_|"aer_capacity_source")?;
    from_market_plan(&market)
}

pub(crate) fn from_market_plan(market:&Value)->Result<Capacity> {
    let source=wire::parse(&aer_formation::pinned(&market["execution"]["aer_inputs_ref"])?).map_err(|_|"aer_capacity_source")?;
    let root=Path::new(source["snapshot_root"].as_str().ok_or("aer_capacity_source")?);
    let manifest=wire::parse(&fs::read(root.join("manifest.json")).map_err(|_|"aer_capacity_source")?)
        .map_err(|_|"aer_capacity_source")?;
    if wire::hash(&manifest).map_err(|_|"aer_capacity_source")?!=source["snapshot_identity"] {return Err("aer_capacity_source");}
    let entry=&manifest["entries"]["capacity_amounts"];
    let name=entry["file"].as_str().filter(|s|!s.is_empty() && !s.contains(['/', '\\', ':'])).ok_or("aer_capacity_source")?;
    let raw=fs::read(root.join(name)).map_err(|_|"aer_capacity_source")?;
    if entry["sha256"]!=wire::sha256(&raw) {return Err("aer_capacity_source");}
    let reader=SerializedFileReader::new(Bytes::from(raw)).map_err(|_|"aer_capacity_source")?;
    let mut days=BTreeSet::new();let mut series=BTreeMap::<String,BTreeMap<i64,Option<f64>>>::new();
    for row in reader.get_row_iter(None).map_err(|_|"aer_capacity_source")? {
        let row=row.map_err(|_|"aer_capacity_source")?;
        let field=|name:&str|row.get_column_iter().find_map(|(key,value)|(key==name).then_some(value));
        let (Some(Field::Str(code)),Some(Field::Long(day)))=(field("ts_code"),field("trade_date")) else {return Err("aer_capacity_source");};
        if day.rem_euclid(DAY_NS)!=0 {return Err("aer_capacity_source");}
        let amount=match field("amount") {
            Some(Field::Double(v)) if v.is_finite()=>Some(v*1000.0),
            Some(Field::Double(_))|Some(Field::Null)=>None,
            _=>return Err("aer_capacity_source"),
        };
        days.insert(*day);
        if series.entry(code.clone()).or_default().insert(*day,amount).is_some(){return Err("aer_capacity_source");}
    }
    let days=days.into_iter().collect::<Vec<_>>();let mut averages=BTreeMap::new();
    for (code,values) in series {
        let amounts=days.iter().map(|day|values.get(day).copied().flatten()).collect::<Vec<_>>();
        for i in 19..days.len() {
            let window=&amounts[i-19..=i];
            if window.iter().all(Option::is_some) {
                let mut sum=0.0;let mut compensation=0.0;
                for amount in window.iter().flatten() {
                    let adjusted=*amount-compensation;let next=sum+adjusted;
                    compensation=(next-sum)-adjusted;sum=next;
                }
                let date=DateTime::<Utc>::from_timestamp(days[i]/1_000_000_000,0).ok_or("aer_capacity_source")?
                    .date_naive().format("%Y-%m-%d").to_string();
                averages.insert((date,code.clone()),sum/20.0);
            }
        }
    }
    Ok(Capacity {averages})
}

/// Compare filled notional to the observable amount at the signal date.
pub fn audit(capacity:&Capacity,output:&Path,references:&Value)->Result<Value> {
    let orders=aer_ledger_audit::table(output,references,"order_ledger")?;let mut checks=Vec::new();
    for row in orders {
        let shares=row["filled_shares"].as_i64().ok_or("aer_capacity_orders")?;
        if shares==0 {continue;}
        let day=row["trade_date"].as_str().ok_or("aer_capacity_orders")?;
        let signal=row["signal_date"].as_str().ok_or("aer_capacity_orders")?;
        let code=row["ts_code"].as_str().ok_or("aer_capacity_orders")?;
        let price=row["execution_price"].as_f64().ok_or("aer_capacity_orders")?;
        let notional=(shares as f64*price).abs();
        let amount=capacity.averages.get(&(signal.to_owned(),code.to_owned())).copied();
        let participation=amount.filter(|v|*v>0.0).map(|v|notional/v);
        checks.push(json!({"trade_date":day,"signal_date":signal,"code":code,"notional_cny":notional,
            "prior_adv20_cny":amount,"participation":participation,"passed":participation.is_some_and(|v|v<=0.01)}));
    }
    let passed=!checks.is_empty() && checks.iter().all(|row|row["passed"]==true);
    Ok(json!({"checks":checks,"daily_adv_passed":passed,"opening_tradability_certified":false,
        "scope":"prior signal-day observed 20-session amount; opening auction depth remains unobserved"}))
}
