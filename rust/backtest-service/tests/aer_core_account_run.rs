//! Five AER255 candidate accounts from native targets and frozen market data.
#![cfg(windows)]

#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/metrics.rs"] mod metrics;
#[path = "../src/aer_blas.rs"] mod aer_blas;
#[path = "../src/aer_selector.rs"] mod aer_selector;
#[path = "../src/aer_formation.rs"] mod aer_formation;
#[path = "../src/aer_core_signal.rs"] mod aer_core_signal;
#[path = "../src/aer_core_market.rs"] mod aer_core_market;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/etf_account.rs"] mod etf_account;
#[path = "../src/aer_market.rs"] mod aer_market;
#[path = "../src/aer_ledger_audit.rs"] mod aer_ledger_audit;
#[path = "../src/parquet_output.rs"] mod parquet_output;
#[path = "../src/stock_cash_account.rs"] mod stock_cash_account;
#[path = "../src/stock_cash_tables.rs"] mod stock_cash_tables;
#[path = "../src/etf_account_tables.rs"] mod etf_account_tables;

use serde_json::{json,Map,Value};
use std::{collections::BTreeSet,fs::{self,OpenOptions},io::Write,path::{Path,PathBuf},time::Instant};

fn save(path:&Path, data:&[u8]) -> Value {
    let mut file=OpenOptions::new().write(true).create_new(true).open(path).unwrap();
    file.write_all(data).unwrap();
    json!({"sha256":wire::sha256(data),"bytes":data.len()})
}

#[test]
#[ignore = "reads frozen market and signed target fixtures; does not run accounts"]
fn check_five_aer255_sources_without_accounts() {
    let root=fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")).unwrap();
    let output=PathBuf::from(std::env::var("QR_AER255_PREP_OUTPUT").unwrap());
    assert!(fs::canonicalize(output.parent().unwrap()).unwrap().starts_with(root));
    let spec_raw=fs::read(std::env::var("QR_AER255_ACCOUNT_SPEC").unwrap()).unwrap();
    assert_eq!(wire::sha256(&spec_raw),std::env::var("QR_AER255_ACCOUNT_SPEC_SHA").unwrap());
    let spec=wire::parse(&spec_raw).unwrap();
    assert_eq!(spec["schema"],"qr-aer255-account-freeze-v1");
    let fixture_raw=fs::read(spec["fixture"]["path"].as_str().unwrap()).unwrap();
    assert_eq!(wire::sha256(&fixture_raw),spec["fixture"]["sha256"].as_str().unwrap());
    let fixture=wire::parse(&fixture_raw).unwrap();
    let blas=aer_blas::AerBlas::load(Path::new(&std::env::var("QR_AER_BLAS_LIBRARY").unwrap())).unwrap();
    let started=Instant::now();
    let mut results=Vec::new();
    let mut failures=0usize;
    for case in fixture["cases"].as_array().unwrap() {
        let item=case["item"].as_str().unwrap();
        let plan_ref=&spec["plans"][item];
        let plan_raw=fs::read(plan_ref["path"].as_str().unwrap()).unwrap();
        assert_eq!(wire::sha256(&plan_raw),plan_ref["sha256"].as_str().unwrap());
        let plan=wire::parse(&plan_raw).unwrap();
        let id=spec["accounts"][item]["computation_id"].as_str().unwrap();
        let input=aer_core_market::candidate(&plan,"normal",id,&blas).expect("AER255 source preparation failed");
        let dates=case["expected_dates"].as_array().unwrap();
        let expected=case["expected"].as_array().unwrap();
        assert_eq!(input.sessions.len(),dates.len());
        assert_eq!(input.targets.len(),expected.len());
        let mut diff=0usize;
        for (i,row) in input.targets.iter().enumerate() {
            assert_eq!(input.sessions[i],dates[i].as_str().unwrap());
            let old=expected[i].as_array().unwrap();assert_eq!(row.len(),old.len());
            diff+=row.iter().zip(old).filter(|(a,b)|a.to_bits()!=b.as_f64().unwrap().to_bits()).count();
        }
        let old=case["expected_decisions"].as_array().unwrap().iter().map(|v|v.as_str().unwrap()).collect::<Vec<_>>();
        let events_match=input.target_event_dates.iter().map(String::as_str).eq(old);
        if diff>0 || !events_match {failures+=1;}
        results.push(json!({"item":item,"sessions":input.sessions.len(),"target_values":input.targets.len()*input.codes.len(),
            "bit_differences":diff,"decisions":input.target_event_dates.len(),"decisions_match":events_match}));
    }
    let proof=json!({"schema":"qr-aer255-source-preparation-v1","status":if failures==0 {"passed"} else {"different"},
        "environment":"engineering","spec_sha256":wire::sha256(&spec_raw),"results":results,
        "wall_seconds":started.elapsed().as_secs_f64(),"scope":"raw pinned inputs and Rust signals, no account"});
    save(&output,wire::canonical(&proof).unwrap().as_bytes());
    assert_eq!(failures,0,"inspect source preparation comparison");
}

