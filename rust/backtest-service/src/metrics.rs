//! Shared daily-return evaluation and advisory stress statistics.
//!
//! Account adapters supply their contract's verified daily returns. In particular,
//! spendable cash, terminal NAV and wealth including withdrawals are account fields.

#[path = "stress_concentration.rs"]
pub mod stress_concentration;

const SESSIONS_PER_YEAR: f64 = 252.0;
const STRESS_WINDOW_SESSIONS: usize = 20;

#[derive(Debug, PartialEq, Eq)]
pub enum MetricsError {
    InvalidReturnSeries { observations: usize },
    UnmatchedAccountCalendars,
    InvalidSessionCoverage,
    InvalidStressCalendar,
    NonFiniteStressMetrics,
    InvalidPValues,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Metrics {
    pub annual_return: f64,
    pub annual_volatility: f64,
    pub max_drawdown: f64,
    pub sharpe: Option<f64>,
    pub total_return: f64,
    pub sessions: usize,
}

/// The frozen household ledger and cash audit use the actual amount paid out.
/// The first observation uses the cohort's opening capital as `previous_nav`.
pub fn withdrawal_adjusted_return(previous_nav: f64, nav: f64, paid_withdrawal: f64) -> f64 {
    (nav + paid_withdrawal) / previous_nav - 1.0
}

/// `quant_research.core.evaluation.metrics` on contiguous daily returns.
pub fn metrics(returns: &[f64]) -> Result<Metrics, MetricsError> {
    let sessions = returns.len();
    if sessions < 2 || returns.iter().any(|r| !r.is_finite() || *r <= -1.0) {
        return Err(MetricsError::InvalidReturnSeries {
            observations: sessions,
        });
    }

    let mut nav = 1.0_f64;
    let mut peak = nav;
    let mut max_drawdown = 0.0;
    for &daily_return in returns {
        nav *= 1.0 + daily_return;
        peak = peak.max(nav);
        let drawdown = nav / peak - 1.0;
        if drawdown.is_nan() || drawdown < max_drawdown {
            max_drawdown = drawdown;
        }
    }

    let mean = numpy_sum(returns, |value| value) / sessions as f64;
    let squared_deviations = numpy_sum(returns, |value| {
        let deviation = value - mean;
        deviation * deviation
    });
    let annual_volatility =
        (squared_deviations / (sessions - 1) as f64).sqrt() * SESSIONS_PER_YEAR.sqrt();

    Ok(Metrics {
        annual_return: nav.powf(SESSIONS_PER_YEAR / sessions as f64) - 1.0,
        annual_volatility,
        max_drawdown,
        sharpe: (annual_volatility > 1e-14).then(|| mean * SESSIONS_PER_YEAR / annual_volatility),
        total_return: nav - 1.0,
        sessions,
    })
}

/// NumPy float64 reduction with the default ufunc buffer. Applying the
/// transform at each leaf preserves the order of the variance reduction.
pub(crate) fn numpy_sum(values: &[f64], transform: impl Fn(f64) -> f64 + Copy) -> f64 {
    const NUMPY_BUFFER: usize = 8192;
    values
        .chunks(NUMPY_BUFFER)
        .fold(0.0, |sum, chunk| sum + pairwise_sum(chunk, transform))
}

fn pairwise_sum(values: &[f64], transform: impl Fn(f64) -> f64 + Copy) -> f64 {
    const SUM_BLOCK: usize = 128;
    const LANES: usize = 8;

    if values.len() < LANES {
        return values
            .iter()
            .fold(-0.0, |sum, &value| sum + transform(value));
    }
    if values.len() <= SUM_BLOCK {
        let mut lanes: [f64; LANES] = std::array::from_fn(|i| transform(values[i]));
        let mut chunks = values[LANES..].chunks_exact(LANES);
        for chunk in &mut chunks {
            for (lane, &value) in lanes.iter_mut().zip(chunk) {
                *lane += transform(value);
            }
        }
        let [a, b, c, d, e, f, g, h] = lanes;
        let total = ((a + b) + (c + d)) + ((e + f) + (g + h));
        return chunks
            .remainder()
            .iter()
            .fold(total, |sum, &value| sum + transform(value));
    }

    let middle = (values.len() / 2) / LANES * LANES;
    let (left, right) = values.split_at(middle);
    pairwise_sum(left, transform) + pairwise_sum(right, transform)
}

/// Holm's step-down adjusted p values in the original hypothesis order.
pub fn holm(pvalues: &[f64]) -> Result<Vec<f64>, MetricsError> {
    if pvalues.iter().any(|p| !(0.0..=1.0).contains(p)) {
        return Err(MetricsError::InvalidPValues);
    }
    let mut order: Vec<_> = (0..pvalues.len()).collect();
    order.sort_unstable_by(|&a, &b| pvalues[a].total_cmp(&pvalues[b]));
    let mut result = vec![0.0; pvalues.len()];
    let mut maximum = 0.0;
    for (rank, index) in order.into_iter().enumerate() {
        let adjusted = pvalues[index] * (pvalues.len() - rank) as f64;
        if adjusted >= maximum {
            maximum = adjusted;
        }
        result[index] = maximum.min(1.0);
    }
    Ok(result)
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct PairedMetrics {
    pub candidate: Metrics,
    pub control: Metrics,
    pub annual_return_gap: f64,
    pub volatility_increment: f64,
    pub drawdown_increment: f64,
}

/// `session_returns` checks the actual ledger against the frozen session list.
pub fn session_returns<'a, D: PartialEq>(
    actual_sessions: &[D],
    expected_sessions: &[D],
    returns: &'a [f64],
) -> Result<&'a [f64], MetricsError> {
    if actual_sessions != expected_sessions || actual_sessions.len() != returns.len() {
        return Err(MetricsError::InvalidSessionCoverage);
    }
    Ok(returns)
}

