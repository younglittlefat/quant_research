#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/trend_base.rs"] mod trend_base;
#[path = "../src/trend_signal.rs"] mod trend_signal;
#[path = "../src/trend_signal_cluster.rs"] mod trend_signal_cluster;
#[path = "../src/trend_signal_components.rs"] mod trend_signal_components;
#[path = "../src/trend_signal_csv.rs"] mod trend_signal_csv;
#[path = "../src/trend_signal_formation.rs"] mod trend_signal_formation;
#[path = "../src/trend_signal_momentum.rs"] mod trend_signal_momentum;
#[path = "../src/trend_signal_rolling.rs"] mod trend_signal_rolling;
#[path = "../src/trend_signal_source.rs"] mod trend_signal_source;
#[path = "../src/trend_signal_volatility.rs"] mod trend_signal_volatility;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/trend_replay.rs"] mod trend_replay;

use chrono::{Duration, NaiveDate};
use serde_json::{json, Value};

// All prices and accounts are artificial. Injection exists only in test builds;
// the actual engineering entry never accepts these synthetic observations.
fn fixture(delay: usize) -> (Value, Vec<trend_signal_formation::ObservedSeries>) {
    let as_of = NaiveDate::from_ymd_opt(2020, 1, 2).unwrap();
    let mut series = Vec::new();
    for (index, symbol) in trend_signal_formation::SYMBOLS.iter().enumerate() {
        let count = if index == 19 { 1460 } else { 1469 };
        let bars: Vec<_> = (0..count).map(|n| {
            let age = count - 1 - n;
            let close = 10.0 + 0.002 * age as f64
                + 0.0001 * index as f64 * ((age * 7) % 13) as f64
                + if age == 0 { 2.0 } else { 0.0 };
            trend_signal_formation::ObservedBar { day: as_of - Duration::days(age as i64),
                open:close, high:close+0.1, low:close-0.1, close,
                volume:if age == 0 {10000.0} else {1000.0}, adj_factor:1.0 }
        }).collect();
        series.push(trend_signal_formation::ObservedSeries {symbol:(*symbol).into(), bars});
    }
    let days: Vec<_> = (0..4).map(|n| (as_of + Duration::days(n)).to_string()).collect();
    let mut quotes = serde_json::Map::new();
    for day in &days {
        let mut rows = serde_json::Map::new();
        for symbol in trend_signal_formation::SYMBOLS {
            rows.insert(symbol.into(), json!({"open":12.0,"close":12.0,"high":12.1,"low":11.9,
                "pre_close":12.0,"volume":10000.0,"valuation_only":false,"up_limit":null,"down_limit":null}));
        }
        quotes.insert(day.clone(), Value::Object(rows));
    }
    let source = json!({"schema":"qr-trend-v2-native-engineering-v1", "initial_cash":100000.0,
        "delay":delay, "slippage_bps":5.0, "sessions":days, "quotes":quotes,
        "corporate_actions":[], "native_source":{
            "quotes_path":"synthetic", "events_path":"synthetic", "runtime_path":"synthetic",
            "cohort":"cash_start_2020", "scenario":if delay == 1 {"normal"} else {"delay"},
            "role":"base"}});
    (source, series)
}

fn replay(value: &Value, market: Vec<trend_signal_formation::ObservedSeries>) -> Value {
    let input = serde_json::to_vec(value).unwrap();
    trend_replay::from_test_fixture(&input, market).unwrap()
}

fn synthetic_source(value: &Value) -> trend_signal_source::SourceProjection {
    let sessions: Vec<_> = value["sessions"].as_array().unwrap().iter()
        .map(|x| x.as_str().unwrap().to_owned()).collect();
    let mut quotes = std::collections::BTreeMap::new();
    for (day, rows) in value["quotes"].as_object().unwrap() {
        let mut quotes_today = std::collections::BTreeMap::new();
        for (symbol, q) in rows.as_object().unwrap() {
            quotes_today.insert(symbol.clone(), trend_signal_source::SourceQuote {
                open:q["open"].as_f64().unwrap(), close:q["close"].as_f64().unwrap(),
                high:q["high"].as_f64().unwrap(), low:q["low"].as_f64().unwrap(),
                pre_close:q["pre_close"].as_f64().unwrap(), volume:q["volume"].as_f64().unwrap(),
                valuation_only:q["valuation_only"].as_bool().unwrap(),
                up_limit:q["up_limit"].as_f64(), down_limit:q["down_limit"].as_f64(),
            });
        }
        quotes.insert(day.clone(), quotes_today);
    }
    trend_signal_source::SourceProjection { sessions, quotes, series:Vec::new(), events:json!([]) }
}

