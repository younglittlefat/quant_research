#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/etf_account.rs"]
mod etf_account;
#[path = "../src/etf_account_tables.rs"]
mod etf_account_tables;
#[path = "../src/parquet_output.rs"]
mod parquet_output;
#[path = "../src/stock_cash_account.rs"]
mod stock_cash_account;
#[path = "../src/stock_cash_tables.rs"]
mod stock_cash_tables;

use etf_account_tables::{encode_aer232_formation, encode_book, encode_frozen_targets};
use serde_json::{json, Value};
use std::path::Path;

#[test]
fn split_ratio_text_matches_original_mixed_pandas_columns() {
    use bytes::Bytes;
    use parquet::{file::reader::{FileReader, SerializedFileReader}, record::Field};
    fn row(phase:&str, ratio:Value) -> Value {
        json!({"trade_date":"2021-03-01","posting_session":"2021-03-01","item_id":"fixture",
            "cost_bps":5,"event_id":"event","ts_code":"510300.SH","phase":phase,"entitled_shares":0,
            "cash_per_share":0.0,"entitlement_cny":0.0,"cash_after":50000.0,"receivable_after":0.0,
            "window_id":"fixture","shares_before":0,"shares_after":0,"shares_delta":0,"split_ratio":ratio})
    }
    fn ratios(actions:Vec<Value>) -> Vec<String> {
        let book=json!({"daily_equity":[],"order_ledger":[],"holding_ledger":[],"dividend_entitlements":[],
            "corporate_action_ledger":actions,"branch_counts":{},"account_version":"fixture",
            "execution_policy":{},"execution_lag":1,"cost_contract":"fixture","target_event_dates":[],
            "unexecuted_terminal_event":false});
        let data=etf_account_tables::encode_book_rows(&book).unwrap();
        let reader=SerializedFileReader::new(Bytes::from(data["corporate_action_ledger"].clone())).unwrap();
        reader.get_row_iter(None).unwrap().map(|row|row.unwrap().get_column_iter()
            .find_map(|(name,value)|if name=="split_ratio" {match value {Field::Str(v)=>Some(v.clone()),_=>None}} else {None})
            .unwrap_or_default()).collect()
    }
    assert_eq!(ratios(vec![row("record_close",Value::Null),row("split_pre_open",json!(3))]),["", "3.0"]);
    assert_eq!(ratios(vec![row("split_pre_open",json!(3))]),["3"]);
    assert_eq!(ratios(vec![row("record_close",Value::Null),row("split_pre_open",json!(3)),
        row("split_pre_open",json!("1.5"))]),["", "3", "1.5"]);
}

#[test]
fn rejects_duplicate_or_misdeclared_target_columns() {
    let row = json!({"formation_date":"2025-01-03","A":0.6,"B":0.4});
    assert!(encode_frozen_targets(&["A".into(), "A".into()], &[row]).is_err());
}

#[test]
#[ignore = "requires frozen synthetic Python/PyArrow statement fixtures and an isolated output root"]
fn writes_the_etf_account_book_and_formation_tables() {
    let root = std::path::PathBuf::from(std::env::var_os("CASH_TABLE_EVIDENCE").unwrap());
    fn read(path: &Path) -> Value {
        serde_json::from_slice(&std::fs::read(path).unwrap()).unwrap()
    }
    let etf = root.join("etf");
    let mut index = 0;
    for filename in [
        "frozen-input.json",
        "empty-input.json",
        "variant-input.json",
    ] {
        for item in read(&etf.join(filename)).as_array().unwrap() {
            index += 1;
            let source: etf_account::Input = serde_json::from_value(item.clone()).unwrap();
            let account = etf_account::replay(&source).unwrap();
            let output = root.join(format!("rust-etf/account-{index}"));
            std::fs::create_dir_all(&output).unwrap();
            for (table, bytes) in encode_book(&account).unwrap() {
                std::fs::write(output.join(format!("{table}.parquet")), bytes).unwrap();
            }
        }
    }
    let spec = read(&root.join("extras/etf/tables.json"));
    let output = root.join("rust-extras/etf");
    std::fs::create_dir_all(&output).unwrap();
    let targets = &spec["frozen_targets"];
    let codes = targets["fields"]
        .as_array()
        .unwrap()
        .iter()
        .skip(1)
        .map(|field| field[0].as_str().unwrap().to_owned())
        .collect::<Vec<_>>();
    let receipt =
        encode_aer232_formation(spec["formation_receipt"]["rows"].as_array().unwrap()).unwrap();
    std::fs::write(output.join("formation_receipt.parquet"), receipt).unwrap();
    let weights = encode_frozen_targets(&codes, targets["rows"].as_array().unwrap()).unwrap();
    std::fs::write(output.join("frozen_targets.parquet"), weights).unwrap();
}
