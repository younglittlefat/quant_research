//! Check the reusable AER account stage against a registered reconstruction plan.
#![cfg(windows)]
#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/plan.rs"] mod plan;
#[path = "../src/metrics.rs"] mod metrics;
#[path = "../src/aer_blas.rs"] mod aer_blas;
#[path = "../src/aer_selector.rs"] mod aer_selector;
#[path = "../src/aer_formation.rs"] mod aer_formation;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/etf_account.rs"] mod etf_account;
#[path = "../src/aer_market.rs"] mod aer_market;
#[path = "../src/aer_ledger_audit.rs"] mod aer_ledger_audit;
#[path = "../src/aer_capacity.rs"] mod aer_capacity;
#[path = "../src/aer_evaluation.rs"] mod aer_evaluation;
#[path = "../src/native_sealing.rs"] mod native_sealing;
#[path = "../src/parquet_output.rs"] mod parquet_output;
#[path = "../src/stock_cash_account.rs"] mod stock_cash_account;
#[path = "../src/stock_cash_tables.rs"] mod stock_cash_tables;
#[path = "../src/etf_account_tables.rs"] mod etf_account_tables;
#[path = "../src/aer_execution.rs"] mod aer_execution;

use serde_json::json;
use std::{fs::{self,OpenOptions},io::Write,path::{Path,PathBuf},time::Instant};

#[test]
#[ignore = "evaluates existing audited accounts without replay"]
fn evaluate_existing_aer_accounts() {
    let raw=fs::read(std::env::var("QR_AER_EXECUTION_PLAN").unwrap()).unwrap();
    assert_eq!(wire::sha256(&raw),std::env::var("QR_AER_EXECUTION_PLAN_SHA").unwrap());
    let plan=wire::parse(&raw).unwrap();
    let existing=PathBuf::from(std::env::var("QR_AER_EXISTING_OUTPUT").unwrap());
    let receipt=wire::parse(&fs::read(existing.join("receipt.json")).unwrap()).unwrap();
    let old_audit=wire::parse(&fs::read(existing.join("audit.json")).unwrap()).unwrap();
    let capacity=wire::parse(&fs::read(std::env::var("QR_AER_CAPACITY_INPUT").unwrap()).unwrap()).unwrap();
    let mut audit=old_audit["audit"].clone();
    let checks=audit["accounts"].as_array_mut().unwrap();
    let capacities=capacity["accounts"].as_array().unwrap();
    assert_eq!(checks.len(),capacities.len());
    for (row,cap) in checks.iter_mut().zip(capacities) {
        assert_eq!(row["role"],cap["role"]);assert_eq!(row["scenario"],cap["scenario"]);
        row["audit"]["capacity"]=cap["capacity"].clone();
    }
    let blas=aer_blas::AerBlas::load(Path::new(&std::env::var("QR_AER_BLAS_LIBRARY").unwrap())).unwrap();
    let prepared=aer_execution::prepare(&plan,&blas).unwrap();
    let result=aer_evaluation::evaluate(&plan,prepared.formation(),&existing,&receipt,&audit).unwrap();
    native_sealing::validate_stress_reference(&plan["accounts"],&result["stress_reference"]).unwrap();
    let path=PathBuf::from(std::env::var("QR_AER_EVALUATION_OUTPUT").unwrap());
    let mut file=OpenOptions::new().write(true).create_new(true).open(path).unwrap();
    file.write_all(wire::canonical(&result).unwrap().as_bytes()).unwrap();
}

#[test]
#[ignore = "audits capacity of existing engineering accounts without replay"]
fn audit_existing_aer_capacity() {
    let plan_raw=fs::read(std::env::var("QR_AER_EXECUTION_PLAN").unwrap()).unwrap();
    assert_eq!(wire::sha256(&plan_raw),std::env::var("QR_AER_EXECUTION_PLAN_SHA").unwrap());
    let plan=wire::parse(&plan_raw).unwrap();
    let existing=PathBuf::from(std::env::var("QR_AER_EXISTING_OUTPUT").unwrap());
    let receipt=wire::parse(&fs::read(existing.join("receipt.json")).unwrap()).unwrap();
    let capacity=aer_capacity::from_plan(&plan).expect("capacity source failed");
    let mut audits=Vec::new();
    for account in receipt["accounts"].as_array().unwrap() {
        let directory=existing.join(account["computation_id"].as_str().unwrap());
        let result=aer_capacity::audit(&capacity,&directory,&account["tables"]).expect("capacity audit failed");
        audits.push(json!({"role":account["role"],"scenario":account["scenario"],"capacity":result}));
    }
    let proof=json!({"schema":"qr-aer-existing-capacity-v1","status":"passed","accounts":audits,
        "scope":"read existing accounts only"});
    let output=PathBuf::from(std::env::var("QR_AER_CAPACITY_OUTPUT").unwrap());
    let mut file=OpenOptions::new().write(true).create_new(true).open(output).unwrap();
    file.write_all(wire::canonical(&proof).unwrap().as_bytes()).unwrap();
}

#[test]
#[ignore = "runs a registered AER account matrix; Root reservation required"]
fn replay_and_audit_aer_matrix() {
    let plan_raw=fs::read(std::env::var("QR_AER_EXECUTION_PLAN").unwrap()).unwrap();
    assert_eq!(wire::sha256(&plan_raw),std::env::var("QR_AER_EXECUTION_PLAN_SHA").unwrap());
    let plan=wire::parse(&plan_raw).unwrap();
    let root=fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")).unwrap();
    let output=fs::canonicalize(PathBuf::from(std::env::var("QR_AER_EXECUTION_OUTPUT").unwrap())).unwrap();
    assert!(output.starts_with(root) && fs::read_dir(&output).unwrap().count()==0);
    let blas=aer_blas::AerBlas::load(Path::new(&std::env::var("QR_AER_BLAS_LIBRARY").unwrap())).unwrap();
    let started=Instant::now();
    let prepared=aer_execution::prepare(&plan,&blas).expect("AER source preparation failed");
    assert_eq!(prepared.account_count(),plan["accounts"].as_array().unwrap().len());
    let receipt=aer_execution::replay(&prepared,&output).expect("AER account execution failed");
    let replay_seconds=started.elapsed().as_secs_f64();
    let independent=aer_execution::prepare(&plan,&blas).expect("AER audit source preparation failed");
    let audit=aer_execution::audit(&independent,&output,&receipt).expect("AER independent audit failed");
    let result=json!({"schema":"qr-aer-reconstruction-stage-proof-v1","status":"formed_and_audited",
        "plan_sha256":wire::hash(&plan).unwrap(),"accounts":receipt["accounts"].as_array().unwrap().len(),
        "replay_seconds":replay_seconds,"total_seconds":started.elapsed().as_secs_f64(),"audit":audit,
        "limitations":["evaluation and service signing are not included","deployed Base is a frozen input"]});
    let data=wire::canonical(&result).unwrap();
    let mut file=OpenOptions::new().write(true).create_new(true).open(output.join("audit.json")).unwrap();
    file.write_all(data.as_bytes()).unwrap();
}
