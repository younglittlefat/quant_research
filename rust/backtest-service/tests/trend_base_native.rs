#[path = "../src/trend_base.rs"]
mod trend_base;
#[path = "../src/trend_signal_rolling.rs"]
mod trend_signal_rolling;

use chrono::NaiveDate;
use trend_base::{Account, Action, Bar, Holding, MarketAsset};

fn day(year: i32, month: u32, day: u32) -> NaiveDate {
    NaiveDate::from_ymd_opt(year, month, day).unwrap()
}

fn input(as_of: NaiveDate) -> Vec<MarketAsset> {
    (0..20).map(|i| MarketAsset {
        symbol: format!("S{i:02}"), score: None, rank: None, cluster: None,
        sigma: None, events: [0; 3],
        bars: vec![Bar { day: as_of, high: 10.1, low: 9.9, close: 10.0 }],
    }).collect()
}

fn account(as_of: NaiveDate, qty: i64, entered: NaiveDate) -> Account {
    Account { as_of, cash: 50_000.0, total_value: 100_000.0,
        holdings: if qty == 0 { vec![] } else { vec![Holding {
            symbol: "S00".into(), shares: qty, cost_basis: 10.0,
            entry_date: entered, stop_level: 0.0,
        }] },
    }
}

#[test]
fn each_account_forms_its_own_full_exit_and_quantities() {
    let as_of = day(2020, 2, 3);
    let assets = input(as_of);
    let entry = day(2020, 2, 1);
    let empty = trend_base::decide(&assets, &account(as_of, 0, entry)).unwrap();
    let first = trend_base::decide(&assets, &account(as_of, 100, entry)).unwrap();
    let second = trend_base::decide(&assets, &account(as_of, 250, entry)).unwrap();
    assert!(empty.orders.is_empty());
    assert_eq!(first.orders.len(), 1);
    assert_eq!(first.orders[0].action, Action::Sell);
    assert_eq!(first.orders[0].shares, 100);
    assert_eq!(first.orders[0].reason, "risk_exit");
    assert_eq!(second.orders[0].shares, 250);
}

#[test]
fn same_day_purchase_cannot_be_sold() {
    let as_of = day(2020, 2, 3);
    let result = trend_base::decide(&input(as_of), &account(as_of, 100, as_of)).unwrap();
    assert!(result.orders.is_empty());
}

#[test]
fn formation_cannot_see_future_bars_or_create_a_stale_event() {
    let as_of = day(2020, 2, 3);
    let mut assets = input(as_of);
    let held = account(as_of, 100, day(2020, 2, 1));
    let before = trend_base::decide(&assets, &held).unwrap();
    assets[0].bars.push(Bar { day: day(2020, 2, 4), high: f64::NAN, low: 99.0, close: 100.0 });
    let after = trend_base::decide(&assets, &held).unwrap();
    assert_eq!(before.orders[0].price.to_bits(), after.orders[0].price.to_bits());
    assert_eq!(before.orders[0].shares, after.orders[0].shares);
    assets[1].bars[0].day = day(2020, 2, 1);
    assets[1].events[0] = 1;
    assert!(trend_base::decide(&assets, &held).is_err());
}

#[test]
fn cost_basis_and_entry_time_are_account_specific() {
    let as_of = day(2020, 4, 4);
    let assets = input(as_of);
    let recent = account(as_of, 100, day(2020, 4, 1));
    let mut old = account(as_of, 100, day(2020, 1, 1));
    old.holdings[0].cost_basis = 20.0;
    let normal = trend_base::decide(&assets, &recent).unwrap();
    let stopped = trend_base::decide(&assets, &old).unwrap();
    assert_eq!(normal.orders[0].reason, "risk_exit");
    assert!(stopped.orders[0].reason.contains("Time stop triggered"));
}

#[test]
fn excluded_blended_holding_keeps_its_first_component_exit_reason() {
    let as_of = day(2020, 2, 3);
    let mut assets = input(as_of);
    for asset in assets.iter_mut().take(3) {
        asset.cluster = Some(0);
        asset.sigma = Some(0.02);
    }
    let holdings = (0..3).map(|i| Holding { symbol:format!("S{i:02}"), shares:1000,
        cost_basis:10.0, entry_date:day(2020, 2, 1), stop_level:0.0 }).collect();
    let result = trend_base::decide(&assets, &Account { as_of, cash:70000.0,
        total_value:100000.0, holdings }).unwrap();
    assert_eq!(result.target_positions.len(), 2);
    let exit = result.orders.iter().find(|o| o.symbol == "S02").unwrap();
    assert_eq!(exit.action, Action::Sell);
    assert_eq!(exit.shares, 1000);
    assert_eq!(exit.reason, "family_mix:macd_core");
    assert_eq!(result.origins.get("S02"), Some(&0));
}

