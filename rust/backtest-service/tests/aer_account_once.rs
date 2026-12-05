//! One explicitly reserved engineering account; no signing or service writes.
#![cfg(windows)]

#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/metrics.rs"] mod metrics;
#[path = "../src/aer_blas.rs"] mod aer_blas;
#[path = "../src/aer_selector.rs"] mod aer_selector;
#[path = "../src/aer_formation.rs"] mod aer_formation;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/etf_account.rs"] mod etf_account;
#[path = "../src/aer_market.rs"] mod aer_market;

use std::{fs::{self,OpenOptions},io::Write,path::{Path,PathBuf},time::Instant};

#[test]
#[ignore = "executes one funded engineering account; Root reservation required"]
fn replay_one_frozen_aer_account() {
    let output = PathBuf::from(std::env::var("QR_AER_ACCOUNT_OUTPUT").unwrap());
    let root = fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")).unwrap();
    assert!(fs::canonicalize(output.parent().unwrap()).unwrap().starts_with(&root));
    let plan_raw = fs::read(std::env::var("QR_AER_ACCOUNT_PLAN").unwrap()).unwrap();
    assert_eq!(wire::sha256(&plan_raw), std::env::var("QR_AER_ACCOUNT_PLAN_FILE_SHA").unwrap());
    let plan = wire::parse(&plan_raw).unwrap();
    let account = std::env::var("QR_AER_ACCOUNT_ID").unwrap();
    assert!(wire::digest(&account));
    let blas = aer_blas::AerBlas::load(Path::new(&std::env::var("QR_AER_BLAS_LIBRARY").unwrap())).unwrap();
    let started = Instant::now();
    let (formed, contract) = aer_formation::from_plan(&plan, &blas).expect("formation failed");
    let input = aer_market::account_input(&plan, &contract, &formed, "candidate", "normal", &account)
        .expect("market input failed");
    let prepared_seconds = started.elapsed().as_secs_f64();
    let book = aer_market::replay(&input).expect("account replay failed");
    let replay_seconds = started.elapsed().as_secs_f64() - prepared_seconds;
    let mut file = OpenOptions::new().write(true).create_new(true).open(output).unwrap();
    file.write_all(serde_json::to_string(&book).unwrap().as_bytes()).unwrap();
    file.write_all(b"\n").unwrap();
    println!("prepared_seconds={prepared_seconds} replay_seconds={replay_seconds}");
}
