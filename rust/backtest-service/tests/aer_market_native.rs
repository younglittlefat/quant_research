//! Compare only authenticated market inputs; this test does not replay an account.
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

use sha2::{Digest, Sha256};
use std::{fs, path::Path};

fn option(hasher: &mut Sha256, value: Option<f64>) {
    match value {
        Some(value) if value.is_finite() => { hasher.update([1]); hasher.update(value.to_bits().to_le_bytes()); }
        _ => hasher.update([0]),
    }
}

#[test]
#[ignore = "requires the pinned AER plan, source snapshot, and old adapter projection"]
fn frozen_market_matches_original_adapter() {
    let plan = wire::parse(&fs::read(std::env::var("QR_AER_FORMATION_PLAN_STYLE").unwrap()).unwrap()).unwrap();
    let expected_raw = fs::read(std::env::var("QR_AER_MARKET_PROJECTION").unwrap()).unwrap();
    assert_eq!(wire::sha256(&expected_raw), "b67d0a253d7c4cd51f8a102b6079a8e3e5929dbf32edf1347ad773e27b638cad");
    let expected = wire::parse(&expected_raw).unwrap();
    assert_eq!(wire::hash(&plan).unwrap(), expected["plan_sha256"]);
    let blas = aer_blas::AerBlas::load(Path::new(&std::env::var("QR_AER_BLAS_LIBRARY").unwrap())).unwrap();
    let (formed, contract) = aer_formation::from_plan(&plan,&blas).unwrap();
    let input = aer_market::account_input(&plan,&contract,&formed,"candidate","normal",&"a".repeat(64)).unwrap();
    assert_eq!(serde_json::to_value(&input.sessions).unwrap(), expected["dates"]);
    assert_eq!(serde_json::to_value(&input.codes).unwrap(), expected["codes"]);
    assert_eq!(serde_json::to_value(&input.target_event_dates).unwrap(), expected["target_event_dates"]);
    assert_eq!(serde_json::to_value(&input.dividends).unwrap(), expected["dividends"]);
    assert_eq!(serde_json::to_value(&input.split_events).unwrap(), expected["split_events"]);
    assert_eq!(serde_json::to_value(&input.dividend_share_actions).unwrap(), expected["dividend_basis"]);
    let session = input.session.unwrap();
    assert!(matches!(session.clock, etf_account::Clock::FirstTradablePrint));
    let mut quotes = Sha256::new();
    let mut marks = Sha256::new();
    for i in 0..input.sessions.len() {
        for j in 0..input.codes.len() {
            let quote = input.quotes[i][j];
            for value in [quote.open,quote.close,quote.pre_close,quote.volume] { option(&mut quotes,value); }
            let mark = session.marks[i][j];
            marks.update([u8::from(mark.eligible)]);
            option(&mut marks,mark.valuation_open);
            option(&mut marks,mark.valuation_close);
        }
    }
    assert_eq!(hex::encode(quotes.finalize()), expected["quotes_sha256"]);
    assert_eq!(hex::encode(marks.finalize()), expected["marks_sha256"]);
}