#[test]
fn account_snapshots_follow_actual_fills_for_t1_and_t2() {
    let (one, market_one) = fixture(1);
    let (two, market_two) = fixture(2);
    let normal = replay(&one, market_one);
    let delayed = replay(&two, market_two);
    let t1 = normal["native_decisions"].as_array().unwrap();
    let t2 = delayed["native_decisions"].as_array().unwrap();
    assert!(t1[0]["holdings"].as_array().unwrap().is_empty());
    assert!(t2[0]["holdings"].as_array().unwrap().is_empty());
    assert!(!t1[1]["holdings"].as_array().unwrap().is_empty());
    assert!(t2[1]["holdings"].as_array().unwrap().is_empty());
    assert!(!t2[2]["holdings"].as_array().unwrap().is_empty());
    assert_eq!(normal["fills"][0]["trade_date"], "2020-01-03");
    assert_eq!(delayed["fills"][0]["trade_date"], "2020-01-04");
}

#[test]
fn declared_policy_only_rebalances_on_its_frozen_twenty_session_clock() {
    use std::collections::{BTreeMap, BTreeSet};
    let days = ["2020-01-02","2020-01-03","2020-01-06","2020-01-07"];
    let quote = json!({"open":10.0,"close":10.0,"high":10.2,"low":9.8,
        "pre_close":10.0,"volume":100000.0,"valuation_only":false,"up_limit":null,"down_limit":null});
    let quotes: serde_json::Map<_,_> = days.iter().map(|d| ((*d).to_owned(),json!({"A":quote}))).collect();
    let targets: serde_json::Map<_,_> = days.iter().map(|d| ((*d).to_owned(),json!({"A":0.25}))).collect();
    let input = json!({"schema":"qr-trend-v2-close-targets-v1","initial_cash":100000.0,
        "delay":1,"slippage_bps":5.0,"sessions":days,"quotes":quotes,"targets":targets,
        "corporate_actions":[]});
    let policy = trend_replay::DeclaredPolicy {scenario:"normal".into(),
        targets:days.iter().map(|d| ((*d).into(),vec![("A".into(),0.25)])).collect::<BTreeMap<_,_>>(),
        rebalance:[days[0].to_owned()].into_iter().collect::<BTreeSet<_>>()};
    let output = trend_replay::from_declared_policy(input,policy).unwrap();
    assert_eq!(output["fills"].as_array().unwrap().len(),1);
    assert_eq!(output["fills"][0]["trade_date"],days[1]);
    assert_eq!(output["native_targets"].as_array().unwrap().len(),3);
    let decisions = output["decisions"].as_array().unwrap();
    let first: Value = serde_json::from_str(decisions[0]["result_json"].as_str().unwrap()).unwrap();
    let second: Value = serde_json::from_str(decisions[1]["result_json"].as_str().unwrap()).unwrap();
    assert_eq!(first["orders"].as_array().unwrap().len(),1);
    assert!(second["orders"].as_array().unwrap().is_empty());
    let portfolio: Value = serde_json::from_str(decisions[1]["portfolio_json"].as_str().unwrap()).unwrap();
    assert_eq!(portfolio["holdings"]["A"]["shares"],2500);
}

#[test]
fn engineering_entry_rejects_self_declared_market_projections() {
    let (value, _) = fixture(1);
    let input = serde_json::to_vec(&value).unwrap();
    assert_eq!(trend_replay::from_frozen_input(&input, &wire::sha256(&input)).unwrap_err().code,
               "trend_native_untrusted_projection_rejected");
}

