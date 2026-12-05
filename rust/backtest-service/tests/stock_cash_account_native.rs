#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/stock_cash_account.rs"]
mod stock_cash_account;

use serde_json::Value;
use stock_cash_account::{replay, Input};

#[test]
fn legacy_lot_contract_fails_closed() {
    let units = serde_json::from_str::<stock_cash_account::ExecutionUnits>(r#""round_lot_100""#);
    assert!(units.is_err());
}

fn exact(left: &Value, right: &Value, path: &str) {
    match (left, right) {
        (Value::Array(left), Value::Array(right)) => {
            assert_eq!(left.len(), right.len(), "{path}");
            for (row, (left, right)) in left.iter().zip(right).enumerate() {
                exact(left, right, &format!("{path}[{row}]"));
            }
        }
        (Value::Object(left), Value::Object(right)) => {
            assert_eq!(
                left.keys().collect::<Vec<_>>(),
                right.keys().collect::<Vec<_>>(),
                "{path}"
            );
            for (key, left) in left {
                exact(left, &right[key], &format!("{path}.{key}"));
            }
        }
        (Value::Number(left), Value::Number(right)) if left.is_f64() || right.is_f64() => {
            let (l, r) = (left.as_f64().unwrap(), right.as_f64().unwrap());
            assert_eq!(l.to_bits(), r.to_bits(), "{path}, actual {l} expected {r}");
        }
        _ => assert_eq!(left, right, "{path}"),
    }
}

#[test]
#[ignore = "requires the pre-frozen Python input and output evidence directory"]
fn matches_frozen_python_stock_cash_ledgers() {
    let root = std::path::PathBuf::from(std::env::var_os("STOCK_CASH_EVIDENCE").unwrap());
    let read = |file| -> Vec<Value> {
        serde_json::from_slice(&std::fs::read(root.join(file)).unwrap()).unwrap()
    };
    for (cases, expected) in [
        ("frozen-input.json", "python-output.json"),
        ("frozen-exchange-input.json", "python-exchange-output.json"),
        (
            "frozen-tax-aware-input.json",
            "python-tax-aware-output.json",
        ),
        ("frozen-reverse-input.json", "python-reverse-output.json"),
    ] {
        let (cases, expected) = (read(cases), read(expected));
        assert_eq!(cases.len(), expected.len());
        for (case, expected) in cases.into_iter().zip(expected) {
            let name = case["policy"].as_str().unwrap().to_owned();
            let input: Input = serde_json::from_value(case).unwrap();
            let actual = serde_json::to_value(replay(&input).unwrap()).unwrap();
            exact(&actual, &expected, &name);
        }
    }
}
