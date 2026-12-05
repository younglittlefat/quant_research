//! Read-only evaluation of one frozen matrix. No account replay is performed.
#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/metrics.rs"] mod metrics;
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
#[path = "../src/trend_base_evaluation.rs"] mod trend_base_evaluation;

use std::{fs, path::{Path, PathBuf}};

fn env(name: &str) -> String { std::env::var(name).unwrap_or_else(|_| panic!("missing {name}")) }

#[test]
#[ignore = "read-only check of a frozen historical plan and existing matrix output"]
fn evaluate_frozen_matrix() {
    let plan_raw = fs::read(env("QR_TREND_EVAL_PLAN")).expect("plan missing");
    let plan = wire::parse(&plan_raw).expect("invalid plan");
    let packet = fs::read(env("QR_TREND_EVAL_PACKET")).expect("packet missing");
    let workload = fs::read(plan["execution"]["workload_ref"]["path"].as_str().unwrap())
        .expect("workload missing");
    let scope = trend_replay::matrix::from_original(&plan,&packet,&workload).expect("plan rejected");
    let review = fs::read(plan["execution"]["economic_review_ref"]["path"].as_str().unwrap())
        .expect("review missing");
    let root = PathBuf::from(env("QR_TREND_EVAL_BOOKS"));
    let receipt_bytes = fs::read(root.join("receipt.json")).expect("receipt missing");
    assert_eq!(wire::sha256(&receipt_bytes),env("QR_TREND_EVAL_RECEIPT_SHA"),"receipt hash differs");
    let receipt = wire::parse(&receipt_bytes).expect("invalid receipt");
    assert_eq!(receipt["cohort"],scope.cohort());
    let accounts = receipt["accounts"].as_array().unwrap();
    assert_eq!(accounts.len(),scope.physical_accounts().len());
    let mut books = Vec::new();
    for (index,(job,account)) in scope.physical_accounts().iter().zip(accounts).enumerate() {
        assert_eq!(account["index"].as_u64(),Some(index as u64));
        assert_eq!(account["role"],job.role);
        assert_eq!(account["scenario"],job.scenario);
        let dir = root.join(format!("account-{index:02}"));
        let book = trend_base_readback::decode_book(|name| {
            let bytes = fs::read(Path::new(&dir).join(name)).map_err(|_| error::Error::bad("missing"))?;
            let reference = &account["tables"][name];
            if reference["bytes"].as_u64() != Some(bytes.len() as u64)
                || reference["sha256"].as_str() != Some(wire::sha256(&bytes).as_str()) {
                return Err(error::Error::bad("account_bytes_changed"));
            }
            Ok(bytes)
        }).expect("persisted book rejected");
        books.push(book);
    }
    let result = trend_base_evaluation::evaluate(&scope,&books,&review).expect("evaluation failed");
    println!("{}",serde_json::to_string(&result).unwrap());
    assert_eq!(result["status"],"matched","see the complete difference report above");
}
