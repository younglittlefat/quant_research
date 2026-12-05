//! Frozen, isolated engineering comparison of one signed DCS account.
#![cfg(windows)]

#[path = "../src/trend_signal_rolling.rs"] mod trend_signal_rolling;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/stock_cash_account.rs"] mod stock_cash_account;
#[path = "../src/dividend_definition.rs"] mod dividend_definition;
#[path = "../src/stock_cash_market.rs"] mod stock_cash_market;
#[path = "../src/dividend_core_signal.rs"] mod dividend_core_signal;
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
    let data=fs::read(path).unwrap();
    assert_eq!(sha(&data),expected);
    data
}

#[test]
#[ignore = "runs one funded, isolated DCS account; Root reservation required"]
fn run_signed_dcs_continuous_candidate() {
    let start=Instant::now();
    let engineering=fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")).unwrap();
    let output=fs::canonicalize(std::env::var("QR_DCS_ACCOUNT_OUTPUT").unwrap()).unwrap();
    assert!(output.starts_with(&engineering) && fs::read_dir(&output).unwrap().count()==0);
    let raw=read_pinned(Path::new(&std::env::var("QR_DCS_ACCOUNT_SPEC").unwrap()),
        &std::env::var("QR_DCS_ACCOUNT_SPEC_SHA").unwrap());
    let spec:Value=serde_json::from_slice(&raw).unwrap();
    assert_eq!(spec["schema"],"qr-dcs-account-freeze-v1");
    let plan_raw=read_pinned(Path::new(spec["plan"]["path"].as_str().unwrap()),spec["plan"]["sha256"].as_str().unwrap());
    let paths_raw=read_pinned(Path::new(spec["paths"]["path"].as_str().unwrap()),spec["paths"]["sha256"].as_str().unwrap());
    let plan:Value=serde_json::from_slice(&plan_raw).unwrap();
    let paths:Value=serde_json::from_slice(&paths_raw).unwrap();
    let definition=fs::read(paths["definition"].as_str().unwrap()).unwrap();
    let market=stock_cash_market::load_dcs_market(&plan,&definition,|reference| {
        Ok(fs::read(paths["by_sha"][&reference.sha256].as_str().unwrap()).unwrap())
    }).unwrap();
    assert_eq!(market.candidate,spec["account"]["candidate"].as_str().unwrap());
    let candidate=market.candidate.clone();
    let formations=dividend_core_signal::form(&serde_json::to_value(&market.history).unwrap()).unwrap();
    let requests=dividend_core_signal::targets(&formations,&market.rule,market.core_weight).unwrap();
    let request_count=requests.len();
    let input=market.account("candidate","continuous","normal",requests).unwrap();
    let book=stock_cash_account::replay(&input).unwrap();
    let mut tables=Map::new();
    for (name,data) in stock_cash_tables::encode_book(&book,input.slippage_bps.is_some()).unwrap() {
        tables.insert(name.to_owned(),write(&output.join(format!("{name}.parquet")),&data));
    }
    let formation=serde_json::to_vec(&formations).unwrap();
    let formation_ref=write(&output.join("formation.json"),&formation);
    let receipt=json!({"schema":"qr-dcs-account-output-v1","spec_sha256":sha(&raw),
        "candidate":candidate,"role":"candidate","cohort":"continuous","scenario":"normal",
        "formation_rows":formations.len(),"source_target_rows":request_count,"formation":formation_ref,
        "tables":tables,"wall_seconds":start.elapsed().as_secs_f64(),
        "limitations":["historical engineering comparison; not independently audited or signed"]});
    write(&output.join("receipt.json"),&serde_json::to_vec(&receipt).unwrap());
}
