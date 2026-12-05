//! Frozen, isolated engineering comparison of a FIRE cash account.
#![cfg(windows)]

#[path = "../src/trend_signal_rolling.rs"] mod trend_signal_rolling;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/stock_cash_account.rs"] mod stock_cash_account;
#[path = "../src/dividend_definition.rs"] mod dividend_definition;
#[path = "../src/stock_cash_market.rs"] mod stock_cash_market;
#[path = "../src/parquet_output.rs"] mod parquet_output;
#[path = "../src/stock_cash_tables.rs"] mod stock_cash_tables;

use serde_json::{json,Map,Value};
use sha2::{Digest,Sha256};
use std::{fs::{self,OpenOptions},io::Write,path::Path,time::Instant};

fn sha(raw: &[u8]) -> String { hex::encode(Sha256::digest(raw)) }
fn write(path: &Path, raw: &[u8]) -> Value {
    let mut file=OpenOptions::new().write(true).create_new(true).open(path).unwrap();
    file.write_all(raw).unwrap();
    json!({"sha256":sha(raw),"bytes":raw.len()})
}
fn read_pinned(path: &Path, expected: &str) -> Vec<u8> {
    let data=fs::read(path).unwrap();assert_eq!(sha(&data),expected);data
}

#[test]
#[ignore = "runs one funded FIRE account from frozen targets; Root reservation required"]
fn run_signed_fire_historical_account() {
    let start=Instant::now();
    let engineering=fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")).unwrap();
    let output=fs::canonicalize(std::env::var("QR_FIRE_ACCOUNT_OUTPUT").unwrap()).unwrap();
    assert!(output.starts_with(&engineering) && fs::read_dir(&output).unwrap().count()==0);
    let spec_raw=read_pinned(Path::new(&std::env::var("QR_FIRE_ACCOUNT_SPEC").unwrap()),
        &std::env::var("QR_FIRE_ACCOUNT_SPEC_SHA").unwrap());
    let spec:Value=serde_json::from_slice(&spec_raw).unwrap();
    assert_eq!(spec["schema"],"qr-fire-account-freeze-v1");
    let get=|name:&str| read_pinned(Path::new(spec[name]["path"].as_str().unwrap()),spec[name]["sha256"].as_str().unwrap());
    let plan_raw=get("service_plan");let plan:Value=serde_json::from_slice(&plan_raw).unwrap();
    let campaign_plan=get("campaign_plan");let target_catalog=get("target_catalog");
    let market_manifest=get("market_manifest");let market=get("market");
    let quotes=get("quotes");let targets=get("targets");
    let job=spec["job_name"].as_str().unwrap();
    let input=stock_cash_market::load_fire_historical_account(&plan,stock_cash_market::FireFrozen {
        campaign_plan:&campaign_plan,target_catalog:&target_catalog,market_manifest:&market_manifest,
        market:&market,quotes:&quotes,role_targets:&targets,
    },job).unwrap();
    let prepared=start.elapsed().as_secs_f64();
    let book=stock_cash_account::replay(&input).unwrap();
    let replayed=start.elapsed().as_secs_f64();
    let mut tables=Map::new();
    for (name,data) in stock_cash_tables::encode_book(&book,input.slippage_bps.is_some()).unwrap() {
        tables.insert(name.to_owned(),write(&output.join(format!("{name}.parquet")),&data));
    }
    let receipt=json!({"schema":"qr-fire-account-output-v1","spec_sha256":sha(&spec_raw),
        "candidate":spec["candidate"],"role":spec["role"],"cohort":spec["cohort"],"scenario":spec["scenario"],
        "tables":tables,"prepared_seconds":prepared,"replay_seconds":replayed-prepared,
        "wall_seconds":start.elapsed().as_secs_f64(),
        "limitations":["frozen target input; no native signal formation","not independently audited or signed"]});
    write(&output.join("receipt.json"),&serde_json::to_vec(&receipt).unwrap());
}
