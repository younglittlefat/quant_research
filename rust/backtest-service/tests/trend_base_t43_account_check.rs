//! One explicitly authorized T43 2020 candidate/normal engineering account.
//! It MUST NOT be run without Root's exclusive financial-account reservation.
#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/metrics.rs"] mod metrics;
#[path = "../src/aer_blas.rs"] mod aer_blas;
#[path = "../src/parquet_output.rs"] mod parquet_output;
#[path = "../src/trend_base_tables.rs"] mod trend_base_tables;
#[path = "../src/trend_base.rs"] mod trend_base;
#[path = "../src/trend_signal.rs"] mod trend_signal;
#[path = "../src/trend_signal_cluster.rs"] mod trend_signal_cluster;
#[path = "../src/trend_signal_components.rs"] mod trend_signal_components;
#[path = "../src/trend_signal_csv.rs"] mod trend_signal_csv;
#[path = "../src/trend_signal_formation.rs"] mod trend_signal_formation;
#[path = "../src/trend_signal_momentum.rs"] mod trend_signal_momentum;
#[path = "../src/trend_signal_rolling.rs"] mod trend_signal_rolling;
#[path = "../src/trend_signal_source.rs"] mod trend_signal_source;
#[path = "../src/trend_signal_t43.rs"] mod trend_signal_t43;
#[path = "../src/trend_signal_volatility.rs"] mod trend_signal_volatility;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/trend_replay.rs"] mod trend_replay;
#[path = "../src/trend_base_t43.rs"] mod trend_base_t43;

use serde_json::{json,Value};
use std::{fs::{self,OpenOptions},io::Write,path::{Path,PathBuf},time::Instant};

fn env(name: &str) -> String { std::env::var(name).unwrap_or_else(|_| panic!("missing {name}")) }

fn create(path: &Path, bytes: &[u8]) -> Value {
    let mut file=OpenOptions::new().write(true).create_new(true).open(path).expect("cannot create output");
    file.write_all(bytes).unwrap();
    json!({"sha256":wire::sha256(bytes),"bytes":bytes.len()})
}

#[test]
#[ignore = "runs one funded account; explicit Root reservation required"]
fn replay_one_t43_candidate_normal() {
    assert_eq!(env("QR_T43_ACCOUNT_SCOPE"),"single_cash_start_2020_candidate_normal");
    let root=fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205"))
        .expect("engineering root unavailable");
    let out=fs::canonicalize(PathBuf::from(env("QR_T43_ACCOUNT_OUTPUT"))).expect("output directory missing");
    assert!(out.starts_with(root.join("proofs")),"output outside isolated proof root");
    assert_eq!(fs::read_dir(&out).unwrap().count(),0,"output directory not empty");
    let freeze_raw=fs::read(env("QR_T43_ACCOUNT_FREEZE")).unwrap();
    assert_eq!(wire::sha256(&freeze_raw),env("QR_T43_ACCOUNT_FREEZE_SHA"));
    let freeze=wire::parse(&freeze_raw).unwrap();
    assert_eq!(freeze["schema"],"qr-t43-native-signal-freeze-v1");
    assert_eq!(freeze["cohort"],"cash_start_2020");
    let path=|name: &str| freeze["source_refs"][name]["path"].as_str().unwrap().to_owned();
    let blas=aer_blas::AerBlas::load(Path::new(&env("QR_T43_ACCOUNT_BLAS"))).expect("BLAS rejected");
    let started=Instant::now();
    let book=trend_base_t43::account(Path::new(&path("quotes")),Path::new(&path("runtime")),
        Path::new(&path("admission")),Path::new(&path("events")),trend_signal_t43::Arm::Trend,"normal",&blas)
        .expect("native T43 account failed");
    let account_seconds=started.elapsed().as_secs_f64();
    let raw=wire::canonical(&book).unwrap().into_bytes();
    let book_ref=create(&out.join("book.json"),&raw);
    let mut tables=serde_json::Map::new();
    for (name,bytes) in trend_base_tables::encode_native_book(&book).expect("table encoding failed") {
        tables.insert(name.clone(),create(&out.join(&name),&bytes));
    }
    let receipt=json!({"schema":"qr-t43-native-account-work-v1","status":"formed_not_audited",
        "cohort":"cash_start_2020","role":"candidate","scenario":"normal","book":book_ref,
        "tables":tables,"account_seconds":account_seconds,"wall_seconds":started.elapsed().as_secs_f64(),
        "limitations":["independent audit and signed comparison required","not a service signature"]});
    create(&out.join("receipt.json"),wire::canonical(&receipt).unwrap().as_bytes());
}
