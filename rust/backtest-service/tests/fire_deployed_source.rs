//! Original I9A3 source comparison. This test creates no funded account.
#[path = "../src/dividend_definition.rs"]
mod dividend_definition;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/stock_cash_account.rs"]
mod stock_cash_account;
#[path = "../src/stock_cash_market.rs"]
mod stock_cash_market;
#[path = "../src/trend_signal_rolling.rs"]
mod trend_signal_rolling;

use chrono::NaiveDate;
use serde_json::Value;
use sha2::{Digest, Sha256};
use std::{fs, path::PathBuf};

fn digest(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

fn checked(reference: &Value) -> Vec<u8> {
    let bytes = fs::read(reference["path"].as_str().unwrap()).unwrap();
    assert_eq!(reference["sha256"], digest(&bytes));
    assert_eq!(reference["bytes"], bytes.len());
    bytes
}

#[test]
#[ignore = "requires the frozen eight-table I9A3 historical source"]
fn forms_the_original_daily_i9a3_stream() {
    let spec = fs::read(std::env::var_os("QR_FIRE_DEPLOYED_SPEC").unwrap()).unwrap();
    assert_eq!(
        digest(&spec),
        std::env::var("QR_FIRE_DEPLOYED_SPEC_SHA").unwrap()
    );
    let spec: Value = serde_json::from_slice(&spec).unwrap();
    let end = NaiveDate::parse_from_str(spec["end"].as_str().unwrap(), "%Y-%m-%d").unwrap();
    let results =
        stock_cash_market::form_deployed_fire(&checked(&spec["origin"]), end, |reference| {
            Ok(checked(reference))
        })
        .unwrap();
    let output = PathBuf::from(std::env::var_os("QR_FIRE_DEPLOYED_OUTPUT").unwrap());
    fs::write(output, serde_json::to_vec_pretty(&results).unwrap()).unwrap();
    let expected: Value = serde_json::from_slice(&checked(&spec["expected"])).unwrap();
    let actual = serde_json::to_value(&results).unwrap();
    for (left, right) in [
        ("targets", "targets"),
        ("receipts", "receipts"),
        ("monthly", "monthly"),
    ] {
        let actual = actual[left].as_array().unwrap();
        let expected = expected[right].as_array().unwrap();
        assert_eq!(actual.len(), expected.len(), "{left}");
        let mut max_difference = 0.0_f64;
        for (i, (a, b)) in actual.iter().zip(expected).enumerate() {
            let mut a = a.as_object().unwrap().clone();
            let mut b = b.as_object().unwrap().clone();
            for field in ["target_weight", "target_gross", "margin_pressure"] {
                let (Some(a), Some(b)) = (a.remove(field), b.remove(field)) else {
                    continue;
                };
                let (a, b) = (a.as_f64().unwrap(), b.as_f64().unwrap());
                let difference = (a - b).abs();
                max_difference = max_difference.max(difference);
                if left == "monthly" {
                    assert!(difference <= 3e-10, "{left} row {i} {field}: {a} != {b}");
                } else {
                    assert_eq!(
                        a.to_bits(),
                        b.to_bits(),
                        "{left} row {i} {field}: {a} != {b}"
                    );
                }
            }
            assert_eq!(a, b, "{left} row {i}");
        }
        println!(
            "{left}: {} compared rows, max numeric difference {max_difference:.3e}",
            actual.len()
        );
    }
}

#[test]
#[ignore = "requires the independently frozen C207 Original Python source-only streams"]
fn forms_the_original_two_session_c207_stream() {
    let raw = fs::read(std::env::var_os("QR_FIRE_C207_SPEC").unwrap()).unwrap();
    assert_eq!(
        digest(&raw),
        std::env::var("QR_FIRE_C207_SPEC_SHA").unwrap()
    );
    let spec: Value = serde_json::from_slice(&raw).unwrap();
    let base = stock_cash_market::form_deployed_fire(
        &checked(&spec["base"]),
        NaiveDate::parse_from_str(spec["end"].as_str().unwrap(), "%Y-%m-%d").unwrap(),
        |reference| Ok(checked(reference)),
    )
    .unwrap();
    let actual = stock_cash_market::form_fire_inverse_risk(
        &base,
        &checked(&spec["market_manifest"]),
        &checked(&spec["market"]),
        &checked(&spec["quotes"]),
        spec["source_identity"].as_str().unwrap(),
        spec["start"].as_str().unwrap(),
        spec["end"].as_str().unwrap(),
        2,
    )
    .unwrap();
    let actual = serde_json::to_value(actual).unwrap();
    fs::write(
        std::env::var_os("QR_FIRE_C207_OUTPUT").unwrap(),
        serde_json::to_vec(&actual).unwrap(),
    )
    .unwrap();
    let expected: Value = serde_json::from_slice(&checked(&spec["expected"])).unwrap();
    for role in ["candidate", "control", "reverse"] {
        for (kind, numeric) in [
            ("targets", &["target_weight", "feature"][..]),
            ("receipts", &["formation_gross"][..]),
        ] {
            let observed = actual[kind][role].as_array().unwrap();
            let reference = expected[kind][role].as_array().unwrap();
            assert_eq!(observed.len(), reference.len(), "{role}/{kind}");
            let mut max_difference = 0.0_f64;
            let mut bit_differences = 0;
            for (index, (left, right)) in observed.iter().zip(reference).enumerate() {
                let mut left = left.as_object().unwrap().clone();
                let mut right = right.as_object().unwrap().clone();
                for field in numeric {
                    let a = left.remove(*field).unwrap().as_f64().unwrap();
                    let b = right.remove(*field).unwrap().as_f64().unwrap();
                    let difference = (a - b).abs();
                    max_difference = max_difference.max(difference);
                    bit_differences += usize::from(a.to_bits() != b.to_bits());
                    assert_eq!(
                        a.to_bits(),
                        b.to_bits(),
                        "{role}/{kind} row {index} {field}: {a} != {b}"
                    );
                }
                assert_eq!(left, right, "{role}/{kind} row {index}");
            }
            println!("{role}/{kind}: {} rows, {bit_differences} numeric fields with different bits, max {max_difference:.6e}", observed.len());
        }
    }
}
