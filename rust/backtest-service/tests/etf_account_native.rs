#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/etf_account.rs"]
mod etf_account;

use etf_account::{replay, Input};
use serde_json::{json, Value};

fn input() -> Value {
    let quote = json!({"open": 10.0, "close": 10.0, "pre_close": 10.0, "volume": 10000.0});
    json!({
        "sessions": ["2024-01-04", "2024-01-05", "2024-01-08", "2024-01-09"],
        "codes": ["A"],
        "targets": [[1.0], [1.0], [0.0], [0.0]],
        "quotes": [[quote.clone()], [quote.clone()], [quote.clone()], [quote]],
        "target_event_dates": ["2024-01-04", "2024-01-08"],
        "dividends": [{
            "event_id": "cash-a", "ts_code": "A", "record_date": "2024-01-05",
            "ex_date": "2024-01-08", "pay_date": "2024-01-09", "cash_per_share": 0.1,
            "status": "confirmed", "action_type": "cash_dividend"
        }],
        "cost_bps": 5, "item_id": "test", "initial_cash": 10000.0, "execution_lag": 1
    })
}

fn run(raw: Value) -> Value {
    let input: Input = serde_json::from_value(raw).unwrap();
    serde_json::to_value(replay(&input).unwrap()).unwrap()
}

#[test]
fn entitlement_survives_sale_and_close_cash_is_unavailable_at_open() {
    let result = run(input());
    let equity = result["daily_equity"].as_array().unwrap();
    let orders = result["order_ledger"].as_array().unwrap();
    let actions = result["corporate_action_ledger"].as_array().unwrap();
    assert_eq!(orders[0]["requested_shares"], 1000);
    assert_eq!(orders[0]["filled_shares"], 900);
    assert_eq!(orders[0]["commission_cny"], 6.8);
    assert_eq!(orders[1]["filled_shares"], -900);
    assert_eq!(equity[2]["receivable_cny"], 90.0);
    assert_eq!(
        equity[3]["cash_available_at_open_cny"],
        equity[2]["cash_cny"]
    );
    assert_eq!(equity[3]["receivable_cny"], 0.0);
    assert_eq!(equity[3]["cash_cny"], equity[3]["nav_cny"]);
    assert_eq!(
        actions
            .iter()
            .map(|row| row["phase"].as_str().unwrap())
            .collect::<Vec<_>>(),
        ["record_close", "ex_receivable", "pay_close"]
    );
    assert_eq!(result["dividend_entitlements"][0]["entitled_shares"], 900);
    assert_eq!(result["dividend_entitlements"][0]["paid"], true);
    assert_eq!(run(input()), result);
}

#[test]
fn rejects_changed_targets_outside_event_dates() {
    let mut raw = input();
    raw["target_event_dates"] = json!(["2024-01-04"]);
    let input: Input = serde_json::from_value(raw).unwrap();
    assert_eq!(
        replay(&input).err().unwrap().to_string(),
        "ETF target changed outside a declared event: 2024-01-08"
    );
}

#[test]
fn rejects_session_valuation_that_changes_an_executable_price() {
    let mut raw = input();
    raw["session"] = json!({
        "clock": "scheduled_0930",
        "marks": [
            [{"eligible": true, "valuation_open": 10.0, "valuation_close": 10.0}],
            [{"eligible": true, "valuation_open": 20.0, "valuation_close": 10.0}],
            [{"eligible": true, "valuation_open": 10.0, "valuation_close": 10.0}],
            [{"eligible": true, "valuation_open": 10.0, "valuation_close": 10.0}]
        ]
    });
    let input: Input = serde_json::from_value(raw).unwrap();
    assert_eq!(
        replay(&input).err().unwrap().to_string(),
        "ETF scheduled_0930 session changes an observed price: 2024-01-05/A"
    );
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
            assert_eq!(
                left.as_f64().unwrap().to_bits(),
                right.as_f64().unwrap().to_bits(),
                "{path}"
            );
        }
        _ => assert_eq!(left, right, "{path}"),
    }
}

#[test]
#[ignore = "requires the pre-frozen Python input and output evidence directory"]
fn matches_frozen_python_ledgers() {
    let directory = std::path::PathBuf::from(std::env::var_os("ETF_ACCOUNT_EVIDENCE").unwrap());
    let read = |file| -> Vec<Value> {
        serde_json::from_slice(&std::fs::read(directory.join(file)).unwrap()).unwrap()
    };
    let cases = read("frozen-input.json");
    let expected = read("python-output.json");
    assert_eq!(cases.len(), expected.len());
    for (case, expected) in cases.into_iter().zip(expected) {
        let name = case["item_id"].as_str().unwrap().to_owned();
        exact(&run(case), &expected, &name);
    }
}

#[test]
fn u5_pre_open_etf_quantities_and_fills_ignore_session_outcomes() {
    let mut raw = input();
    let original = run(raw.clone());
    raw["opening_clock"] = json!("legacy_v1");
    assert_eq!(serde_json::to_vec(&original).unwrap(), serde_json::to_vec(&run(raw.clone())).unwrap());
    raw["opening_clock"] = json!("pre_open_v2");
    raw["quotes"][1][0]["open"] = json!(10.5);
    let orders = run(raw.clone())["order_ledger"].clone();
    assert_eq!(orders[0]["requested_shares"], 1000);
    assert_eq!(orders[0]["filled_shares"], 900);
    for volume in [0.0, 1e9] {
        raw["quotes"][1][0] = json!({"open":10.5,"pre_close":10.0,"volume":volume,"close":13.0,"high":25.0,"low":0.01});
        assert_eq!(run(raw.clone())["order_ledger"], orders);
    }
    for absent in [Value::Null, json!(0.0), json!(-1.0)] {
        let mut no_basis = raw.clone();
        no_basis["quotes"][1][0]["pre_close"] = absent.clone();
        assert!(run(no_basis)["order_ledger"].as_array().unwrap().is_empty());
        let mut no_fill = raw.clone();
        no_fill["quotes"][1][0]["open"] = absent;
        assert_eq!(run(no_fill)["order_ledger"][0]["reason"], "missing_open");
    }
    raw["cost_bps"] = json!(10);
    raw["execution_policy"] = json!({"commission_rate":0.0006,"min_fee":5.0});
    let stressed = run(raw.clone());
    assert!((stressed["order_ledger"][0]["commission_cny"].as_f64().unwrap() - 9.45).abs() < 1e-10);
    raw["execution_policy"]["commission_rate"] = json!(0.0003);
    assert!(replay(&serde_json::from_value(raw.clone()).unwrap()).is_err());
    raw["opening_clock"] = json!("unknown");
    assert!(serde_json::from_value::<Input>(raw).is_err());
}
