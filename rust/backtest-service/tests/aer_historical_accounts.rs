//! Three historical AER account paths using authenticated formation witnesses.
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
#[path = "../src/aer_historical_witness.rs"] mod aer_historical_witness;
#[path = "../src/aer_ledger_audit.rs"] mod aer_ledger_audit;
#[path = "../src/parquet_output.rs"] mod parquet_output;
#[path = "../src/stock_cash_account.rs"] mod stock_cash_account;
#[path = "../src/stock_cash_tables.rs"] mod stock_cash_tables;
#[path = "../src/etf_account_tables.rs"] mod etf_account_tables;

use serde_json::{json,Map,Value};
use std::{fs::{self,OpenOptions},io::Write,path::{Path,PathBuf},time::Instant};

fn save(path:&Path,data:&[u8])->Value {
    let mut file=OpenOptions::new().write(true).create_new(true).open(path).unwrap();
    file.write_all(data).unwrap();
    json!({"sha256":wire::sha256(data),"bytes":data.len()})
}

fn spec()->(Value,String) {
    let raw=fs::read(std::env::var("QR_AER_HISTORICAL_SPEC").unwrap()).unwrap();
    let sha=wire::sha256(&raw);
    assert_eq!(sha,std::env::var("QR_AER_HISTORICAL_SPEC_SHA").unwrap());
    let value=wire::parse(&raw).unwrap();
    assert_eq!(value["schema"],"qr-aer-historical-account-freeze-v1");
    (value,sha)
}

fn account(case:&Value)->etf_account::Input {
    let plan_ref=&case["plan"];
    let raw=fs::read(plan_ref["path"].as_str().unwrap()).unwrap();
    assert_eq!(wire::sha256(&raw),plan_ref["sha256"].as_str().unwrap());
    assert_eq!(raw.len() as u64,plan_ref["bytes"].as_u64().unwrap());
    let plan=wire::parse(&raw).unwrap();
    aer_historical_witness::account(&plan,&case["target"],&case["manifest"],&case["account"])
        .expect("historical AER source or market preparation failed")
}

#[test]
#[ignore = "checks authenticated source witnesses without running accounts"]
fn prepare_three_historical_aer_sources() {
    let (spec,sha)=spec();
    let root=fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")).unwrap();
    let output=PathBuf::from(std::env::var("QR_AER_HISTORICAL_PREP_OUTPUT").unwrap());
    assert!(fs::canonicalize(output.parent().unwrap()).unwrap().starts_with(root));
    let started=Instant::now();
    let mut results=Vec::new();
    for case in spec["cases"].as_array().unwrap() {
        let input=account(case);
        results.push(json!({"item":case["item"],"sessions":input.sessions.len(),"codes":input.codes.len(),
            "decisions":input.target_event_dates.len(),"session_marks":input.session.is_some()}));
    }
    assert_eq!(results.len(),3);
    let proof=json!({"schema":"qr-aer-historical-source-v1","status":"passed","spec_sha256":sha,
        "results":results,"wall_seconds":started.elapsed().as_secs_f64(),
        "scope":"signed formation and source projection only; no funded accounts"});
    save(&output,wire::canonical(&proof).unwrap().as_bytes());
}

#[test]
#[ignore = "runs three funded engineering accounts; Root reservation required"]
fn run_three_historical_aer_accounts() {
    let (spec,sha)=spec();
    let root=fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")).unwrap();
    let output=fs::canonicalize(PathBuf::from(std::env::var("QR_AER_HISTORICAL_OUTPUT").unwrap())).unwrap();
    assert!(output.starts_with(root) && fs::read_dir(&output).unwrap().count()==0);
    let started=Instant::now();
    let mut receipts=Vec::new();
    for case in spec["cases"].as_array().unwrap() {
        let item=case["item"].as_str().unwrap();
        let tick=Instant::now();
        let input=account(case);
        let dir=output.join(item);fs::create_dir(&dir).unwrap();
        let book=etf_account::replay(&input).expect("historical AER account failed");
        let mut tables=Map::new();
        for (name,data) in etf_account_tables::encode_book(&book).unwrap() {
            tables.insert(name.to_owned(),save(&dir.join(format!("{name}.parquet")),&data));
        }
        assert_eq!(tables.len(),5);
        let rows=input.sessions.iter().zip(&input.targets).map(|(day,weights)| {
            let mut row=Map::new();row.insert("formation_date".to_owned(),json!(day));
            for (code,weight) in input.codes.iter().zip(weights) {row.insert(code.clone(),json!(weight));}
            Value::Object(row)
        }).collect::<Vec<_>>();
        let targets=etf_account_tables::encode_frozen_targets(&input.codes,&rows).unwrap();
        tables.insert("frozen_targets".to_owned(),save(&dir.join("frozen_targets.parquet"),&targets));
        let audit=aer_ledger_audit::audit(&input,&dir,&Value::Object(tables.clone())).unwrap();
        let receipt=json!({"item":item,"role":"candidate","scenario":"normal",
            "computation_id":case["account"]["computation_id"],"tables":tables,"ledger_audit":audit,
            "seconds":tick.elapsed().as_secs_f64()});
        save(&dir.join("receipt.json"),wire::canonical(&receipt).unwrap().as_bytes());
        receipts.push(receipt);
    }
    assert_eq!(receipts.len(),3);
    let proof=json!({"schema":"qr-aer-historical-accounts-v1","status":"formed_and_ledger_audited",
        "spec_sha256":sha,"accounts":receipts,"wall_seconds":started.elapsed().as_secs_f64(),
        "limitations":["signed historical targets used as input", "candidate accounts only", "not signed"]});
    save(&output.join("receipt.json"),wire::canonical(&proof).unwrap().as_bytes());
}
