//! Reserved engineering AER matrix: 11 new books and one verified reuse.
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
#[path = "../src/aer_ledger_audit.rs"] mod aer_ledger_audit;
#[path = "../src/parquet_output.rs"] mod parquet_output;
#[path = "../src/stock_cash_account.rs"] mod stock_cash_account;
#[path = "../src/stock_cash_tables.rs"] mod stock_cash_tables;
#[path = "../src/etf_account_tables.rs"] mod etf_account_tables;

use chrono::{DateTime,Utc};
use serde_json::{json,Map,Value};
use std::{collections::{BTreeMap,BTreeSet},fs::{self,OpenOptions},io::Write,path::{Path,PathBuf},time::Instant};

fn write(path: &Path, data: &[u8]) -> Value {
    let mut file=OpenOptions::new().write(true).create_new(true).open(path).unwrap();
    file.write_all(data).unwrap();
    json!({"sha256":wire::sha256(data),"bytes":data.len()})
}

fn pinned(reference: &Value, engineering: &Path) -> Vec<u8> {
    let path = fs::canonicalize(Path::new(reference["path"].as_str().unwrap())).unwrap();
    assert!(path.starts_with(engineering),"reuse source outside engineering root");
    let data=fs::read(path).unwrap();
    assert_eq!(wire::sha256(&data),reference["sha256"].as_str().unwrap());
    assert_eq!(data.len() as u64,reference["bytes"].as_u64().unwrap());
    data
}

