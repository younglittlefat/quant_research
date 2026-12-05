//! Source-only validation against five authenticated dividend-search accounts.
#[path = "../src/dividend_definition.rs"] mod dividend_definition;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/stock_cash_account.rs"] mod stock_cash_account;
#[path = "../src/stock_cash_market.rs"] mod stock_cash_market;
#[path = "../src/trend_signal_rolling.rs"] mod trend_signal_rolling;

use serde_json::{json,Value};
use sha2::{Digest,Sha256};
use std::{collections::{BTreeMap,BTreeSet},fs,path::{Path,PathBuf},time::Instant};
use stock_cash_market::SourceRef;

fn pinned(reference: &Value) -> Vec<u8> {
    let raw=fs::read(reference["path"].as_str().unwrap()).unwrap();
    assert_eq!(raw.len() as u64,reference["bytes"].as_u64().unwrap());
    assert_eq!(hex::encode(Sha256::digest(&raw)),reference["sha256"]);
    raw
}
fn frozen(path:&Path, environment:&str) -> Value {
    let raw=fs::read(path).unwrap();assert_eq!(hex::encode(Sha256::digest(&raw)),std::env::var(environment).unwrap());
    serde_json::from_slice(&raw).unwrap()
}
fn option_string(value:&Option<String>) -> Value {json!(value)}
fn exact(actual: &stock_cash_account::Input, expected: &Value) {
    assert_eq!(json!(actual.sessions),expected["sessions"]);
    assert_eq!(json!(actual.codes),expected["codes"]);
    assert_eq!(json!(actual.stocks),expected["stocks"]);
    let expected_suspensions=expected["suspensions"].as_array().unwrap().iter().map(|row|
        (row[0].as_str().unwrap().to_owned(),row[1].as_str().unwrap().to_owned())).collect::<BTreeSet<_>>();
    let actual_suspensions=actual.suspensions.iter().cloned().collect::<BTreeSet<_>>();
    assert_eq!(actual.suspensions.len(),actual_suspensions.len());
    assert!(actual_suspensions==expected_suspensions,"suspension mismatch; native-only {:?}, original-only {:?}",
        actual_suspensions.difference(&expected_suspensions).take(5).collect::<Vec<_>>(),
        expected_suspensions.difference(&actual_suspensions).take(5).collect::<Vec<_>>());
    assert_eq!(json!(actual.delisted),expected["delisted"]);
    assert_eq!(json!(actual.pauses),expected["pauses"]);
    let fields=["open","close","pre_close","volume","adv20","up_limit","down_limit"];
    let mut hashers:Vec<_>=fields.iter().map(|_|Sha256::new()).collect();
    for row in &actual.quotes {
        for quote in row {
            for (hasher,value) in hashers.iter_mut().zip([quote.open,quote.close,quote.pre_close,quote.volume,
                                                           quote.adv20,quote.up_limit,quote.down_limit]) {
                hasher.update(value.unwrap_or(f64::NAN).to_le_bytes());
            }
        }
    }
    let hashes:BTreeMap<_,_>=fields.into_iter().zip(hashers.into_iter().map(|h|hex::encode(h.finalize()))).collect();
    assert_eq!(json!(hashes),expected["quotes"]);
    let source=expected["actions"].as_array().unwrap();assert_eq!(actual.actions.len(),source.len());
    for (a,b) in actual.actions.iter().zip(source) {
        assert_eq!(a.event_id,b["event_id"]);assert_eq!(a.ts_code,b["ts_code"]);
        assert_eq!(a.record_date,b["record_date"]);assert_eq!(a.ex_date,b["ex_date"]);
        assert_eq!(option_string(&a.pay_date),b["pay_date"]);assert_eq!(option_string(&a.pay_session),b["pay_session"]);
        assert_eq!(option_string(&a.share_available_date),b["share_available_date"]);
        assert_eq!(a.cash_per_share.as_f64().unwrap().to_bits(),b["cash_per_share"].as_f64().unwrap().to_bits());
        assert_eq!(a.share_ratio.to_bits(),b["share_ratio"].as_f64().unwrap().to_bits());
        assert_eq!(a.taxable_bonus_per_share.as_f64().unwrap().to_bits(),b["taxable_bonus_per_share"].as_f64().unwrap().to_bits());
        assert_eq!(option_string(&a.source_ref),b["source_ref"]);assert_eq!(option_string(&a.distribution_type),b["distribution_type"]);
        assert_eq!(option_string(&a.action_type),b["action_type"]);assert_eq!(option_string(&a.conversion_ratio),b["conversion_ratio"]);
        assert_eq!(option_string(&a.conversion_rounding),b["conversion_rounding"]);assert_eq!(option_string(&a.source_sha256),b["source_sha256"]);
        assert_eq!(option_string(&a.conversion_confirmation_sha256),b["conversion_confirmation_sha256"]);
    }
    let issues=expected["issues"].as_array().unwrap();assert_eq!(actual.action_issues.len(),issues.len());
    for (a,b) in actual.action_issues.iter().zip(issues) {
        assert_eq!(option_string(&a.event_id),b["event_id"]);assert_eq!(a.ts_code,b["ts_code"]);
        assert_eq!(option_string(&a.record_date),b["record_date"]);assert_eq!(option_string(&a.ex_date),b["ex_date"]);
        assert_eq!(option_string(&a.pay_date),b["pay_date"]);assert_eq!(a.error,b["error"]);
        assert_eq!(option_string(&a.source_ref),b["source_ref"]);assert_eq!(option_string(&a.exposure_basis),b["exposure_basis"]);
    }
    let targets=expected["targets"].as_array().unwrap();assert_eq!(actual.targets.len(),targets.len());
    for (a,b) in actual.targets.iter().zip(targets) {
        assert_eq!(a.formation_date,b["formation_date"]);assert_eq!(a.ts_code,b["ts_code"]);
        assert_eq!(a.target_weight.to_bits(),b["target_weight"].as_f64().unwrap().to_bits());
        assert_eq!(json!(a.priority),b["priority"]);
    }
    assert_eq!(actual.start,expected["terms"]["start"]);assert_eq!(actual.end,expected["terms"]["end"]);
    assert_eq!(actual.initial_cash,expected["terms"]["capital"].as_f64().unwrap());
    assert_eq!(actual.cost_multiple,expected["terms"]["cost"].as_f64().unwrap());
    assert_eq!(actual.delay,expected["terms"]["delay"].as_u64().unwrap() as usize);
    assert!(actual.dividend_income && !actual.withdrawal);
}

