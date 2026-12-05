#[path = "../src/metrics.rs"]
mod evaluation;

use evaluation::{
    adverse_window, holm, metrics, paired_metrics, session_returns, stress_gaps, stress_risk,
    withdrawal_adjusted_return, AdverseWindow, Metrics, MetricsError,
};

const CANDIDATE: [f64; 5] = [-0.05, 0.03, -0.02, 0.04, 0.01];
const CONTROL: [f64; 5] = [-0.10, 0.03, 0.02, -0.02, 0.04];

// The expected fields are float64 bit patterns from Python's original
// core.evaluation and stress_native at 220173534edca7f70fce5301ad0253847d9978e3,
// with NumPy 2.2.6 and pandas 2.3.3 (Windows x64).
fn assert_metrics(
    actual: Metrics,
    sessions: usize,
    [annual_return, annual_volatility, max_drawdown, total_return]: [u64; 4],
    sharpe: Option<u64>,
) {
    assert_eq!(actual.sessions, sessions);
    assert_eq!(
        actual.annual_return.to_bits(),
        annual_return,
        "annual return"
    );
    assert_eq!(
        actual.annual_volatility.to_bits(),
        annual_volatility,
        "volatility"
    );
    assert_eq!(actual.max_drawdown.to_bits(), max_drawdown, "drawdown");
    assert_eq!(actual.total_return.to_bits(), total_return, "total return");
    assert_eq!(actual.sharpe.map(f64::to_bits), sharpe, "Sharpe");
}

#[test]
fn core_metrics_preserve_first_session_loss_and_numpy_reduction() {
    assert_metrics(
        metrics(&CANDIDATE).unwrap(),
        5,
        [
            0x3fdc279b65559f8c,
            0x3fe2cd6244cf5a53,
            0xbfa99999999999a0,
            0x3f7dbcbcbce7db00,
        ],
        Some(0x3feb72d677237e3b),
    );

    let returns: Vec<_> = (0..267)
        .map(|i| ((i * 37) % 173 - 86) as f64 * 0.000125)
        .collect();
    assert_metrics(
        metrics(&returns).unwrap(),
        267,
        [
            0x3f924f8614d01c80,
            0x3fb9765c34168b17,
            0xbfa96b2bed35f2b0,
            0x3f93692be53ba0c0,
        ],
        Some(0x3fcd26a1d2b45ff1),
    );
}

#[test]
fn long_series_crosses_numpy_ufunc_buffer_boundary() {
    let returns: Vec<_> = (0..8193)
        .map(|i| ((i * 39 + 26) % 409 - 204) as f64 * 0.000029 + 0.0005)
        .collect();
    assert_metrics(
        metrics(&returns).unwrap(),
        8193,
        [
            0x3fc0e7a9c5abb710,
            0x3fabd5629affd72f,
            0xbf900dad2cb8f260,
            0x404bb736b72b488a,
        ],
        Some(0x40027a0b546b98cf),
    );
}

#[test]
fn cash_flow_uses_actual_withdrawals_and_previous_nav() {
    let nav = [940., 980., 978., 1000.];
    let paid = [10., 0., 5., 0.];
    let previous = [1000., 940., 980., 978.];
    let returns: [f64; 4] =
        std::array::from_fn(|i| withdrawal_adjusted_return(previous[i], nav[i], paid[i]));
    assert_eq!(
        returns.map(f64::to_bits),
        [
            0xbfa99999999999a0,
            0x3fa5c9882b931060,
            0x3f6913da62386c00,
            0x3f9708e658ff7a00
        ],
    );
    assert_metrics(
        metrics(&returns).unwrap(),
        4,
        [
            0x3ffaf897ac63ab16,
            0x3fe4336c62d0ce73,
            0xbfa99999999999a0,
            0x3f902f3a5b00bf00,
        ],
        Some(0x3ffcea900c19bb26),
    );
}

#[test]
fn sharpe_null_and_total_loss_boundaries_follow_core_evaluation() {
    assert_metrics(metrics(&[0.0; 3]).unwrap(), 3, [0; 4], None);
    assert_metrics(
        metrics(&[-4e-16, 4e-16]).unwrap(),
        2,
        [0, 0x3d04389aceba09c2, 0xbcc0000000000000, 0],
        None,
    );
    assert_metrics(
        metrics(&[-5e-16, 5e-16]).unwrap(),
        2,
        [
            0xbd0f800000000000,
            0x3d0946c182688c33,
            0xbcc4000000000000,
            0xbca0000000000000,
        ],
        Some(0),
    );
    assert_metrics(
        metrics(&[-0.9999999999999999, 0.0]).unwrap(),
        2,
        [
            0xbff0000000000000,
            0x4026732f8d0e2f77,
            0xbfefffffffffffff,
            0xbfefffffffffffff,
        ],
        Some(0xc026732f8d0e2f76),
    );
}

