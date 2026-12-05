//! The frozen TREND62 and deployed Base volatility expressions.
//!
//! Both consume already-projected observed adjusted closes from one physical
//! 500-calendar-day window. They must not share a cached result: `.06` and
//! `1 - .94` are different binary floating-point numbers.

#[derive(Clone, Copy, Debug)]
pub enum VolatilityPolicy { Trend62Candidate, DeployedBase }

/// The caller supplies only admitted, point-in-time observed closes. None
/// denotes no price change, while the historical minimum is used when one
/// change leaves the unbiased estimate undefined or the estimate is tiny.
pub fn volatility(close: &[f64], policy: VolatilityPolicy) -> Result<Option<f64>, &'static str> {
    if close.iter().any(|p| !p.is_finite() || *p <= 0.0) {
        return Err("invalid_trend_adjusted_closes");
    }
    if close.len() < 2 { return Ok(None); }
    let changes: Vec<_> = close.windows(2).map(|p| p[1] / p[0] - 1.0).collect();
    if changes.iter().any(|v| !v.is_finite()) { return Err("invalid_trend_returns"); }
    if changes.len() < 2 { return Ok(Some(0.0001)); }
    let declared_alpha = match policy {
        VolatilityPolicy::Trend62Candidate => 0.06,
        VolatilityPolicy::DeployedBase => 1.0 - 0.94,
    };
    // pandas converts alpha to center-of-mass, then reconstructs it in ewmcov.
    let center = (1.0 - declared_alpha) / declared_alpha;
    let alpha = 1.0 / (1.0 + center);
    let factor = 1.0 - alpha;
    let mut mean = changes[0];
    let mut cov = 0.0;
    let mut sum_weights = 1.0;
    let mut sum_squared_weights = 1.0;
    let mut old_weight = 1.0;
    for &change in &changes[1..] {
        sum_weights *= factor;
        sum_squared_weights *= factor * factor;
        old_weight *= factor;
        let old_mean = mean;
        if mean != change {
            mean = (old_weight * old_mean + alpha * change) / (old_weight + alpha);
        }
        let diff_old = old_mean - mean;
        let diff_new = change - mean;
        cov = (old_weight * (cov + diff_old * diff_old) + alpha * (diff_new * diff_new))
            / (old_weight + alpha);
        sum_weights += alpha;
        sum_squared_weights += alpha * alpha;
        old_weight += alpha;
        sum_weights /= old_weight;
        sum_squared_weights /= old_weight * old_weight;
        old_weight = 1.0;
    }
    let numerator = sum_weights * sum_weights;
    let denominator = numerator - sum_squared_weights;
    let sigma = if denominator > 0.0 { ((numerator / denominator) * cov).sqrt() } else { f64::NAN };
    Ok(Some(if !sigma.is_finite() || sigma < 0.0001 { 0.0001 } else { sigma }))
}