/// `quant_research.core.evaluation.paired_metrics` compares matching indexes in
/// their supplied order. A positive drawdown increment denotes a deeper drawdown.
pub fn paired_metrics<D: PartialEq>(
    candidate_sessions: &[D],
    candidate_returns: &[f64],
    control_sessions: &[D],
    control_returns: &[f64],
) -> Result<PairedMetrics, MetricsError> {
    if candidate_sessions != control_sessions
        || candidate_sessions.len() != candidate_returns.len()
        || control_sessions.len() != control_returns.len()
    {
        return Err(MetricsError::UnmatchedAccountCalendars);
    }
    let candidate = metrics(candidate_returns)?;
    let control = metrics(control_returns)?;
    Ok(PairedMetrics {
        annual_return_gap: candidate.annual_return - control.annual_return,
        volatility_increment: candidate.annual_volatility - control.annual_volatility,
        drawdown_increment: candidate.max_drawdown.abs() - control.max_drawdown.abs(),
        candidate,
        control,
    })
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct StressRisk {
    pub annual_return: f64,
    pub annual_volatility: f64,
    pub max_drawdown: f64,
    pub total_return: f64,
    pub sessions: usize,
}

/// `stress_native.risk` requires a sorted, unique calendar and finite outputs.
/// `sessions` contains dates after the ledger adapter parses the date column.
pub fn stress_risk<D: Ord>(sessions: &[D], returns: &[f64]) -> Result<StressRisk, MetricsError> {
    if sessions.is_empty()
        || sessions.len() != returns.len()
        || sessions.windows(2).any(|pair| pair[0] >= pair[1])
    {
        return Err(MetricsError::InvalidStressCalendar);
    }
    let evaluation = metrics(returns)?;
    let Metrics {
        annual_return,
        annual_volatility,
        max_drawdown,
        total_return,
        sessions,
        ..
    } = evaluation;
    if [annual_return, annual_volatility, max_drawdown, total_return]
        .iter()
        .any(|value| !value.is_finite())
    {
        return Err(MetricsError::NonFiniteStressMetrics);
    }
    Ok(StressRisk {
        annual_return,
        annual_volatility,
        max_drawdown,
        total_return,
        sessions,
    })
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct StressGaps {
    pub annual_return: f64,
    pub annual_volatility: f64,
    pub max_drawdown: f64,
}

/// `stress_native.gaps` subtracts the normal scenario from the stressed one
/// after the caller verifies equal calendars. Positive drawdown is less deep.
pub fn stress_gaps(stressed: &StressRisk, normal: &StressRisk) -> StressGaps {
    StressGaps {
        annual_return: stressed.annual_return - normal.annual_return,
        annual_volatility: stressed.annual_volatility - normal.annual_volatility,
        max_drawdown: stressed.max_drawdown - normal.max_drawdown,
    }
}

#[derive(Clone, Debug, PartialEq)]
pub enum AdverseWindow<D> {
    Available {
        sessions: usize,
        start: D,
        end: D,
        total_return: f64,
    },
    Unavailable {
        reason: &'static str,
    },
}

/// The default 20-session advisory window in `stress_native.adverse_window`.
/// As in the Python service, the caller checks `stress_risk` before reporting
/// the diagnostic. The date slice uses the same rows and order as the returns.
pub fn adverse_window<D: Clone>(
    sessions: &[D],
    returns: &[f64],
) -> Result<AdverseWindow<D>, MetricsError> {
    if sessions.len() != returns.len() {
        return Err(MetricsError::InvalidStressCalendar);
    }
    if returns.len() < STRESS_WINDOW_SESSIONS {
        return Ok(AdverseWindow::Unavailable {
            reason: "fewer than 20 account sessions",
        });
    }

    let log_returns: Vec<_> = returns.iter().map(|r| r.ln_1p()).collect();
    let mut worst = f64::INFINITY;
    let mut start = 0;
    for (index, values) in log_returns.windows(STRESS_WINDOW_SESSIONS).enumerate() {
        let sum = adverse_window_sum(values);
        if sum.is_nan() || sum < worst {
            start = index;
            worst = sum;
            if worst.is_nan() {
                break;
            }
        }
    }
    Ok(AdverseWindow::Available {
        sessions: STRESS_WINDOW_SESSIONS,
        start: sessions[start].clone(),
        end: sessions[start + STRESS_WINDOW_SESSIONS - 1].clone(),
        total_return: worst.exp_m1(),
    })
}

/// The frozen NumPy/OpenBLAS Haswell dot product with a 20-element ones kernel
/// reduces the first 16 positions as a block and adds the final four in order.
fn adverse_window_sum(values: &[f64]) -> f64 {
    let [a, b, c, d] =
        [0, 4, 8, 12].map(|i| (values[i] + values[i + 2], values[i + 1] + values[i + 3]));
    let even = (a.0 + b.0) + (c.0 + d.0);
    let odd = (a.1 + b.1) + (c.1 + d.1);
    values[16..]
        .iter()
        .fold(even + odd, |sum, value| sum + value)
        + 0.0
}