#[test]
fn return_series_rejects_missing_nonfinite_and_total_loss_observations() {
    for returns in [
        &[] as &[f64],
        &[0.0],
        &[0.0, f64::NAN],
        &[0.0, f64::INFINITY],
        &[0.0, f64::NEG_INFINITY],
        &[0.0, -1.0],
        &[0.0, -1.01],
    ] {
        assert_eq!(
            metrics(returns),
            Err(MetricsError::InvalidReturnSeries {
                observations: returns.len()
            })
        );
    }
}

#[test]
fn paired_depth_and_signed_stress_have_opposite_drawdown_gaps() {
    let days = [1, 2, 3, 4, 5];
    let pair = paired_metrics(&days, &CANDIDATE, &days, &CONTROL).unwrap();
    assert_metrics(
        pair.control,
        5,
        [
            0xbfeb09a02a80aa5d,
            0x3fed17c8fb227e13,
            0xbfb9999999999998,
            0xbfa296a6dc338340,
        ],
        Some(0xbffa9bffa1037352),
    );
    assert_eq!(pair.candidate, metrics(&CANDIDATE).unwrap());
    assert_eq!(pair.annual_return_gap.to_bits(), 0x3ff48eb6ee95bd12);
    assert_eq!(pair.volatility_increment.to_bits(), 0xbfd494cd6ca64780);
    assert_eq!(pair.drawdown_increment.to_bits(), 0xbfa9999999999990);

    let stressed = stress_risk(&days, &CANDIDATE).unwrap();
    let normal = stress_risk(&days, &CONTROL).unwrap();
    assert_eq!(stressed.sessions, 5);
    assert_eq!(stressed.total_return.to_bits(), 0x3f7dbcbcbce7db00);
    let gap = stress_gaps(&stressed, &normal);
    assert_eq!(gap.annual_return.to_bits(), 0x3ff48eb6ee95bd12);
    assert_eq!(gap.annual_volatility.to_bits(), 0xbfd494cd6ca64780);
    assert_eq!(gap.max_drawdown.to_bits(), 0x3fa9999999999990);
}

#[test]
fn calendar_rules_stay_specific_to_each_evaluator() {
    let returns = [0.0, 0.01, 0.02];
    let days = [1, 2, 3];
    assert_eq!(session_returns(&days, &days, &returns), Ok(&returns[..]));
    for invalid in [
        &[1, 2][..],
        &[1, 2, 4],
        &[1, 1, 3],
        &[2, 1, 3],
        &[1, 2, 3, 4],
    ] {
        assert_eq!(
            session_returns(invalid, &days, &returns),
            Err(MetricsError::InvalidSessionCoverage)
        );
        assert_eq!(
            paired_metrics(invalid, &returns, &days, &returns),
            Err(MetricsError::UnmatchedAccountCalendars)
        );
    }

    for invalid in [&[1, 1, 3], &[2, 1, 3]] {
        assert!(paired_metrics(invalid, &returns, invalid, &returns).is_ok());
        assert_eq!(
            stress_risk(invalid, &returns),
            Err(MetricsError::InvalidStressCalendar)
        );
    }
    assert_eq!(
        stress_risk::<i32>(&[], &[]),
        Err(MetricsError::InvalidStressCalendar)
    );
    assert_eq!(
        stress_risk(&[1], &[0.0]),
        Err(MetricsError::InvalidReturnSeries { observations: 1 })
    );
}

#[test]
fn stress_rejects_nonfinite_outputs_from_finite_input_overflow() {
    let returns = [1e300, 1e300];
    let core = metrics(&returns).unwrap();
    assert_eq!(core.total_return, f64::INFINITY);
    assert!(core.max_drawdown.is_nan());
    assert_eq!(
        stress_risk(&[1, 2], &returns),
        Err(MetricsError::NonFiniteStressMetrics)
    );
}

