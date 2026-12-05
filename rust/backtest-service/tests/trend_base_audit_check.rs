//! Explicit engineering-only audit driver. It does not execute an account.
//! Paths and output SHA are frozen by the invoking engineering fixture; this
//! driver independently verifies the actual account bytes and source objects.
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

use serde_json::json;
use std::{fs::{self, OpenOptions}, io::Write, path::{Path, PathBuf}, time::Instant};

fn env(name: &str) -> String { std::env::var(name).unwrap_or_else(|_| panic!("missing {name}")) }

#[test]
#[ignore = "requires an independently frozen engineering account and source paths"]
fn audit_one_frozen_account() {
    let input = PathBuf::from(env("QR_TREND_AUDIT_INPUT"));
    let digest = env("QR_TREND_AUDIT_INPUT_SHA");
    let output = PathBuf::from(env("QR_TREND_AUDIT_OUTPUT"));
    let root = fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205"))
        .expect("engineering root missing");
    let parent = fs::canonicalize(output.parent().expect("output has no parent"))
        .expect("audit output parent missing");
    assert!(parent.starts_with(&root), "audit output is outside the isolated engineering root");
    let started = Instant::now();
    let bytes = fs::read(&input).expect("cannot read frozen account output");
    assert!(wire::digest(&digest) && wire::sha256(&bytes) == digest, "account output digest differs");
    let book = wire::parse(&bytes).expect("invalid frozen account output");
    let input_verified = started.elapsed().as_secs_f64();
    let audit = trend_replay::audit::audit_frozen(&book, Path::new(&env("QR_TREND_AUDIT_QUOTES")),
        Path::new(&env("QR_TREND_AUDIT_EVENTS")), Path::new(&env("QR_TREND_AUDIT_RUNTIME")),
        &env("QR_TREND_AUDIT_COHORT"), &env("QR_TREND_AUDIT_SCENARIO"))
        .expect("independent audit rejected the frozen account");
    let result = json!({"schema":"qr-trend-native-independent-audit-check-v1",
        "account_sha256":digest,"account_bytes":bytes.len(),"audit":audit,
        "input_validation_seconds":input_verified,
        "audit_seconds":started.elapsed().as_secs_f64()-input_verified});
    let mut target = OpenOptions::new().write(true).create_new(true).open(output)
        .expect("audit output already exists or cannot be created");
    target.write_all(serde_json::to_string(&result).unwrap().as_bytes()).unwrap();
    target.write_all(b"\n").unwrap();
}