#[test]
#[ignore = "requires five authenticated signed formations and frozen dividend input ZIP; no account replay"]
fn matches_five_registered_search_market_projections() {
    let start=Instant::now();let root=PathBuf::from(std::env::var("QR_DIVIDEND_SEARCH_INPUTS").unwrap());
    let index=frozen(&root.join("index.json"),"QR_DIVIDEND_SEARCH_INDEX_SHA");
    let projection=frozen(&root.join("market-projection.json"),"QR_DIVIDEND_SEARCH_PROJECTION_SHA");
    let contracts=frozen(&root.join("contract-inputs.json"),"QR_DIVIDEND_SEARCH_CONTRACTS_SHA");
    let zip=pinned(&projection["input_zip"]);
    let mut wanted=BTreeSet::new();let mut input=BTreeMap::new();
    for role in ["DSS01","DSS04","DSB03","DSC05","DSD01"] {
        let sample:Value=serde_json::from_slice(&pinned(&index["candidates"][role])).unwrap();
        let formation=pinned(&sample["formation"]);
        let reference=SourceRef {sha256:sample["formation"]["sha256"].as_str().unwrap().to_owned(),
            bytes:sample["formation"]["bytes"].as_u64().unwrap() as usize};
        let targets=stock_cash_market::dividend_search_targets(&formation,&reference,role).unwrap();
        wanted.extend(targets.iter().map(|target|target.ts_code.clone()));
        input.insert(role,(sample,formation,reference));
    }
    let market=stock_cash_market::load_dividend_search_market(&zip,&wanted).unwrap();
    let prepared=start.elapsed().as_secs_f64();
    for (role,(sample,formation,reference)) in input {
        let definition=pinned(&contracts["samples"][role]["definition_ref"]);
        let freeze=pinned(&contracts["samples"][role]["freeze_ref"]);
        let account=market.account(&sample["plan"],&definition,&freeze,&formation,&reference,role,"continuous","normal").unwrap();
        let expected:Value=serde_json::from_slice(&pinned(&projection["samples"][role]["expected"])).unwrap();
        exact(&account,&expected);
        println!("{role}: {} instruments, {} actions, {} targets",account.codes.len(),account.actions.len(),account.targets.len());
    }
    println!("prepared_seconds={prepared:.3} total_seconds={:.3}",start.elapsed().as_secs_f64());
}
