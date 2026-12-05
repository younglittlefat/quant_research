#[path = "../src/trend_signal_components.rs"]
mod trend_signal_components;
#[path = "../src/trend_signal_rolling.rs"]
mod trend_signal_rolling;

use chrono::{Duration, NaiveDate};
use trend_signal_components::{Component, SignalBar, component_state, scan_event};

// Frozen Python component_state/scan_component outputs for artificial prices;
// there are no accounts, real quotes, or investment results in this fixture.
#[test]
fn all_component_events_and_intents_match_frozen_python() {
    let start = NaiveDate::from_ymd_opt(2020, 1, 1).unwrap();
    let bars: Vec<_> = (0..180).map(|j| {
        let leg = if j % 80 < 40 { j % 40 } else { 80 - j % 80 };
        let close = 10.0 + 0.05 * leg as f64 + 0.02 * ((j * 7) % 11) as f64;
        SignalBar { day: start + Duration::days(j), high: close + 0.3, low: close - 0.25,
                    close, volume: 500.0 + 50.0 * ((j * 3) % 23) as f64 }
    }).collect();
    let cases = [
        (Component::Macd,
         ".........................................-.........................................+.......................................-........................................................",
         "?00000000000000000000000000000000000000000000000000000000000000000000000000000000001111111111111111111111111111111111111111000000000000000000000000000000000000000000000000000000000"),
        (Component::Supertrend,
         ".......................................................................................................................+.......................................-....................",
         "??????????00000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000001111111111111111111111111111111111111111000000000000000000000"),
        (Component::Aroon,
         "............................................................................................+.......................................-.......................................+.......",
         "?????????????????????????00000000000000000000000000000000000000000000000000000000000000000001111111111111111111111111111111111111111000000000000000000000000000000000000000011111111"),
    ];
    for (component, events_expected, state_expected) in cases {
        let mut events = String::new();
        let mut states = String::new();
        for bar in &bars {
            let event = scan_event(&bars, bar.day, component).unwrap();
            let state = component_state(&bars, bar.day, component).unwrap();
            events.push(match event { -1 => '-', 1 => '+', 0 => '.', _ => unreachable!() });
            states.push(match state.intended_position { None => '?', Some(true) => '1', Some(false) => '0' });
            assert_eq!(event, state.pending_order);
        }
        assert_eq!(events, events_expected, "{component:?} events");
        assert_eq!(states, state_expected, "{component:?} state");
    }
}

#[test]
fn missing_formation_bar_is_unknown_and_has_no_event() {
    let d = NaiveDate::from_ymd_opt(2020, 1, 2).unwrap();
    let bars = vec![SignalBar { day: d, high: 2.0, low: 1.0, close: 1.5, volume: 100.0 }];
    let missing = d + Duration::days(1);
    let state = component_state(&bars, missing, Component::Macd).unwrap();
    assert!(!state.observed && !state.ready);
    assert_eq!(state.intended_position, None);
    assert_eq!(scan_event(&bars, missing, Component::Macd).unwrap(), 0);
}

#[test]
fn late_future_bars_do_not_affect_an_earlier_signal() {
    let d = NaiveDate::from_ymd_opt(2020, 1, 2).unwrap();
    let mut bars = vec![SignalBar { day: d, high: 2.0, low: 1.0, close: 1.5, volume: 100.0 }];
    let expected = component_state(&bars, d, Component::Macd).unwrap();
    bars.push(SignalBar { day: d + Duration::days(1), high: f64::NAN,
                          low: 1.0, close: 1.5, volume: 100.0 });
    assert_eq!(component_state(&bars, d, Component::Macd).unwrap(), expected);
}