#[test]
fn native_equity_and_scenarios_follow_the_original_contract() {
    let (normal, normal_market) = fixture(1);
    let (delayed, delayed_market) = fixture(2);
    let output = replay(&normal, normal_market);
    let delay_output = replay(&delayed, delayed_market);
    assert_eq!(output["execution_contract"], json!([{"delay":1,"cost":1.0,
        "initial_cash":100000.0,"engine_version":"trend_cash_share_v2_decimal"}]));
    assert_eq!(delay_output["execution_contract"][0]["delay"], 2);
    assert_eq!(delay_output["execution_contract"][0]["cost"], 1.0);
    let account = output["daily_account"].as_array().unwrap();
    let equity = output["daily_equity"].as_array().unwrap();
    assert_eq!(equity.len(), account.len());
    assert_eq!(equity[0]["daily_return"], 0.0);
    for i in 0..account.len() {
        assert_eq!(equity[i]["trade_date"], account[i]["trade_date"]);
        assert_eq!(equity[i]["equity"], account[i]["reported_nav"]);
        if i > 0 {
            let nav = account[i]["reported_nav"].as_f64().unwrap();
            let previous = account[i-1]["reported_nav"].as_f64().unwrap();
            assert_eq!(equity[i]["daily_return"].as_f64().unwrap().to_bits(),
                       (nav / previous - 1.0).to_bits());
        }
    }
    let decisions = output["decisions"].as_array().unwrap();
    assert_eq!(decisions.len(), account.len()-1);
    let first: Value = serde_json::from_str(decisions[0]["result_json"].as_str().unwrap()).unwrap();
    assert_eq!(first["component_runs"].as_array().unwrap().len(), 3);
    assert!(first["execution_policy"].is_object());
    assert!(first["risk_status"].is_object());
    let (mut costly, costly_market) = fixture(1);
    costly["native_source"]["scenario"] = json!("cost");
    costly["slippage_bps"] = json!(10.0);
    assert_eq!(replay(&costly, costly_market)["execution_contract"][0]["cost"], 2.0);
}

#[test]
fn cash_candidate_records_python_compatible_complete_decisions() {
    let (mut input, market) = fixture(2);
    input["native_source"]["role"] = json!("control:cash");
    let output = replay(&input, market);
    let rows = output["decisions"].as_array().unwrap();
    assert_eq!(rows.len(), 3);
    assert_eq!(rows[0]["portfolio_json"], concat!(
        "{\"as_of_date\": \"2020-01-02\", \"cash\": 100000.0, \"cluster_assignments\": {}, ",
        "\"holdings\": {}, \"metadata\": {\"cash_source\": \"trade_history_ledger\", ",
        "\"initial_capital\": 100000.0, \"ledger_scope\": \"trend_current_default_family_mix\"}, ",
        "\"total_value\": 100000.0}"));
    let symbols = ["159735.SZ","159740.SZ","159741.SZ","159742.SZ","159747.SZ", "159807.SZ",
        "159819.SZ","159841.SZ","159842.SZ","159845.SZ","159851.SZ","159852.SZ",
        "159866.SZ","159869.SZ","159870.SZ","159901.SZ","159993.SZ","159994.SZ",
        "159996.SZ","159998.SZ"];
    let positions = symbols.iter().map(|name| format!("\"{name}\": {{\"target_weight\": 0.0}}"))
        .collect::<Vec<_>>().join(", ");
    let expected = format!(concat!("{{\"decision_date\": \"2020-01-02\", ",
        "\"decision_model\": \"declared_close_target_policy\", \"orders\": [], ",
        "\"target_portfolio\": {{\"target_positions\": {{{}}}}}}}"), positions);
    assert_eq!(rows[0]["result_json"], expected);
    assert_eq!(rows[0]["execution_in_window"], true);
    assert_eq!(rows[1]["execution_in_window"], true);
    assert_eq!(rows[2]["execution_in_window"], false);
}

