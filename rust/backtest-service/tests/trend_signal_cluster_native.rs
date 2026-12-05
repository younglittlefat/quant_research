#[path = "../src/trend_signal_cluster.rs"]
mod trend_signal_cluster;

use chrono::{Duration, NaiveDate};
use trend_signal_cluster::{CloseBar, CloseSeries, clusters};

// Canonical class labels are taken from the frozen SciPy/pandas functions on
// artificial bars. Equivalent cluster membership, not SciPy's arbitrary IDs,
// is the datum compared here.
#[test]
fn synthetic_correlations_and_average_linkage_match_frozen_python() {
    let start = NaiveDate::from_ymd_opt(2020, 1, 1).unwrap();
    let mut input = Vec::new();
    for i in 0..20 {
        let mut bars = Vec::new();
        for j in 0..80 {
            if i >= 12 && j >= 20 { continue; }
            if (i == 4 || i == 10) && (j % 7 == 0 || j % 7 == 1) { continue; }
            let u = ((j*7)%17) as f64 * 0.3 + j as f64 * 0.01;
            let v = ((j*11)%13) as f64 * 0.2 + j as f64 * 0.02;
            let close = match i % 6 { 0 | 1 => 100.0 + u, 2 => 100.0 - u,
                3 => 100.0, 4 => 80.0 + v, _ => 85.0 + v };
            bars.push(CloseBar { day: start + Duration::days(j), close });
        }
        input.push(CloseSeries { symbol: format!("S{i:02}"), bars });
    }
    let as_of = start + Duration::days(79);
    let expected = vec![Some(0), Some(0), Some(1), Some(2), Some(3), Some(3),
                        Some(0), Some(0), Some(1), Some(4), Some(3), Some(3),
                        None, None, None, None, None, None, None, None];
    assert_eq!(clusters(&input, as_of).unwrap(), expected);
    input[0].bars.push(CloseBar { day: as_of + Duration::days(1), close: f64::NAN });
    assert_eq!(clusters(&input, as_of).unwrap(), expected);
}

#[test]
fn no_mature_series_is_unclustered_and_no_overlap_is_an_error() {
    let start = NaiveDate::from_ymd_opt(2020, 1, 1).unwrap();
    let make = |name: &str, offset: i64, count: i64| CloseSeries {
        symbol: name.into(),
        bars: (0..count).map(|i| CloseBar { day: start + Duration::days(i + offset),
                                            close: 100.0 + i as f64 }).collect(),
    };
    let short = vec![make("A", 0, 3), make("B", 0, 4)];
    assert_eq!(clusters(&short, start + Duration::days(10)).unwrap(), vec![None, None]);
    let separated = vec![make("A", 0, 40), make("B", 100, 40)];
    // ffill's limit counts rows in the union of observed return dates, not
    // elapsed days: without a third series, five late rows still overlap.
    assert_eq!(clusters(&separated, start + Duration::days(140)).unwrap(), vec![Some(0), Some(1)]);
    let bridged = vec![make("A", 0, 40), make("B", 100, 40), make("C", 0, 140)];
    assert!(clusters(&bridged, start + Duration::days(140)).is_err());
}
