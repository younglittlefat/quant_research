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
#[path = "../src/trend_signal_volatility.rs"] mod trend_signal_volatility;
#[path = "../src/trend_signal_source.rs"] mod trend_signal_source;

use std::path::PathBuf;

#[test]
#[ignore = "requires verified frozen NAS inputs; no account replay"]
fn verified_source_projection() {
    let path = |name| PathBuf::from(std::env::var_os(name).expect("source path missing"));
    let quotes = path("QR_TREND62_QUOTES");
    let events = path("QR_TREND62_EVENTS");
    let continuous = path("QR_TREND62_CONTINUOUS");
    let annual = path("QR_TREND62_ANNUAL");
    let all = trend_signal_source::load(&quotes, &events, &continuous, "continuous").unwrap();
    assert_eq!(all.sessions.len(), 1665);
    assert_eq!(all.quotes.values().map(|v| v.len()).sum::<usize>(), 28885);
    assert_eq!(all.series.iter().map(|v| v.bars.len()).sum::<usize>(), 29371);
    assert_eq!(all.events.as_array().unwrap().len(), 8);
    // The old engineering JSON is used only as a source-price projection
    // oracle. Its orders are never passed into the new formation or replay.
    let reference = std::fs::read(path("QR_TREND62_REFERENCE_PROJECTION")).unwrap();
    assert_eq!(reference.len(), 4_805_463);
    assert_eq!(wire::sha256(&reference), "5b698826b72ecd99515fd580726d6701ee16e07eb59cfbd8d3bc587029715d4b");
    let original: serde_json::Value = serde_json::from_slice(&reference).unwrap();
    let expected = original["quotes"].as_object().unwrap();
    for (day, rows) in &all.quotes {
        let signed_rows = expected[day].as_object().unwrap();
        assert_eq!(rows.len(), signed_rows.len(), "quotes count {day}");
        for (symbol, q) in rows {
            let row = &signed_rows[symbol];
            for (key, actual) in [("open", q.open), ("close", q.close), ("high", q.high),
                ("low", q.low), ("pre_close", q.pre_close), ("volume", q.volume)] {
                assert_eq!(actual.to_bits(), row[key].as_f64().unwrap().to_bits(), "{day} {symbol} {key}");
            }
            for (key, actual) in [("up_limit", q.up_limit), ("down_limit", q.down_limit)] {
                assert_eq!(actual.map(f64::to_bits), row[key].as_f64().map(f64::to_bits), "{day} {symbol} {key}");
            }
            assert_eq!(q.valuation_only, row["valuation_only"].as_bool().unwrap());
        }
    }
    let year = trend_signal_source::load(&quotes, &events, &annual, "cash_start_2020").unwrap();
    assert_eq!(year.sessions.len(), 243);
    assert_eq!(year.quotes.values().map(|v| v.len()).sum::<usize>(), 1302);
    assert_eq!(year.series.iter().map(|v| v.bars.len()).sum::<usize>(), 29371);
    assert!(trend_signal_source::load(&quotes, &events, &continuous, "cash_start_2020").is_err());
}
