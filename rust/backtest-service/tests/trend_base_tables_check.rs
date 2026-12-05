//! Encode one already-frozen native account to Parquet; no funds are run.
//! The outer engineering fixture independently checks original signed tables.
#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/parquet_output.rs"] mod parquet_output;
#[path = "../src/trend_base_tables.rs"] mod trend_base_tables;

use serde_json::json;
use std::{fs::{self, OpenOptions}, io::Write, path::{Path, PathBuf}, time::Instant};

fn env(name: &str) -> String { std::env::var(name).unwrap_or_else(|_| panic!("missing {name}")) }

#[test]
#[ignore = "requires an already frozen engineering account output"]
fn encode_one_frozen_book() {
    let started = Instant::now();
    let input = PathBuf::from(env("QR_TREND_TABLE_INPUT"));
    let digest = env("QR_TREND_TABLE_INPUT_SHA");
    let output = fs::canonicalize(PathBuf::from(env("QR_TREND_TABLE_OUTPUT_DIR")))
        .expect("missing isolated output directory");
    let root = fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205"))
        .expect("missing engineering root");
    assert!(output.starts_with(&root), "output is outside the isolated engineering root");
    let raw = fs::read(input).expect("missing frozen native account");
    assert!(wire::digest(&digest) && wire::sha256(&raw) == digest, "native account SHA differs");
    let book = wire::parse(&raw).expect("native account JSON invalid");
    let input_seconds = started.elapsed().as_secs_f64();
    let encoded = trend_base_tables::encode_native_book(&book).expect("trend table projection failed");
    let encode_seconds = started.elapsed().as_secs_f64() - input_seconds;
    let mut members = serde_json::Map::new();
    for (name, bytes) in encoded {
        assert!(!name.contains(['/', '\\']));
        let path = output.join(&name);
        let mut file = OpenOptions::new().write(true).create_new(true).open(path).expect("table already exists");
        file.write_all(&bytes).expect("table write failed");
        members.insert(name, json!({"sha256":wire::sha256(&bytes),"bytes":bytes.len()}));
    }
    let manifest = json!({"schema":"qr-trend-native-parquet-check-v1","account_sha256":digest,
        "account_bytes":raw.len(),"tables":members,
        "seconds":{"input_validation":input_seconds,"encoding":encode_seconds,
                   "through_write":started.elapsed().as_secs_f64()}});
    let mut file = OpenOptions::new().write(true).create_new(true).open(output.join("manifest.json"))
        .expect("manifest already exists");
    file.write_all(serde_json::to_string(&manifest).unwrap().as_bytes()).unwrap();
    file.write_all(b"\n").unwrap();
}
