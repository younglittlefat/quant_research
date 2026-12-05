#[path = "../src/trend_base.rs"] mod trend_base;
#[path = "../src/trend_signal.rs"] mod trend_signal;
#[path = "../src/trend_signal_cluster.rs"] mod trend_signal_cluster;
#[path = "../src/trend_signal_components.rs"] mod trend_signal_components;
#[path = "../src/trend_signal_csv.rs"] mod trend_signal_csv;
#[path = "../src/trend_signal_formation.rs"] mod trend_signal_formation;
#[path = "../src/trend_signal_momentum.rs"] mod trend_signal_momentum;
#[path = "../src/trend_signal_rolling.rs"] mod trend_signal_rolling;
#[path = "../src/trend_signal_volatility.rs"] mod trend_signal_volatility;

use chrono::{Duration, NaiveDate};
use trend_signal_formation::{ObservedBar, ObservedSeries, SYMBOLS};

fn series() -> Vec<ObservedSeries> {
    let start = NaiveDate::from_ymd_opt(2020, 1, 1).unwrap();
    SYMBOLS.iter().map(|symbol| ObservedSeries { symbol: (*symbol).to_owned(),
        bars: (0..40).map(|i| ObservedBar { day: start + Duration::days(i),
            open: 10.0, high: 10.1, low: 9.9, close: 10.0, volume: 1000.0,
            adj_factor: 1.0 }).collect(),
    }).collect()
}

#[test]
fn the_same_market_uses_each_accounts_actual_holdings() {
    let as_of = NaiveDate::from_ymd_opt(2020, 2, 9).unwrap();
    let formed = trend_signal_formation::prepare_day(&series(), as_of).unwrap();
    let flat = trend_base::Account { as_of, cash: 100_000.0, total_value: 100_000.0, holdings: vec![] };
    let invested = trend_base::Account { as_of, cash: 99_000.0, total_value: 100_000.0,
        holdings: vec![trend_base::Holding { symbol: SYMBOLS[0].into(), shares: 100,
            cost_basis: 10.0, entry_date: as_of - Duration::days(2), stop_level: 0.0 }] };
    assert!(formed.deployed_base(&flat).unwrap().orders.is_empty());
    let result = formed.deployed_base(&invested).unwrap();
    assert_eq!(result.orders.len(), 1);
    assert_eq!(result.orders[0].action, trend_base::Action::Buy);
    assert_eq!(result.orders[0].shares, 1400);
}

#[test]
fn future_bad_data_is_invisible_and_unknown_universe_is_rejected() {
    let as_of = NaiveDate::from_ymd_opt(2020, 2, 9).unwrap();
    let mut input = series();
    let expected = trend_signal_formation::prepare_day(&input, as_of).unwrap()
        .candidate(trend_signal::Role::ConsensusTransfer).unwrap().target;
    input[0].bars.push(ObservedBar { day: as_of + Duration::days(1), open: f64::NAN,
        high: 10.0, low: 10.0, close: 10.0, volume: 1.0, adj_factor: 1.0 });
    let actual = trend_signal_formation::prepare_day(&input, as_of).unwrap()
        .candidate(trend_signal::Role::ConsensusTransfer).unwrap().target;
    assert_eq!(actual, expected);
    input[0].symbol = "UNKNOWN".into();
    assert!(trend_signal_formation::prepare_day(&input, as_of).is_err());
}

#[test]
fn account_cache_drops_only_history_outside_the_frozen_risk_window() {
    let as_of = NaiveDate::from_ymd_opt(2022, 2, 28).unwrap();
    let start = NaiveDate::from_ymd_opt(2019, 1, 1).unwrap();
    let input: Vec<_> = SYMBOLS.iter().map(|symbol| ObservedSeries {symbol:(*symbol).to_owned(),
        bars:(0..=(as_of-start).num_days()).map(|n| ObservedBar {
            day:start+Duration::days(n),open:10.0,high:10.1,low:9.9,close:10.0,
            volume:1000.0,adj_factor:1.0 }).collect()}).collect();
    let formed = trend_signal_formation::prepare_day(&input,as_of).unwrap();
    let account = trend_base::Account {as_of,cash:99000.0,total_value:100000.0,
        holdings:vec![trend_base::Holding {symbol:SYMBOLS[0].into(),shares:100,
            cost_basis:11.0,entry_date:as_of-Duration::days(700),stop_level:0.0}]};
    let (_,original) = formed.deployed_base_complete(&account).unwrap();
    let (_,cached) = formed.compact_for_accounts().unwrap().deployed_base_complete(&account).unwrap();
    assert_eq!(cached,original);
    assert_eq!(cached["risk_status"][SYMBOLS[0]]["time_stop"],true);
}