#[test]
#[ignore = "runs five funded engineering accounts; Root reservation required"]
fn run_five_aer255_candidate_accounts() {
    let root=fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")).unwrap();
    let output=fs::canonicalize(PathBuf::from(std::env::var("QR_AER255_ACCOUNT_OUTPUT").unwrap())).unwrap();
    assert!(output.starts_with(&root) && fs::read_dir(&output).unwrap().count()==0);
    let spec_raw=fs::read(std::env::var("QR_AER255_ACCOUNT_SPEC").unwrap()).unwrap();
    assert_eq!(wire::sha256(&spec_raw),std::env::var("QR_AER255_ACCOUNT_SPEC_SHA").unwrap());
    let spec=wire::parse(&spec_raw).unwrap();
    assert_eq!(spec["schema"],"qr-aer255-account-freeze-v1");
    let fixture_raw=fs::read(spec["fixture"]["path"].as_str().unwrap()).unwrap();
    assert_eq!(wire::sha256(&fixture_raw),spec["fixture"]["sha256"].as_str().unwrap());
    assert_eq!(fixture_raw.len() as u64,spec["fixture"]["bytes"].as_u64().unwrap());
    let fixture=wire::parse(&fixture_raw).unwrap();
    assert_eq!(fixture["schema"],"qr-aer255-frozen-signal-fixture-v1");
    let blas=aer_blas::AerBlas::load(Path::new(&std::env::var("QR_AER_BLAS_LIBRARY").unwrap())).unwrap();
    let available=fixture["cases"].as_array().unwrap().iter().map(|case|case["item"].as_str().unwrap())
        .collect::<BTreeSet<_>>();
    let requested=std::env::var("QR_AER255_ACCOUNT_ONLY").ok();
    let chosen=requested.as_deref().map(|value|value.split(',').collect::<BTreeSet<_>>());
    if let Some(chosen)=&chosen {assert!(!chosen.is_empty() && chosen.is_subset(&available));}
    let mut receipts=Vec::new();
    let started=Instant::now();
    for case in fixture["cases"].as_array().unwrap() {
        let item=case["item"].as_str().unwrap();
        if chosen.as_ref().is_some_and(|selected|!selected.contains(item)) {continue;}
        let account=&spec["accounts"][item];
        let id=account["computation_id"].as_str().unwrap();
        assert!(wire::digest(id) && account["role"]=="candidate" && account["scenario"]=="normal");
        let tick=Instant::now();
        let plan_ref=&spec["plans"][item];
        let plan_raw=fs::read(plan_ref["path"].as_str().unwrap()).unwrap();
        assert_eq!(wire::sha256(&plan_raw),plan_ref["sha256"].as_str().unwrap());
        assert_eq!(plan_raw.len() as u64,plan_ref["bytes"].as_u64().unwrap());
        let plan=wire::parse(&plan_raw).unwrap();
        let input_account=aer_core_market::candidate(&plan,"normal",id,&blas)
            .expect("AER255 source or market preparation failed");
        let dir=output.join(item);
        fs::create_dir(&dir).unwrap();
        let book=etf_account::replay(&input_account).expect("AER255 account replay failed");
        let mut tables=Map::new();
        for (name,data) in etf_account_tables::encode_book(&book).expect("AER255 table encoding failed") {
            tables.insert(name.to_owned(),save(&dir.join(format!("{name}.parquet")),&data));
        }
        assert_eq!(tables.len(),5);
        let mut target_rows=Vec::new();
        for (day,weights) in input_account.sessions.iter().zip(&input_account.targets) {
            let mut row=Map::new();row.insert("formation_date".to_owned(),json!(day));
            for (code,weight) in input_account.codes.iter().zip(weights) {row.insert(code.clone(),json!(weight));}
            target_rows.push(Value::Object(row));
        }
        let targets=etf_account_tables::encode_frozen_targets(&input_account.codes,&target_rows).unwrap();
        tables.insert("frozen_targets".to_owned(),save(&dir.join("frozen_targets.parquet"),&targets));
        let audit=aer_ledger_audit::audit(&input_account,&dir,&Value::Object(tables.clone()))
            .expect("AER255 independent ledger audit failed");
        let receipt=json!({"item":item,"role":"candidate","scenario":"normal","computation_id":id,
            "source_reference":"original account ID used only for engineering comparison",
            "tables":tables,"ledger_audit":audit,"seconds":tick.elapsed().as_secs_f64()});
        save(&dir.join("receipt.json"),wire::canonical(&receipt).unwrap().as_bytes());
        receipts.push(receipt);
    }
    assert_eq!(receipts.len(),chosen.as_ref().map_or(available.len(),BTreeSet::len));
    let receipt=json!({"schema":"qr-aer255-accounts-output-v1","status":"formed_and_ledger_audited",
        "spec_sha256":wire::sha256(&spec_raw),"accounts":receipts,"wall_seconds":started.elapsed().as_secs_f64(),
        "limitations":["candidate accounts only", "no other roles or formation receipts", "not signed"]});
    save(&output.join("receipt.json"),wire::canonical(&receipt).unwrap().as_bytes());
}
