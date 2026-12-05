#[path = "../src/trend_signal_rolling.rs"] mod trend_signal_rolling;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/stock_cash_account.rs"] mod stock_cash_account;
#[path = "../src/dividend_core_signal.rs"] mod dividend_core_signal;

use serde_json::{json,Value};
use sha2::{Digest,Sha256};

fn compare(actual: &Value, expected: &Value, path: &str, differences: &mut Vec<String>) {
    match (actual,expected) {
        (Value::Object(a),Value::Object(b)) => {
            if a.keys().collect::<Vec<_>>()!=b.keys().collect::<Vec<_>>() { differences.push(format!("{path}: keys"));return; }
            for (key,value) in a { compare(value,&b[key],&format!("{path}.{key}"),differences); }
        }
        (Value::Array(a),Value::Array(b)) => {
            if a.len()!=b.len() { differences.push(format!("{path}: length {} != {}",a.len(),b.len()));return; }
            for (i,(x,y)) in a.iter().zip(b).enumerate() { compare(x,y,&format!("{path}[{i}]"),differences); }
        }
        (Value::Number(a),Value::Number(b)) => {
            if a.as_f64().unwrap().to_bits()!=b.as_f64().unwrap().to_bits() {
                differences.push(format!("{path}: {:016x} != {:016x}",a.as_f64().unwrap().to_bits(),b.as_f64().unwrap().to_bits()));
            }
        }
        _ if actual!=expected => differences.push(format!("{path}: {actual} != {expected}")),
        _ => (),
    }
}

#[test]
fn unsupported_conversion_is_rejected() {
    assert!(dividend_core_signal::form(&json!({"sessions":["2020-01-01"],"conversions":[{}]})).is_err());
}

#[test]
#[ignore = "requires the frozen DCS market history and Python signal reference"]
fn real_history_matches_frozen_python_signal() {
    let raw=std::fs::read(std::env::var("QR_DCS_HISTORY").unwrap()).unwrap();
    let expected_raw=std::fs::read(std::env::var("QR_DCS_SIGNAL_REFERENCE").unwrap()).unwrap();
    let expected:Value=serde_json::from_slice(&expected_raw).unwrap();
    assert_eq!(hex::encode(Sha256::digest(&raw)),expected["history_sha256"]);
    let history:Value=serde_json::from_slice(&raw).unwrap();
    let actual=serde_json::to_value(dividend_core_signal::form(&history).unwrap()).unwrap();
    let mut differences=Vec::new();
    compare(&actual,&expected["rows"],"rows",&mut differences);
    if !differences.is_empty() { eprintln!("first differences: {:?}",&differences[..differences.len().min(12)]); }
    assert!(differences.is_empty(),"{} signal value differences",differences.len());
}