#[test]
fn detailed_policy_preserves_deferred_and_forced_orders() {
    let as_of = day(2020, 2, 3);
    let mut assets = input(as_of);
    assets[0].sigma = Some(0.02);
    let held = account(as_of, 1549, day(2020, 2, 1));
    let quotes: Vec<_> = assets.iter().map(|asset| Some(trend_base::DetailQuote {
        day:as_of, price:asset.bars[0].close, adjusted_close:asset.bars[0].close })).collect();
    let decision = trend_base::decide(&assets, &held).unwrap();
    assert!(decision.orders.is_empty());
    assert_eq!(decision.deferred_orders[0].shares, 49);
    let detail = trend_base::complete_result(&assets, &held, &quotes, &decision).unwrap();
    assert_eq!(detail["raw_orders"][0]["estimated_value"], 490.0);
    assert_eq!(detail["execution_policy"]["estimated_actionable_value"], 0);
    assert_eq!(detail["execution_policy"]["estimated_deferred_value"], 490.0);
    assert_eq!(detail["execution_policy_decisions"][0]["deferred_accumulation"]["prior_deferred_value"], 0);
    assert_eq!(detail["deferred_orders"][0]["defer_reason"], "below_min_notional");
    assert_eq!(detail["target_portfolio"]["to_hold"], serde_json::json!(["S00"]));

    assets[0].sigma = None;
    let forced = trend_base::decide(&assets, &account(as_of, 10, day(2020, 2, 1))).unwrap();
    let detail = trend_base::complete_result(&assets, &account(as_of, 10, day(2020, 2, 1)), &quotes, &forced).unwrap();
    assert_eq!(detail["orders"][0]["shares"], 10);
    assert_eq!(detail["execution_policy_decisions"][0]["forced_exit_exempt"], true);
    assert!(detail["deferred_orders"].as_array().unwrap().is_empty());
}

// Golden data obtained from the SHA-pinned Python deployed policy and order
// functions, on an artificial 20-symbol market. It is not a backtest result.
#[test]
fn synthetic_snapshot_matches_frozen_deployed_python() {
    let as_of = day(2020, 2, 9);
    let start = day(2020, 1, 1);
    let sigmas = [
        0.03714611207366715, 0.032291315105524264, 0.037363783283496356,
        0.03257873604618514, 0.030149585399475667, 0.03312415743350571,
        0.030666574472920854, 0.033415544838466656, 0.030944997510566858,
        0.0339694675890302, 0.03147186372118577, 0.03426438139953096,
        0.03175494391214238, 0.03714611207366715, 0.032291315105524264,
        0.037363783283496356, 0.03257873604618514, 0.030149585399475667,
        0.03312415743350571, 0.030666574472920854,
    ];
    let active = [vec![0, 2, 3, 5, 8], vec![1, 2, 6, 7], vec![0, 4, 5, 9]];
    let mut assets = Vec::new();
    for i in 0..20 {
        let bars = (0..40).map(|j| {
            let price = 10.0 + 0.07 * ((i * 7 + j * 11) % 13) as f64;
            Bar { day: start + chrono::Duration::days(j as i64),
                  high: price * 1.01, low: price * 0.99, close: price }
        }).collect();
        assets.push(MarketAsset { symbol: format!("S{i:02}"), score: Some((20 - i) as f64),
            rank: Some(i + 1), cluster: Some((i / 2) as i32), sigma: Some(sigmas[i]),
            events: [i8::from(active[0].contains(&i)), i8::from(active[1].contains(&i)),
                     i8::from(active[2].contains(&i))], bars });
    }
    let account = Account { as_of, cash: 50_000.0, total_value: 100_000.0, holdings: vec![
        Holding { symbol: "S02".into(), shares: 700, cost_basis: 10.0,
                  entry_date: day(2020, 1, 10), stop_level: 0.0 },
        Holding { symbol: "S10".into(), shares: 500, cost_basis: 10.8,
                  entry_date: day(2020, 1, 12), stop_level: 0.0 },
        Holding { symbol: "S14".into(), shares: 100, cost_basis: 10.3,
                  entry_date: as_of, stop_level: 0.0 },
    ] };
    let result = trend_base::decide(&assets, &account).unwrap();
    let expected: [(&str, i64, f64); 12] = [
        ("S10", 1400, 0.14626012371533295), ("S14", 1300, 0.14504529155122528),
        ("S05", 1000, 0.10705785187781931), ("S02", 1000, 0.10341255158322611),
        ("S00", 900, 0.09822331391190864), ("S08", 700, 0.08026012371533295),
        ("S03", 700, 0.07834792649629317), ("S01", 300, 0.036),
        ("S06", 300, 0.036), ("S07", 300, 0.036),
        ("S04", 200, 0.03), ("S09", 200, 0.03),
    ];
    assert_eq!(result.target_positions.len(), expected.len());
    for (actual, (symbol, shares, weight)) in result.target_positions.iter().zip(expected) {
        assert_eq!((actual.symbol.as_str(), actual.shares), (symbol, shares));
        assert_eq!(actual.weight.to_bits(), weight.to_bits(), "weight for {symbol}");
    }
    assert_eq!(result.orders.len(), 12);
    assert!(result.deferred_orders.is_empty());
    assert_eq!(result.orders[3].symbol, "S02");
    assert_eq!(result.orders[3].shares, 300);
    assert_eq!(result.orders[3].signal_strength, -1.0);
    assert_eq!(result.orders[3].reason, "rebalance_add");
    let quotes: Vec<_> = assets.iter().map(|asset| {
        let bar = asset.bars.last().unwrap();
        Some(trend_base::DetailQuote { day:bar.day, price:bar.close, adjusted_close:bar.close })
    }).collect();
    let complete = trend_base::complete_result(&assets, &account, &quotes, &result).unwrap();
    // Generated by trend_base_detail_fixture.py from SHA-checked frozen
    // Python source on these artificial inputs; compares every result field.
    let expected: serde_json::Value = serde_json::from_str(include_str!("trend_base_detail_golden.json")).unwrap();
    assert_eq!(complete, expected);
}
