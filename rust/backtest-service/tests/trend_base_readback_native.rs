#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/parquet_output.rs"] mod parquet_output;
#[path = "../src/trend_base_tables.rs"] mod trend_base_tables;
#[path = "../src/trend_base_readback.rs"] mod trend_base_readback;

use serde_json::{json, Value};
use std::collections::BTreeMap;

fn cash_book() -> Value {
    let daily = |day| json!({"trade_date":day,"cash_before":100000.0,"signed_fill_notional":0.0,
        "cost":0.0,"settlement_cashflow":0.0,"cash_after":100000.0,"receivables":0.0,
        "market_value":0.0,"reported_nav":100000.0,"nav":1.0,"position_count":0});
    json!({"daily_account":[daily("2020-01-02"),daily("2020-01-03")],
        "daily_equity":[{"trade_date":"2020-01-02","equity":100000.0,"daily_return":0.0},
                        {"trade_date":"2020-01-03","equity":100000.0,"daily_return":0.0}],
        "decisions":[{"formation_date":"2020-01-02","portfolio_json":"{}",
                      "result_json":"{}","execution_in_window":true}],
        "execution_contract":[{"delay":1,"cost":1.0,"initial_cash":100000.0,
                               "engine_version":"trend_cash_share_v2_decimal"}],
        "fills":[],"positions":[],"native_targets":[],"corporate_actions":[]})
}

fn decode(tables: &BTreeMap<String, Vec<u8>>) -> error::Result<Value> {
    trend_base_readback::decode_book(|name| tables.get(name).cloned().ok_or_else(|| error::Error::bad("missing")))
}

#[test]
fn reads_all_eight_tables_and_detects_modified_values() {
    let original = cash_book();
    let tables = trend_base_tables::encode_native_book(&original).unwrap();
    let readback = decode(&tables).unwrap();
    let counts = trend_base_readback::compare_original(&readback, &original).unwrap();
    assert_eq!(counts.len(), 8);
    assert_eq!(counts["daily_account"], 22);
    let mut tampered = readback.clone();
    tampered["daily_account"][0]["reported_nav"] = json!(100000.01);
    assert!(trend_base_readback::compare_original(&tampered, &original).is_err());
    let mut tampered = readback;
    tampered["daily_equity"][0]["daily_return"] = json!(-0.0);
    assert!(trend_base_readback::compare_original(&tampered, &original).is_err());
}

#[test]
fn rejects_wrong_schema_and_wrong_cash_market_dtype() {
    let mut tables = trend_base_tables::encode_native_book(&cash_book()).unwrap();
    tables.insert("fills.parquet".into(), tables["positions.parquet"].clone());
    assert!(decode(&tables).is_err());
    let mut tables = trend_base_tables::encode_native_book(&cash_book()).unwrap();
    tables.insert("daily_account.parquet".into(), tables["daily_equity.parquet"].clone());
    assert!(decode(&tables).is_err());
}

#[test]
fn rejects_tampered_pandas_index_metadata() {
    let mut tables = trend_base_tables::encode_native_book(&cash_book()).unwrap();
    let bytes = tables.get_mut("daily_equity.parquet").unwrap();
    let wanted = br#""index_columns":[]"#;
    let changed = br#""index_columns":{}"#;
    let offset = bytes.windows(wanted.len()).position(|v| v == wanted).expect("metadata missing");
    bytes[offset..offset+wanted.len()].copy_from_slice(changed);
    assert!(decode(&tables).is_err());
}

#[test]
#[ignore = "read-only check of explicitly frozen account Parquet files"]
fn reads_frozen_account_from_disk() {
    let root = std::path::PathBuf::from(std::env::var("QR_TREND_READBACK_DIR").unwrap());
    let raw = std::fs::read(root.join("book.json")).unwrap();
    let reference: Value = serde_json::from_slice(&raw).unwrap();
    let book = trend_base_readback::decode_book(|name|
        std::fs::read(root.join(name)).map_err(|_| error::Error::bad("missing"))).unwrap();
    let counts = trend_base_readback::compare_original(&book, &reference).unwrap();
    println!("{}", serde_json::to_string(&counts).unwrap());
}
