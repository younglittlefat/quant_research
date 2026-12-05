//! Explicit engineering matrix runner. This ignored test executes 18 funded
//! accounts and MUST NOT be invoked without Root's single-owner reservation.
//! It does not audit, sign, publish or implement recovery.
#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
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

use serde_json::{json, Value};
use std::{fs::{self,OpenOptions},io::Write,path::{Path,PathBuf}};

fn env(name: &str) -> String { std::env::var(name).unwrap_or_else(|_| panic!("missing {name}")) }

fn create(path: &Path, bytes: &[u8]) -> error::Result<Value> {
    let mut file=OpenOptions::new().write(true).create_new(true).open(path)
        .map_err(|_| error::Error::bad("trend_matrix_output_create_failed"))?;
    file.write_all(bytes).map_err(|_| error::Error::bad("trend_matrix_output_write_failed"))?;
    Ok(json!({"sha256":wire::sha256(bytes),"bytes":bytes.len()}))
}

#[test]
#[ignore = "runs 18 funded engineering accounts; Root reservation required"]
fn execute_one_frozen_matrix() {
    let root=fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205"))
        .expect("engineering root unavailable");
    let out=fs::canonicalize(PathBuf::from(env("QR_TREND_MATRIX_OUTPUT_DIR"))).expect("output directory missing");
    assert!(out.starts_with(&root),"matrix output outside engineering root");
    assert_eq!(fs::read_dir(&out).unwrap().count(),0,"output directory is not empty");
    let plan_raw=fs::read(env("QR_TREND_MATRIX_PLAN")).expect("plan missing");
    let plan_sha=env("QR_TREND_MATRIX_PLAN_FILE_SHA");
    assert!(wire::digest(&plan_sha) && wire::sha256(&plan_raw)==plan_sha,"plan file SHA differs");
    let plan=wire::parse(&plan_raw).expect("plan JSON invalid");
    let workload=fs::read(plan["execution"]["workload_ref"]["path"].as_str().expect("workload path missing"))
        .expect("workload missing");
    let packet=fs::read(env("QR_TREND_MATRIX_PACKET")).expect("packet missing");
    let scope=trend_replay::matrix::from_original(&plan,&packet,&workload).expect("frozen matrix rejected");
    assert_eq!(scope.physical_accounts().len(),18);
    assert_eq!(scope.logical_accounts().len(),21);
    let mut accounts=Vec::new();
    let work=trend_replay::matrix::execute_frozen(&scope,|index,job,book| {
        let dir=out.join(format!("account-{index:02}"));
        fs::create_dir(&dir).map_err(|_| error::Error::bad("trend_matrix_output_create_failed"))?;
        let raw=wire::canonical(&book)?.into_bytes();
        let book_ref=create(&dir.join("book.json"),&raw)?;
        let mut tables=serde_json::Map::new();
        for (name,bytes) in trend_base_tables::encode_native_book(&book)? {
            let reference=create(&dir.join(&name),&bytes)?;
            tables.insert(name,reference);
        }
        accounts.push(json!({"index":index,"role":job.role,"scenario":job.scenario,
                             "book":book_ref,"tables":tables}));
        Ok(())
    }).expect("matrix execution or encoding failed");
    let logical:Vec<_>=scope.logical_accounts().iter().map(|a|
        json!({"role":a.role,"scenario":a.scenario,"physical":a.physical})).collect();
    let receipt=json!({"schema":"qr-trend62-matrix-engineering-output-v1",
        "status":"formed_not_audited","plan_file_sha256":plan_sha,"packet_sha256":wire::sha256(&packet),
        "workload_sha256":wire::sha256(&workload),"cohort":scope.cohort(),"accounts":accounts,
        "logical_accounts":logical,"work":work,
        "limitations":["no independent audit or evaluation","not signed or admitted to a service"]});
    create(&out.join("receipt.json"),wire::canonical(&receipt).unwrap().as_bytes()).unwrap();
}
