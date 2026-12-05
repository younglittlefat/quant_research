#[path = "../src/error.rs"] mod error;
#[path = "../src/parquet_output.rs"] mod parquet_output;
#[path = "../src/trend_base_tables.rs"] mod trend_base_tables;

use bytes::Bytes;
use parquet::{basic::Type, file::reader::{FileReader, SerializedFileReader}};
use serde_json::{json, Value};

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

#[test]
fn encodes_eight_typed_tables_and_cash_market_value_as_integer() {
    let encoded = trend_base_tables::encode_native_book(&cash_book()).unwrap();
    assert_eq!(encoded.len(), 8);
    assert!(encoded.contains_key("targets.parquet"));
    let daily = SerializedFileReader::new(Bytes::from(encoded["daily_account.parquet"].clone())).unwrap();
    let metadata = daily.metadata().file_metadata();
    assert_eq!(metadata.num_rows(), 2);
    assert_eq!(metadata.schema_descr().num_columns(), 11);
    assert_eq!(metadata.schema_descr().column(7).physical_type(), Type::INT64);
    let equity = SerializedFileReader::new(Bytes::from(encoded["daily_equity.parquet"].clone())).unwrap();
    assert_eq!(equity.metadata().file_metadata().schema_descr().column(0).physical_type(), Type::INT64);
    let fills = SerializedFileReader::new(Bytes::from(encoded["fills.parquet"].clone())).unwrap();
    assert_eq!(fills.metadata().file_metadata().num_rows(), 0);
    assert_eq!(fills.metadata().file_metadata().schema_descr().num_columns(), 15);
}

#[test]
fn rejects_unknown_fields_missing_columns_and_inconsistent_cash() {
    let mut book = cash_book();
    book["daily_account"][0]["market_value"] = json!(1.0);
    assert!(trend_base_tables::encode_native_book(&book).is_err());
    book = cash_book();
    book["fills"] = json!([{"trade_date":"2020-01-03"}]);
    assert!(trend_base_tables::encode_native_book(&book).is_err());
    book = cash_book();
    book["execution_contract"][0]["extra"] = json!(true);
    assert!(trend_base_tables::encode_native_book(&book).is_err());
}
