//! Compare AER232 generated signal receipts; no account is executed.
#![cfg(windows)]

#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/metrics.rs"] mod metrics;
#[path = "../src/aer_blas.rs"] mod aer_blas;
#[path = "../src/aer_selector.rs"] mod aer_selector;
#[path = "../src/aer_formation.rs"] mod aer_formation;

use serde_json::json;
use std::{fs::{self,OpenOptions},io::Write,path::{Path,PathBuf},time::Instant};

#[test]
#[ignore = "requires the pinned AER232 formation contract"]
fn compare_frozen_style_receipts() {
    let root = fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")).unwrap();
    let output = PathBuf::from(std::env::var("QR_AER_RECEIPT_OUTPUT").unwrap());
    assert!(fs::canonicalize(output.parent().unwrap()).unwrap().starts_with(&root));
    let raw = fs::read(std::env::var("QR_AER_FORMATION_PLAN_STYLE").unwrap()).unwrap();
    let plan = wire::parse(&raw).unwrap();
    assert_eq!(wire::hash(&plan).unwrap(),"f585d0f05e025ecef1a8ec712cf693fddf96a788bd2ff9603d90ce09bc4baa3e");
    let blas = aer_blas::AerBlas::load(Path::new(&std::env::var("QR_AER_BLAS_LIBRARY").unwrap())).unwrap();
    let started = Instant::now();
    let (formation,contract) = aer_formation::from_plan(&plan,&blas).unwrap();
    let comparison = aer_formation::compare_style_receipts(&formation,&contract).unwrap();
    let passed = comparison.as_object().unwrap().values().all(|v|v["differences"]==0);
    let proof = json!({"schema":"qr-aer-style-receipt-comparison-v1","environment":"engineering",
        "status":if passed { "passed" } else { "different" },"plan_sha256":wire::hash(&plan).unwrap(),
        "comparison":comparison,"seconds":started.elapsed().as_secs_f64(),
        "scope":"three signal receipt sequences only; no account execution"});
    let mut file = OpenOptions::new().write(true).create_new(true).open(output).unwrap();
    file.write_all(wire::canonical(&proof).unwrap().as_bytes()).unwrap();
    println!("{}",wire::canonical(&proof).unwrap());
    assert!(passed,"signal receipt differences retained in proof");
}
