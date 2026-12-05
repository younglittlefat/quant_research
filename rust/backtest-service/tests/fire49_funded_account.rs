//! One engineering-only account from the original FIRE49-02 source formation.
#![cfg(windows)]

#[path = "../src/dividend_definition.rs"]
mod dividend_definition;
#[path = "../src/parquet_output.rs"]
mod parquet_output;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/stock_cash_account.rs"]
mod stock_cash_account;
#[path = "../src/stock_cash_ledger_audit.rs"]
mod stock_cash_ledger_audit;
#[path = "../src/stock_cash_market.rs"]
mod stock_cash_market;
#[path = "../src/stock_cash_tables.rs"]
mod stock_cash_tables;
#[path = "../src/trend_signal_rolling.rs"]
mod trend_signal_rolling;

use chrono::NaiveDate;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    fs,
    path::{Path, PathBuf},
    time::Instant,
};
use stock_cash_ledger_audit::TableRef;

fn digest(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

fn check(reference: &Value) -> Vec<u8> {
    let bytes = fs::read(reference["path"].as_str().unwrap()).unwrap();
    assert_eq!(reference["bytes"], bytes.len());
    assert_eq!(reference["sha256"], digest(&bytes));
    bytes
}

fn data(reference: &Value) -> Value {
    serde_json::from_slice(&check(reference)).unwrap()
}

fn path_env(name: &str) -> PathBuf {
    PathBuf::from(std::env::var_os(name).unwrap())
}

#[test]
#[ignore = "funds one historical FIRE49-02 account; coordinate before the single run"]
fn runs_fire49_from_original_rust_formation() {
    let start = Instant::now();
    let raw = fs::read(path_env("QR_FIRE49_FUNDED_SPEC")).unwrap();
    let spec_sha = digest(&raw);
    assert_eq!(
        spec_sha,
        std::env::var("QR_FIRE49_FUNDED_SPEC_SHA").unwrap()
    );
    let specification: Value = serde_json::from_slice(&raw).unwrap();
    assert_eq!(
        specification["schema"],
        "qr-fire49-source-and-funded-account-freeze-v1"
    );
    let root = Path::new(
        r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205",
    )
    .canonicalize()
    .unwrap();
    let out = path_env("QR_FIRE49_FUNDED_OUTPUT").canonicalize().unwrap();
    assert_eq!(out.parent(), Some(root.as_path()));
    assert_eq!(out.read_dir().unwrap().count(), 0);
    let approved = data(&specification["service_plan"]);
    let market = stock_cash_market::load_fire_native197_market(
        &approved,
        &check(&specification["market_manifest"]),
        &check(&specification["market"]),
        &check(&specification["quotes"]),
        |reference| {
            let path = reference["sha256"]
                .as_str()
                .and_then(|sha| specification["by_sha"][sha]["path"].as_str());
            Ok(path
                .and_then(|path| fs::read(path).ok())
                .unwrap_or_default())
        },
    )
    .unwrap();
    assert_eq!(market.item(), "FIRE49-02");
    let formation = data(&specification["formation"]);
    let dates = |reference: &Value, key: Option<&str>| -> Vec<NaiveDate> {
        let document = data(reference);
        key.map_or(&document, |key| &document[key])
            .as_array()
            .unwrap()
            .iter()
            .map(|day| NaiveDate::parse_from_str(day.as_str().unwrap(), "%Y-%m-%d").unwrap())
            .collect()
    };
    let financial: [Vec<u8>; 6] = [
        "balance_detail",
        "income_detail",
        "income",
        "cashflow",
        "indicator",
        "eps_supplement",
    ]
    .map(|table| check(&formation["source"]["projected"][table]));
    let input = market
        .form_fire49_account(
            "candidate",
            "normal",
            stock_cash_market::Fire49Input {
                formation_calendar: &dates(&formation["calendar"], Some("calendar")),
                disclosure_calendar: &dates(&formation["disclosure_calendar"], None),
                financial: std::array::from_fn(|i| financial[i].as_slice()),
                formation_features: &check(&formation["source"]["projected"]["formation_features"]),
            },
        )
        .unwrap();
    let prepared = start.elapsed().as_secs_f64();
    let run = Instant::now();
    let book = stock_cash_account::replay(&input).unwrap();
    let replay_seconds = run.elapsed().as_secs_f64();
    let write = Instant::now();
    let tables = stock_cash_tables::encode_book(&book, false).unwrap();
    let mut refs = BTreeMap::new();
    for (name, bytes) in tables {
        fs::write(out.join(format!("{name}.parquet")), &bytes).unwrap();
        refs.insert(
            name.to_owned(),
            TableRef {
                sha256: digest(&bytes),
                bytes: bytes.len() as u64,
            },
        );
    }
    let write_seconds = write.elapsed().as_secs_f64();
    let reread = Instant::now();
    let audit = stock_cash_ledger_audit::audit(&input, &out, &refs);
    let receipt = json!({"spec_sha256":spec_sha,"original_run_id":specification["original_run_id"],"original_artifact":specification["original_artifact"],
        "role":"candidate","cohort":"continuous","scenario":"normal","tables":refs,"formation_rows":input.targets.len(),
        "prepared_seconds":prepared,"replay_seconds":replay_seconds,"write_seconds":write_seconds,"audit_seconds":reread.elapsed().as_secs_f64(),
        "wall_seconds":start.elapsed().as_secs_f64(), "audit":match &audit {Ok(value)=>json!(value),Err(error)=>json!({"status":"failed","code":error.code,"error":error.detail})}});
    fs::write(
        out.join("receipt.json"),
        serde_json::to_vec_pretty(&receipt).unwrap(),
    )
    .unwrap();
    let audit = audit.unwrap();
    assert_eq!(
        audit.exchange_rows, 0,
        "FIRE49 historical candidate has no predecessor shares at record date"
    );
}
