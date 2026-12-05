//! Form and serialize AER232 targets/receipts without running an account.
#![cfg(windows)]

#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/metrics.rs"] mod metrics;
#[path = "../src/aer_blas.rs"] mod aer_blas;
#[path = "../src/aer_selector.rs"] mod aer_selector;
#[path = "../src/aer_formation.rs"] mod aer_formation;
#[path = "../src/parquet_output.rs"] mod parquet_output;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/stock_cash_account.rs"] mod stock_cash_account;
#[path = "../src/stock_cash_tables.rs"] mod stock_cash_tables;
#[path = "../src/etf_account.rs"] mod etf_account;
#[path = "../src/etf_account_tables.rs"] mod etf_account_tables;

use chrono::{DateTime,Utc};
use serde_json::{json,Map,Value};
use std::{fs::{self,OpenOptions},io::Write,path::{Path,PathBuf}};

fn write(path: &Path, bytes: &[u8]) -> Value {
    let mut file = OpenOptions::new().write(true).create_new(true).open(path).unwrap();
    file.write_all(bytes).unwrap();
    json!({"sha256":wire::sha256(bytes),"bytes":bytes.len()})
}

#[test]
#[ignore = "requires the pinned AER232 formation contract"]
fn write_style_formation_tables() {
    let root = fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")).unwrap();
    let output = fs::canonicalize(PathBuf::from(std::env::var("QR_AER_FORMATION_TABLE_ROOT").unwrap())).unwrap();
    assert!(output.starts_with(&root) && fs::read_dir(&output).unwrap().count()==0);
    let raw = fs::read(std::env::var("QR_AER_FORMATION_PLAN_STYLE").unwrap()).unwrap();
    let plan = wire::parse(&raw).unwrap();
    assert_eq!(wire::hash(&plan).unwrap(),"f585d0f05e025ecef1a8ec712cf693fddf96a788bd2ff9603d90ce09bc4baa3e");
    let blas = aer_blas::AerBlas::load(Path::new(&std::env::var("QR_AER_BLAS_LIBRARY").unwrap())).unwrap();
    let (formation,_) = aer_formation::from_plan(&plan,&blas).unwrap();
    let mut references = Map::new();
    for role in ["candidate","matched","fixed_dividend"] {
        let directory = output.join(role);
        fs::create_dir(&directory).unwrap();
        let mut target_rows = Vec::new();
        for (day, values) in formation.dates().iter().zip(&formation.roles[role]) {
            let date = DateTime::<Utc>::from_timestamp(day / 1_000_000_000,0).unwrap().date_naive().format("%Y-%m-%d").to_string();
            let mut row = Map::new();
            row.insert("formation_date".to_owned(),json!(date));
            for (code,value) in formation.codes().iter().zip(values) { row.insert(code.clone(),json!(value)); }
            target_rows.push(Value::Object(row));
        }
        let target = etf_account_tables::encode_frozen_targets(formation.codes(),&target_rows).unwrap();
        let receipt = if role=="fixed_dividend" {
            etf_account_tables::encode_aer232_fixed_receipt(&formation.receipts[role]).unwrap()
        } else { etf_account_tables::encode_aer232_formation(&formation.receipts[role]).unwrap() };
        references.insert(role.to_owned(),json!({"targets":write(&directory.join("targets.parquet"),&target),
            "receipt":write(&directory.join("receipt.parquet"),&receipt)}));
    }
    let manifest = json!({"schema":"qr-aer-formation-tables-v1","plan_sha256":wire::hash(&plan).unwrap(),"roles":references});
    write(&output.join("manifest.json"),wire::canonical(&manifest).unwrap().as_bytes());
}