#[test]
fn holm_returns_adjusted_values_in_original_order() {
    let values = [0.6, 0.001, 0.01, 0.8, 0.01, 0.001, 0.01, 0.99, 0.015];
    let actual: Vec<_> = holm(&values)
        .unwrap()
        .into_iter()
        .map(f64::to_bits)
        .collect();
    assert_eq!(
        actual,
        [
            0x3ff0000000000000,
            0x3f826e978d4fdf3c,
            0x3fb1eb851eb851ec,
            0x3ff0000000000000,
            0x3fb1eb851eb851ec,
            0x3f826e978d4fdf3c,
            0x3fb1eb851eb851ec,
            0x3ff0000000000000,
            0x3fb1eb851eb851ec,
        ],
    );
    assert_eq!(holm(&[0.8, 0.7, 1.0, 0.9]).unwrap(), [1.0; 4]);
    assert!(holm(&[]).unwrap().is_empty());
}

#[test]
fn holm_keeps_signed_zero_and_rejects_invalid_p_values() {
    let values = [0.0, -0.0, 1.0, 0.2, -0.0, 0.0];
    let actual: Vec<_> = holm(&values)
        .unwrap()
        .into_iter()
        .map(f64::to_bits)
        .collect();
    assert_eq!(
        actual,
        [
            0,
            0x8000000000000000,
            0x3ff0000000000000,
            0x3fd999999999999a,
            0x8000000000000000,
            0
        ],
    );
    for invalid in [f64::NAN, f64::NEG_INFINITY, f64::INFINITY, -0.01, 1.01] {
        assert_eq!(holm(&[0.1, invalid]), Err(MetricsError::InvalidPValues));
    }
}

// Business-session offsets are relative to Monday, 2024-01-01. These fixtures
// preserve the Python date labels despite gaps in the trading calendar.
fn business_days(count: usize) -> Vec<usize> {
    (0..count).map(|i| i / 5 * 7 + i % 5).collect()
}

#[test]
fn adverse_window_freezes_numpy_reduction_and_dates_for_near_ties() {
    let motif = [
        0.001, 0.004, 0.0001, -0.01, -0.002, 0.02, -0.033, 0.02, -0.002, 0.001, -0.033, 0.02,
        -0.002, -0.002, 0.02, 0.02, 0.0001, 0.004, 0.004, 0.004,
    ];
    let returns = motif.repeat(2);
    let days = business_days(returns.len());
    assert_eq!(
        adverse_window(&days, &returns).unwrap(),
        AdverseWindow::Available {
            sessions: 20,
            start: 10,
            end: 37,
            total_return: f64::from_bits(0x3fa0a741eeada4f8),
        },
    );
}

#[test]
fn adverse_window_returns_first_exact_tie_and_handles_an_exact_length() {
    let days = business_days(22);
    assert_eq!(
        adverse_window(&days, &[0.0; 22]).unwrap(),
        AdverseWindow::Available {
            sessions: 20,
            start: 0,
            end: 25,
            total_return: 0.0
        },
    );
    assert_eq!(
        adverse_window(&days[..20], &[0.012, -0.02].repeat(10)).unwrap(),
        AdverseWindow::Available {
            sessions: 20,
            start: 0,
            end: 25,
            total_return: f64::from_bits(0xbfb45443eb1fc4e8),
        },
    );
}

#[test]
fn adverse_window_checks_date_alignment_and_reports_short_history() {
    let days = business_days(20);
    assert_eq!(
        adverse_window(&days[..19], &[0.0; 19]).unwrap(),
        AdverseWindow::Unavailable {
            reason: "fewer than 20 account sessions"
        },
    );
    assert_eq!(
        adverse_window(&days[..19], &[0.0; 20]),
        Err(MetricsError::InvalidStressCalendar),
    );
}

#[test]
fn adverse_window_preserves_tiny_losses_and_python_argmin_nonfinite_behavior() {
    let mut returns = [0.0; 26];
    let days = business_days(returns.len());
    returns[3] = -4e-16;
    assert_eq!(
        adverse_window(&days, &returns).unwrap(),
        AdverseWindow::Available {
            sessions: 20,
            start: 0,
            end: 25,
            total_return: f64::from_bits(0xbcbcd2b297d889bc),
        },
    );
    returns[3] = 0.0;
    returns[22] = f64::NAN;
    assert!(matches!(
        adverse_window(&days, &returns).unwrap(),
        AdverseWindow::Available { start: 3, end: 30, total_return, .. } if total_return.is_nan()
    ));
    assert!(stress_risk(&days, &returns).is_err());
    returns[22] = -1.0;
    assert_eq!(
        adverse_window(&days, &returns).unwrap(),
        AdverseWindow::Available {
            sessions: 20,
            start: 3,
            end: 30,
            total_return: -1.0
        },
    );
    assert!(stress_risk(&days, &returns).is_err());
}
