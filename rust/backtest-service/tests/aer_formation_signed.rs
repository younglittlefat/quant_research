//! Signal-only comparison against two admitted AER formation contracts.
#![cfg(windows)]

#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/metrics.rs"] mod metrics;
#[path = "../src/aer_blas.rs"] mod aer_blas;
#[path = "../src/aer_selector.rs"] mod aer_selector;
#[path = "../src/aer_formation.rs"] mod aer_formation;

use serde_json::json;
use std::{fs::{self, OpenOptions}, io::Write, path::{Path, PathBuf}, time::Instant};

#[test]
#[ignore = "requires the pinned OpenBLAS DLL and admitted AER formation contracts"]
fn compare_two_frozen_formation_sequences() {
    let output = PathBuf::from(std::env::var("QR_AER_FORMATION_OUTPUT").unwrap());
    let root = fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")).unwrap();
    let parent = fs::canonicalize(output.parent().unwrap()).unwrap();
    assert!(parent.starts_with(&root), "engineering output outside isolated root");
    let blas = aer_blas::AerBlas::load(Path::new(&std::env::var("QR_AER_BLAS_LIBRARY").unwrap())).unwrap();
    let mut results = Vec::new();
    let mut plans = vec![std::env::var("QR_AER_FORMATION_PLAN_STYLE").unwrap(),
                         std::env::var("QR_AER_FORMATION_PLAN_DURATION").unwrap()];
    if let Ok(unpaired) = std::env::var("QR_AER_FORMATION_PLAN_UNPAIRED") { plans.push(unpaired); }
    for plan_path in plans {
        let raw = fs::read(&plan_path).unwrap();
        let plan = wire::parse(&raw).unwrap();
        let started = Instant::now();
        let (formed, reference) = aer_formation::from_plan(&plan, &blas).unwrap();
        let mut wrong = plan.clone();
        wrong["execution"]["original_comparison"] = json!(!plan["execution"]["original_comparison"].as_bool().unwrap());
        assert!(aer_formation::from_plan(&wrong,&blas).is_err(),"original comparison scope was not enforced");
        let formation_seconds = started.elapsed().as_secs_f64();
        let comparison = aer_formation::compare_targets(&formed, &reference).unwrap();
        results.push(json!({"plan_file_sha256":wire::sha256(&raw),"plan_sha256":wire::hash(&plan).unwrap(),
            "item":plan["execution"]["item"],"cohort":plan["execution"]["cohort"],
            "formation_seconds":formation_seconds,"comparison_seconds":started.elapsed().as_secs_f64()-formation_seconds,
            "comparison":comparison}));
    }
    let status = results.iter().all(|row| row["comparison"]["roles"].as_object().unwrap().values()
        .all(|role| role["bit_differences"] == 0));
    let proof = json!({"schema":"qr-aer-frozen-formation-comparison-v1", "environment":"engineering",
        "status":if status { "passed" } else { "different" },"blas_sha256":aer_blas::OPENBLAS_SHA256,
        "scope":"signal formation only; no account, audit, signature or service admission", "results":results});
    let bytes = format!("{}\n", serde_json::to_string(&proof).unwrap());
    let mut file = OpenOptions::new().write(true).create_new(true).open(output).unwrap();
    file.write_all(bytes.as_bytes()).unwrap();
    println!("{}", serde_json::to_string(&proof).unwrap());
    assert!(status, "frozen AER target differences recorded");
}