#[test]
#[ignore = "runs 11 funded engineering accounts; Root reservation required"]
fn run_aer232_account_matrix() {
    let engineering=fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")).unwrap();
    let output=fs::canonicalize(PathBuf::from(std::env::var("QR_AER_MATRIX_OUTPUT").unwrap())).unwrap();
    assert!(output.starts_with(&engineering) && fs::read_dir(&output).unwrap().count()==0);
    let spec_raw=fs::read(std::env::var("QR_AER_MATRIX_SPEC").unwrap()).unwrap();
    assert_eq!(wire::sha256(&spec_raw),std::env::var("QR_AER_MATRIX_SPEC_SHA").unwrap());
    let spec=wire::parse(&spec_raw).unwrap();
    assert_eq!(spec["schema"],"qr-aer232-matrix-freeze-v1");
    let plan_raw=fs::read(spec["plan"]["path"].as_str().unwrap()).unwrap();
    assert_eq!(wire::sha256(&plan_raw),spec["plan"]["sha256"].as_str().unwrap());
    let plan=wire::parse(&plan_raw).unwrap();
    assert_eq!(wire::hash(&plan).unwrap(),"f585d0f05e025ecef1a8ec712cf693fddf96a788bd2ff9603d90ce09bc4baa3e");
    let accounts=spec["accounts"].as_array().unwrap();
    let expected=["candidate","deployed","fixed_dividend","matched"].iter().flat_map(|r|
        ["normal","cost","delay"].iter().map(move |s|((*r).to_owned(),(*s).to_owned()))).collect::<BTreeSet<_>>();
    let mut seen=BTreeSet::new();
    let mut ids=BTreeSet::new();
    for account in accounts {
        let role=account["role"].as_str().unwrap(); let scenario=account["scenario"].as_str().unwrap();
        let id=account["computation_id"].as_str().unwrap();
        assert!(wire::digest(id) && seen.insert((role.to_owned(),scenario.to_owned())) && ids.insert(id));
    }
    assert_eq!(seen,expected);
    let blas=aer_blas::AerBlas::load(Path::new(&std::env::var("QR_AER_BLAS_LIBRARY").unwrap())).unwrap();
    let started=Instant::now();
    let (formation,contract)=aer_formation::from_plan(&plan,&blas).unwrap();
    let candidate=accounts.iter().find(|a|a["role"]=="candidate" && a["scenario"]=="normal").unwrap();
    let market=aer_market::account_input(&plan,&contract,&formation,"candidate","normal",candidate["computation_id"].as_str().unwrap()).unwrap();
    let prepared_seconds=started.elapsed().as_secs_f64();
    let mut formation_tables=BTreeMap::new();
    for role in ["candidate","deployed","fixed_dividend","matched"] {
        let mut rows=Vec::new();
        for (day,values) in formation.dates().iter().zip(&formation.roles[role]) {
            let date=DateTime::<Utc>::from_timestamp(day / 1_000_000_000,0).unwrap().date_naive().format("%Y-%m-%d").to_string();
            let mut row=Map::new();row.insert("formation_date".to_owned(),json!(date));
            for (code,value) in formation.codes().iter().zip(values) { row.insert(code.clone(),json!(value)); }
            rows.push(Value::Object(row));
        }
        let target=etf_account_tables::encode_frozen_targets(formation.codes(),&rows).unwrap();
        let receipt=match role {
            "deployed" => aer_formation::pinned(&contract["roles"]["deployed"]["receipt_ref"]).unwrap(),
            "fixed_dividend" => etf_account_tables::encode_aer232_fixed_receipt(&formation.receipts[role]).unwrap(),
            _ => etf_account_tables::encode_aer232_formation(&formation.receipts[role]).unwrap(),
        };
        formation_tables.insert(role,(target,receipt));
    }
    let prior_receipt_raw=pinned(&spec["prior"]["table_receipt"],&engineering);
    let prior_receipt=wire::parse(&prior_receipt_raw).unwrap();
    let mut output_accounts=Vec::new();
    for (index,account) in accounts.iter().enumerate() {
        let role=account["role"].as_str().unwrap(); let scenario=account["scenario"].as_str().unwrap();
        let id=account["computation_id"].as_str().unwrap();
        let input=aer_market::account_from_market(&market,&formation,role,scenario,id).unwrap();
        let dir=output.join(format!("account-{index:02}"));fs::create_dir(&dir).unwrap();
        let reused=role=="candidate" && scenario=="normal";
        let book=if reused { pinned(&spec["prior"]["book"],&engineering) }
                 else { wire::canonical(&aer_market::replay(&input).unwrap()).unwrap().into_bytes() };
        let book_ref=write(&dir.join("book.json"),&book);
        let mut tables=Map::new();
        if reused {
            for name in ["daily_equity","order_ledger","holding_ledger","corporate_action_ledger","dividend_entitlements"] {
                let reference=&spec["prior"]["tables"][name];
                assert_eq!(reference["sha256"],prior_receipt["tables"][name]["sha256"]);
                assert_eq!(reference["bytes"],prior_receipt["tables"][name]["bytes"]);
                let data=pinned(reference,&engineering);
                tables.insert(name.to_owned(),write(&dir.join(format!("{name}.parquet")),&data));
            }
        } else {
            let value=wire::parse(&book).unwrap();
            for (name,data) in etf_account_tables::encode_book_rows(&value).unwrap() {
                tables.insert(name.to_owned(),write(&dir.join(format!("{name}.parquet")),&data));
            }
        }
        let (target,receipt)=&formation_tables[role];
        tables.insert("frozen_targets".to_owned(),write(&dir.join("frozen_targets.parquet"),target));
        tables.insert("formation_receipt".to_owned(),write(&dir.join("formation_receipt.parquet"),receipt));
        let audit=aer_ledger_audit::audit(&input,&dir,&Value::Object(tables.clone())).unwrap();
        output_accounts.push(json!({"index":index,"role":role,"scenario":scenario,"computation_id":id,
            "reused_verified_book":reused,"book":book_ref,"tables":tables,"ledger_audit":audit}));
    }
    let receipt=json!({"schema":"qr-aer232-matrix-output-v1","status":"formed_and_ledger_audited",
        "plan_sha256":wire::hash(&plan).unwrap(),"spec_sha256":wire::sha256(&spec_raw),
        "prepared_seconds":prepared_seconds,"total_seconds":started.elapsed().as_secs_f64(),
        "shared_market_reads":1,"new_accounts":11,"reused_verified_accounts":1,"accounts":output_accounts,
        "limitations":["no independent signal reimplementation","no capacity or stress evaluation","not signed"]});
    write(&output.join("receipt.json"),wire::canonical(&receipt).unwrap().as_bytes());
}
