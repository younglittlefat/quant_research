//! Five isolated accounts using authenticated historical formation witnesses.
#![cfg(windows)]
#[path = "../src/dividend_definition.rs"] mod dividend_definition;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/stock_cash_account.rs"] mod stock_cash_account;
#[path = "../src/stock_cash_market.rs"] mod stock_cash_market;
#[path = "../src/trend_signal_rolling.rs"] mod trend_signal_rolling;
#[path = "../src/parquet_output.rs"] mod parquet_output;
#[path = "../src/stock_cash_tables.rs"] mod stock_cash_tables;

use serde_json::{json,Map,Value};
use sha2::{Digest,Sha256};
use std::{collections::{BTreeMap,BTreeSet},fs::{self,OpenOptions},io::Write,path::{Path,PathBuf},time::Instant};
use stock_cash_market::SourceRef;
fn sha(raw:&[u8])->String {hex::encode(Sha256::digest(raw))}
fn pinned(reference:&Value)->Vec<u8> {
    let raw=fs::read(reference["path"].as_str().unwrap()).unwrap();
    assert_eq!(raw.len() as u64,reference["bytes"].as_u64().unwrap());assert_eq!(sha(&raw),reference["sha256"]);raw
}
fn save(path:&Path,raw:&[u8])->Value {
    let mut f=OpenOptions::new().write(true).create_new(true).open(path).unwrap();f.write_all(raw).unwrap();
    json!({"sha256":sha(raw),"bytes":raw.len()})
}

#[test]
#[ignore = "runs five funded accounts from authenticated historical targets; Root reservation required"]
fn run_five_dividend_search_accounts() {
    let start=Instant::now();
    let root=fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")).unwrap();
    let out=fs::canonicalize(std::env::var("QR_SEARCH_ACCOUNT_OUTPUT").unwrap()).unwrap();
    assert!(out.starts_with(&root) && fs::read_dir(&out).unwrap().count()==0);
    let spec_raw=fs::read(std::env::var("QR_SEARCH_ACCOUNT_SPEC").unwrap()).unwrap();
    assert_eq!(sha(&spec_raw),std::env::var("QR_SEARCH_ACCOUNT_SPEC_SHA").unwrap());
    let spec:Value=serde_json::from_slice(&spec_raw).unwrap();assert_eq!(spec["schema"],"qr-dividend-search-account-freeze-v1");
    let index:Value=serde_json::from_slice(&pinned(&spec["index"])).unwrap();
    let projection:Value=serde_json::from_slice(&pinned(&spec["market_projection"])).unwrap();
    let contracts:Value=serde_json::from_slice(&pinned(&spec["contracts"])).unwrap();
    let zip=pinned(&projection["input_zip"]);let mut wanted=BTreeSet::new();let mut samples=BTreeMap::new();
    for role in ["DSS01","DSS04","DSB03","DSC05","DSD01"] {
        let sample:Value=serde_json::from_slice(&pinned(&index["candidates"][role])).unwrap();
        let formation=pinned(&sample["formation"]);
        let reference=SourceRef {sha256:sample["formation"]["sha256"].as_str().unwrap().to_owned(),
            bytes:sample["formation"]["bytes"].as_u64().unwrap() as usize};
        let targets=stock_cash_market::dividend_search_targets(&formation,&reference,role).unwrap();
        wanted.extend(targets.iter().map(|target|target.ts_code.clone()));
        samples.insert(role,(sample,formation,reference));
    }
    let market=stock_cash_market::load_dividend_search_market(&zip,&wanted).unwrap();
    let prepared=start.elapsed().as_secs_f64();let mut result=Map::new();let mut failed=0;
    for (role,(sample,formation,reference)) in samples {
        let begin=Instant::now();let dir=out.join(role);fs::create_dir(&dir).unwrap();
        let definition=pinned(&contracts["samples"][role]["definition_ref"]);
        let freeze=pinned(&contracts["samples"][role]["freeze_ref"]);
        let input=market.account(&sample["plan"],&definition,&freeze,&formation,&reference,role,"continuous","normal").unwrap();
        let row=match stock_cash_account::replay(&input) {
            Ok(book) => match stock_cash_tables::encode_book(&book,input.slippage_bps.is_some()) {
                Ok(members) => {
                    let mut tables=Map::new();
                    for (name,data) in members {tables.insert(name.into(),save(&dir.join(format!("{name}.parquet")),&data));}
                    json!({"status":"compared_pending","role":role,"cohort":"continuous","scenario":"normal",
                        "original_run_id":sample["run_id"],"original_artifact":sample["artifact"],"tables":tables,
                        "account_seconds":begin.elapsed().as_secs_f64()})
                }
                Err(error) => {failed+=1;json!({"status":"failed","stage":"encoding","reason":error.to_string()})}
            },
            Err(error) => {failed+=1;json!({"status":"failed","stage":"account","reason":error.to_string()})}
        };
        save(&dir.join("receipt.json"),&serde_json::to_vec(&row).unwrap());result.insert(role.into(),row);
    }
    let receipt=json!({"schema":"qr-dividend-search-accounts-output-v1","spec_sha256":sha(&spec_raw),
        "prepared_seconds":prepared,"wall_seconds":start.elapsed().as_secs_f64(),"accounts":result,"failed":failed,
        "limitations":["original signed formations used as input; signals not regenerated","no independent audit, evaluation or service signature"]});
    save(&out.join("receipt.json"),&serde_json::to_vec(&receipt).unwrap());
    assert_eq!(failed,0,"inspect receipt.json for preserved account errors");
}
