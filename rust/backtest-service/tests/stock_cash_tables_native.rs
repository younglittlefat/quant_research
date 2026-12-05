#[path = "../src/parquet_output.rs"]
mod parquet_output;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/stock_cash_account.rs"]
mod stock_cash_account;
#[path = "../src/stock_cash_tables.rs"]
mod stock_cash_tables;

use serde_json::{json, Value};
use std::path::Path;
use stock_cash_tables::{encode_book, encode_formation, FormationTable};

#[test]
fn rejects_missing_or_extra_formation_columns() {
    assert!(encode_formation(
        FormationTable::DividendSearchFormation,
        &[json!({
            "formation_date":"2025-01-03","role":"candidate","ts_code":"A","target_weight":0.5,
            "unexpected":10,
        })]
    )
    .is_err());
}

#[test]
#[ignore = "requires frozen synthetic Python/PyArrow statement fixtures and an isolated output root"]
fn writes_the_stock_cash_book_and_formation_tables() {
    let root = std::path::PathBuf::from(std::env::var_os("CASH_TABLE_EVIDENCE").unwrap());
    fn read(path: &Path) -> Value {
        serde_json::from_slice(&std::fs::read(path).unwrap()).unwrap()
    }
    let stock = root.join("stock");
    let mut index = 0;
    for filename in [
        "frozen-input.json",
        "frozen-exchange-input.json",
        "frozen-tax-aware-input.json",
        "frozen-reverse-input.json",
        "empty-input.json",
        "variant-input.json",
    ] {
        for item in read(&stock.join(filename)).as_array().unwrap() {
            index += 1;
            let source: stock_cash_account::Input = serde_json::from_value(item.clone()).unwrap();
            let explicit_slippage = source.slippage_bps.is_some();
            let account = stock_cash_account::replay(&source).unwrap();
            let output = root.join(format!("rust-stock/account-{index}"));
            std::fs::create_dir_all(&output).unwrap();
            for (table, bytes) in encode_book(&account, explicit_slippage).unwrap() {
                std::fs::write(output.join(format!("{table}.parquet")), bytes).unwrap();
            }
        }
    }
    for (family, name, profile) in [
        ("stock", "frozen_targets", FormationTable::FireTargets),
        ("stock", "formation_receipt", FormationTable::FireReceipt),
        (
            "stock-dividend",
            "formation",
            FormationTable::DividendSearchFormation,
        ),
    ] {
        let spec = read(&root.join(format!("extras/{family}/tables.json")));
        let rows = spec[name]["rows"].as_array().unwrap();
        let output = root.join(format!("rust-extras/{family}"));
        std::fs::create_dir_all(&output).unwrap();
        std::fs::write(
            output.join(format!("{name}.parquet")),
            encode_formation(profile, rows).unwrap(),
        )
        .unwrap();
    }
}
