//! Selected historical trend account comparisons using authenticated targets.
#![cfg(windows)]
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
#[path = "../src/trend_signal_volatility.rs"] mod trend_signal_volatility;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/trend_replay.rs"] mod trend_replay;
#[path = "../src/trend_historical_witness.rs"] mod trend_historical_witness;

use serde_json::{json,Map,Value};
use std::{fs::{self,OpenOptions},io::Write,path::{Path,PathBuf},time::Instant};

fn save(path:&Path,data:&[u8])->Value {
    let mut file=OpenOptions::new().write(true).create_new(true).open(path).unwrap();
    file.write_all(data).unwrap();
    json!({"sha256":wire::sha256(data),"bytes":data.len()})
}
fn read(reference:&Value)->Value {
    let raw=fs::read(reference["path"].as_str().unwrap()).unwrap();
    assert_eq!(wire::sha256(&raw),reference["sha256"].as_str().unwrap());
    assert_eq!(raw.len() as u64,reference["bytes"].as_u64().unwrap());
    wire::parse(&raw).unwrap()
}
fn spec()->(Value,String) {
    let raw=fs::read(std::env::var("QR_TREND_HISTORICAL_SPEC").unwrap()).unwrap();
    let sha=wire::sha256(&raw);
    assert_eq!(sha,std::env::var("QR_TREND_HISTORICAL_SPEC_SHA").unwrap());
    let value=wire::parse(&raw).unwrap();
    assert_eq!(value["schema"],"qr-trend-historical-account-freeze-v1");
    (value,sha)
}
fn prepared(case:&Value)->trend_historical_witness::Prepared {
    let plan=read(&case["plan"]);
    trend_historical_witness::prepare(&plan,case["account"]["computation_id"].as_str().unwrap(),
        &case["manifest"],&case["targets"],&case["runtime"],&case["quotes"],&case["events"])
        .expect("historical trend source preparation failed")
}
fn root()->PathBuf {
    fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")).unwrap()
}

#[test]
#[ignore = "reads authenticated source witnesses without running financial accounts"]
fn prepare_eight_trend_witnesses() {
    let (spec,sha)=spec();
    let output=PathBuf::from(std::env::var("QR_TREND_HISTORICAL_PREP_OUTPUT").unwrap());
    assert!(fs::canonicalize(output.parent().unwrap()).unwrap().starts_with(root()));
    let started=Instant::now();let mut results=Vec::new();
    for case in spec["cases"].as_array().unwrap() {
        let _=prepared(case);
        results.push(case["item"].clone());
    }
    assert_eq!(results.len(),8);
    let proof=json!({"schema":"qr-trend-historical-source-v1","status":"passed","spec_sha256":sha,
        "items":results,"wall_seconds":started.elapsed().as_secs_f64(),"scope":"signed targets and market only; no accounts"});
    save(&output,wire::canonical(&proof).unwrap().as_bytes());
}

#[test]
#[ignore = "audits a previously signed book without running a financial account"]
fn audit_one_signed_trend_book() {
    let (spec,sha)=spec();
    let selected=std::env::var("QR_TREND_HISTORICAL_ITEM").unwrap();
    let cases=spec["cases"].as_array().unwrap().iter().filter(|case|case["item"]==selected).collect::<Vec<_>>();
    assert_eq!(cases.len(),1);
    let raw=fs::read(std::env::var("QR_TREND_HISTORICAL_BOOK").unwrap()).unwrap();
    assert_eq!(wire::sha256(&raw),std::env::var("QR_TREND_HISTORICAL_BOOK_SHA").unwrap());
    let book=wire::parse(&raw).unwrap();
    let output=PathBuf::from(std::env::var("QR_TREND_HISTORICAL_AUDIT_OUTPUT").unwrap());
    assert!(fs::canonicalize(output.parent().unwrap()).unwrap().starts_with(root()));
    let started=Instant::now();
    let result=trend_historical_witness::audit_existing(prepared(cases[0]),&book).expect("signed historical ledger audit failed");
    let receipt=json!({"schema":"qr-trend-historical-signed-book-audit-v1","status":"passed",
        "item":selected,"spec_sha256":sha,"book_sha256":wire::sha256(&raw),
        "audit":result,"wall_seconds":started.elapsed().as_secs_f64(),"scope":"existing signed rows only"});
    save(&output,wire::canonical(&receipt).unwrap().as_bytes());
}

#[test]
#[ignore = "runs one funded engineering account; Root reservation required"]
fn run_one_trend_witness() {
    assert_eq!(std::env::var("QR_TREND_HISTORICAL_SCOPE").unwrap(),"one_candidate_normal_account");
    let (spec,sha)=spec();
    let output=fs::canonicalize(PathBuf::from(std::env::var("QR_TREND_HISTORICAL_OUTPUT").unwrap())).unwrap();
    assert!(output.starts_with(root()) && fs::read_dir(&output).unwrap().count()==0);
    let selected=std::env::var("QR_TREND_HISTORICAL_ITEM").unwrap();
    let cases=spec["cases"].as_array().unwrap().iter().filter(|case|case["item"]==selected).collect::<Vec<_>>();
    assert_eq!(cases.len(),1);
    let started=Instant::now();let mut receipts=Vec::new();
    for case in cases {
        let item=case["item"].as_str().unwrap();let tick=Instant::now();
        let source=prepared(case);
        let (book,audit)=trend_historical_witness::replay_and_audit(source).expect("trend account or independent audit failed");
        let dir=output.join(item);fs::create_dir(&dir).unwrap();
        let mut tables=Map::new();
        for (name,bytes) in trend_base_tables::encode_native_book(&book).unwrap() {
            tables.insert(name.clone(),save(&dir.join(&name),&bytes));
        }
        assert_eq!(tables.len(),8);
        let receipt=json!({"item":item,"role":"candidate","scenario":"normal",
            "computation_id":case["account"]["computation_id"],"tables":tables,"ledger_audit":audit,
            "seconds":tick.elapsed().as_secs_f64()});
        save(&dir.join("receipt.json"),wire::canonical(&receipt).unwrap().as_bytes());
        receipts.push(receipt);
    }
    assert_eq!(receipts.len(),1);
    let proof=json!({"schema":"qr-trend-historical-accounts-v1","status":"formed_and_ledger_audited",
        "spec_sha256":sha,"accounts":receipts,"wall_seconds":started.elapsed().as_secs_f64(),
        "limitations":["signed historical targets used as input","candidate accounts only","not signed"]});
    save(&output.join("receipt.json"),wire::canonical(&proof).unwrap().as_bytes());
}
