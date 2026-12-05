//! Read-only T43 persisted-ledger audit. No account replay is performed.
#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/trend_base.rs"] mod trend_base;
#[path = "../src/trend_signal.rs"] mod trend_signal;
#[path = "../src/trend_signal_cluster.rs"] mod trend_signal_cluster;
#[path = "../src/trend_signal_components.rs"] mod trend_signal_components;
#[path = "../src/trend_signal_csv.rs"] mod trend_signal_csv;
#[path = "../src/trend_signal_formation.rs"] mod trend_signal_formation;
#[path = "../src/trend_signal_momentum.rs"] mod trend_signal_momentum;
#[path = "../src/trend_signal_rolling.rs"] mod trend_signal_rolling;
#[path = "../src/trend_signal_source.rs"] mod trend_signal_source;
#[path = "../src/trend_signal_volatility.rs"] mod trend_signal_volatility;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/trend_replay.rs"] mod trend_replay;
#[path = "../src/trend_base_readback.rs"] mod trend_base_readback;
#[path = "../src/trend_base_t43_audit.rs"] mod trend_base_t43_audit;

use serde_json::json;
use std::{fs,path::{Path,PathBuf},time::Instant};

fn env(name: &str) -> String { std::env::var(name).unwrap_or_else(|_| panic!("missing {name}")) }

#[test]
#[ignore = "read-only check of a previously frozen T43 account"]
fn audit_one_t43_account() {
    let started=Instant::now();
    let freeze_raw=fs::read(env("QR_T43_AUDIT_FREEZE")).unwrap();
    assert_eq!(wire::sha256(&freeze_raw),env("QR_T43_AUDIT_FREEZE_SHA"));
    let freeze=wire::parse(&freeze_raw).unwrap();
    let root=PathBuf::from(env("QR_T43_AUDIT_ACCOUNT"));
    let receipt_raw=fs::read(root.join("receipt.json")).unwrap();
    assert_eq!(wire::sha256(&receipt_raw),env("QR_T43_AUDIT_RECEIPT_SHA"));
    let receipt=wire::parse(&receipt_raw).unwrap();
    assert_eq!(receipt["cohort"],"cash_start_2020");
    assert_eq!(receipt["role"],"candidate");
    assert_eq!(receipt["scenario"],"normal");
    let book=trend_base_readback::decode_book(|name| {
        let raw=fs::read(root.join(name)).map_err(|_| error::Error::bad("missing_t43_table"))?;
        let reference=&receipt["tables"][name];
        if reference["sha256"].as_str()!=Some(wire::sha256(&raw).as_str())
            || reference["bytes"].as_u64()!=Some(raw.len() as u64) {
            return Err(error::Error::bad("t43_table_changed"));
        }
        Ok(raw)
    }).expect("T43 persisted Parquet rejected");
    let source=|name: &str| freeze["source_refs"][name]["path"].as_str().unwrap().to_owned();
    let audit=trend_base_t43_audit::audit_frozen(&book,Path::new(&source("quotes")),Path::new(&source("runtime")),
        Path::new(&source("admission")),Path::new(&source("events")),"normal")
        .expect("independent T43 audit rejected the account");
    let mut tampered=book.clone();
    let old=tampered["daily_account"][1]["cash_after"].as_f64().unwrap();
    tampered["daily_account"][1]["cash_after"]=json!(old+1.0);
    assert!(trend_base_t43_audit::audit_frozen(&tampered,Path::new(&source("quotes")),Path::new(&source("runtime")),
        Path::new(&source("admission")),Path::new(&source("events")),"normal").is_err());
    println!("{}",json!({"schema":"qr-t43-independent-ledger-check-v1","status":"passed",
        "account_receipt_sha256":env("QR_T43_AUDIT_RECEIPT_SHA"),"audit":audit,
        "tampered_cash":"rejected","wall_seconds":started.elapsed().as_secs_f64()}));
}
