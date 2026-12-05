//! Encode an already formed engineering book; this does not execute an account.
#![cfg(windows)]

#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/parquet_output.rs"] mod parquet_output;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/stock_cash_account.rs"] mod stock_cash_account;
#[path = "../src/stock_cash_tables.rs"] mod stock_cash_tables;
#[path = "../src/etf_account.rs"] mod etf_account;
#[path = "../src/etf_account_tables.rs"] mod etf_account_tables;

use serde_json::json;
use std::{fs::{self,OpenOptions},io::Write,path::{Path,PathBuf}};

#[test]
#[ignore = "requires the archived AER engineering book"]
fn write_existing_aer_book_tables() {
    let root = fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")).unwrap();
    let output = fs::canonicalize(PathBuf::from(std::env::var("QR_AER_TABLE_OUTPUT_DIR").unwrap())).unwrap();
    assert!(output.starts_with(&root) && fs::read_dir(&output).unwrap().count() == 0);
    let raw = fs::read(std::env::var("QR_AER_TABLE_INPUT").unwrap()).unwrap();
    assert_eq!(wire::sha256(&raw), std::env::var("QR_AER_TABLE_INPUT_SHA").unwrap());
    let book = wire::parse(&raw).unwrap();
    let mut references = serde_json::Map::new();
    for (name, data) in etf_account_tables::encode_book_rows(&book).expect("table encoding failed") {
        let mut file = OpenOptions::new().write(true).create_new(true).open(output.join(format!("{name}.parquet"))).unwrap();
        file.write_all(&data).unwrap();
        references.insert(name.to_owned(),json!({"sha256":wire::sha256(&data),"bytes":data.len()}));
    }
    let receipt = json!({"schema":"qr-aer-book-table-output-v1","book_sha256":wire::sha256(&raw),"tables":references});
    let mut file = OpenOptions::new().write(true).create_new(true).open(output.join("receipt.json")).unwrap();
    file.write_all(wire::canonical(&receipt).unwrap().as_bytes()).unwrap();
}