#[test]
fn independent_account_audit_detects_tampering() {
    for delay in [1, 2] {
        let (input, market) = fixture(delay);
        let source = synthetic_source(&input);
        let output = replay(&input, market);
        let scenario = if delay == 1 {"normal"} else {"delay"};
        let proof = trend_replay::audit::audit_synthetic(&output, &source, scenario).unwrap();
        assert_eq!(proof["status"], "passed");
        assert_eq!(proof["sessions"], 4);
        assert!(!output["fills"].as_array().unwrap().is_empty());
        let mut altered = output.clone();
        altered["daily_account"][1]["cash_after"] = json!(0.0);
        assert!(trend_replay::audit::audit_synthetic(&altered, &source, scenario).is_err());
        altered = output.clone();
        altered["fills"][0]["fill_notional"] = json!(0.0);
        assert!(trend_replay::audit::audit_synthetic(&altered, &source, scenario).is_err());
        altered = output.clone();
        altered["native_targets"][0]["target_weight"] = json!(0.999);
        assert!(trend_replay::audit::audit_synthetic(&altered, &source, scenario).is_err());
        altered = output.clone();
        altered["decisions"][0]["execution_in_window"] = json!(false);
        assert!(trend_replay::audit::audit_synthetic(&altered, &source, scenario).is_err());
        let mut changed_source = synthetic_source(&input);
        let day = output["fills"][0]["trade_date"].as_str().unwrap();
        let symbol = output["fills"][0]["ts_code"].as_str().unwrap();
        changed_source.quotes.get_mut(day).unwrap().get_mut(symbol).unwrap().open += 0.01;
        assert!(trend_replay::audit::audit_synthetic(&output, &changed_source, scenario).is_err());
    }
}

#[test]
fn independent_audit_rebuilds_synthetic_split_and_dividend() {
    let (mut input, market) = fixture(1);
    let first = replay(&input, market.clone());
    let symbol = first["fills"].as_array().unwrap().iter()
        .find(|fill| fill["fill_quantity"].as_i64().unwrap() > 0)
        .unwrap()["ts_code"].as_str().unwrap().to_owned();
    input["corporate_actions"] = json!([
        {"kind":"split","symbol":symbol,"ex_date":"2020-01-04",
         "basis":{"ratio":"0.5","rounding":"floor"}},
        {"kind":"cash_dividend","symbol":symbol,"record_date":"2020-01-03",
         "ex_date":"2020-01-04","pay_date":"2020-01-05","cash_per_share":0.085,
         "entitlement_basis":null}]);
    let output = replay(&input, market);
    let mut source = synthetic_source(&input);
    source.events = json!([
        {"kind":"split","symbol":symbol,"ex_date":"2020-01-04","share_ratio":0.5,"rounding":"floor"},
        {"kind":"cash_dividend","symbol":symbol,"record_date":"2020-01-03",
         "ex_date":"2020-01-04","pay_date":"2020-01-05","cash_per_share":0.085}]);
    assert_eq!(output["corporate_actions"].as_array().unwrap().len(), 3);
    let proof = trend_replay::audit::audit_synthetic(&output, &source, "normal").unwrap();
    assert_eq!(proof["actions"], 3);
    let mut corrupted = output.clone();
    corrupted["corporate_actions"][0]["quantity_after"] = json!(1);
    assert!(trend_replay::audit::audit_synthetic(&corrupted, &source, "normal").is_err());
    corrupted = output.clone();
    corrupted["corporate_actions"][1]["receivable_delta"] = json!(0.0);
    assert!(trend_replay::audit::audit_synthetic(&corrupted, &source, "normal").is_err());
}

#[test]
fn shared_formation_cache_keeps_each_synthetic_account_exact() {
    for (scenario,delay,slippage) in [("normal",1,5.0),("cost",1,10.0),("delay",2,5.0)] {
        for role in ["base","candidate","control:cash","control:direct_parent",
                     "control:simple_transfer","control:state_parent"] {
            let (mut input,market) = fixture(delay);
            input["native_source"]["scenario"] = json!(scenario);
            input["native_source"]["role"] = json!(role);
            input["slippage_bps"] = json!(slippage);
            let bytes = serde_json::to_vec(&input).unwrap();
            let original = trend_replay::from_test_fixture(&bytes,market.clone()).unwrap();
            let cached = trend_replay::from_test_cached_fixture(&bytes,market).unwrap();
            assert_eq!(cached,original,"shared facts changed {role}/{scenario}");
        }
    }
}
