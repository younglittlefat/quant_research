//! Frozen TREND62/deployed risk-adjusted momentum from observed closes.
//!
//! Closes must already be restricted to the admitted 500-calendar-day market
//! window. This function does not establish the information cutoff itself.

use crate::trend_signal_rolling::numpy_sum;

/// Return the original score, or None when no horizon has enough variable data.
pub fn score(close: &[f64]) -> Result<Option<f64>, &'static str> {
    if close.iter().any(|p| !p.is_finite() || *p <= 0.0) {
        return Err("invalid_trend_momentum_closes");
    }
    let mut result = 0.0;
    let mut valid = 0usize;
    // Python sorts the keys `120d`, `20d`, `60d` lexicographically.
    for (period, weight) in [(120usize, 0.3), (20, 0.3), (60, 0.4)] {
        if close.len() < period + 1 { continue; }
        let horizon_return = close[close.len()-1] / close[close.len()-period-1] - 1.0;
        let tail = &close[close.len()-period..];
        let log_returns: Vec<_> = tail.windows(2).map(|p| (p[1] / p[0]).ln()).collect();
        if log_returns.iter().any(|v| !v.is_finite()) {
            return Err("invalid_trend_momentum_return");
        }
        let mean = numpy_sum(&log_returns) / log_returns.len() as f64;
        let squares: Vec<_> = log_returns.iter().map(|v| {
            let delta = mean - v;
            delta * delta
        }).collect();
        let std = (numpy_sum(&squares) / (log_returns.len() - 1) as f64).sqrt();
        let volatility = std * (252.0_f64).sqrt();
        if volatility < 1e-8 { continue; }
        result += weight * (horizon_return / volatility);
        valid += 1;
    }
    if !result.is_finite() { return Err("invalid_trend_momentum_score"); }
    Ok((valid > 0).then_some(result))
}

/// Assign unique scores the frozen descending ranks. Equal-scored inputs are
/// rejected until the historical pandas quicksort tie order is reproduced.
pub fn ranks(close: &[Vec<f64>]) -> Result<Vec<Option<(f64, usize)>>, &'static str> {
    if close.is_empty() || close.len() > 20 { return Err("invalid_trend_momentum_pool"); }
    let values = close.iter().map(|prices| score(prices)).collect::<Result<Vec<_>, _>>()?;
    let positions = rank_values(&values)?;
    Ok(values.into_iter().zip(positions).map(|(value, rank)| value.zip(rank)).collect())
}

/// Rank previously computed scores without changing the frozen summation order.
pub fn rank_values(values: &[Option<f64>]) -> Result<Vec<Option<usize>>, &'static str> {
    if values.is_empty() || values.len() > 20 { return Err("invalid_trend_momentum_pool"); }
    let mut scored = Vec::new();
    for (i, value) in values.iter().copied().enumerate() {
        if let Some(value) = value {
            if !value.is_finite() { return Err("invalid_trend_momentum_score"); }
            scored.push((i, value));
        }
    }
    scored.sort_by(|a, b| b.1.total_cmp(&a.1));
    if scored.windows(2).any(|w| w[0].1 == w[1].1) {
        return Err("unsupported_trend_momentum_rank_tie");
    }
    let mut out = vec![None; values.len()];
    for (rank, (i, _)) in scored.into_iter().enumerate() {
        out[i] = Some(rank+1);
    }
    Ok(out)
}
