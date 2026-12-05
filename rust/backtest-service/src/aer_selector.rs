//! Frozen AER historical duration and style selectors.
//!
//! These are signal components only. The caller must verify source bytes,
//! the 63-session information window and observed flags, and must still apply
//! the original covariance ceiling and account execution rules.
use crate::{aer_blas::{AerBlas, RiskLayout}, metrics};
use std::collections::{BTreeMap, BTreeSet};

const DURATION_OBSERVED: &[&str] = &[
    "159919.SZ", "510300.SH", "510880.SH", "511010.SH", "511260.SH", "512480.SH",
    "512880.SH", "512800.SH", "512660.SH", "159928.SZ", "512170.SH",
];
const STYLE_OBSERVED: &[&str] = &[
    "159919.SZ", "518880.SH", "511260.SH", "511010.SH", "515210.SH", "515220.SH",
    "510880.SH", "159915.SZ", "159920.SZ",
];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Bond { FiveYear, TenYear }

impl Bond {
    pub fn symbol(self) -> &'static str {
        match self { Self::FiveYear => "511010.SH", Self::TenYear => "511260.SH" }
    }
}

#[derive(Debug, PartialEq)]
pub struct Duration {
    pub selected: Bond,
    pub matched: Bond,
    pub five_drawdown: f64,
    pub ten_drawdown: f64,
    pub cost_hurdle: f64,
    pub switch: bool,
}

fn history(values: &[f64]) -> Result<(), &'static str> {
    if values.len() != 63 || values.iter().any(|v| !v.is_finite()) {
        Err("aer_invalid_risk_history")
    } else { Ok(()) }
}

fn drawdown(values: &[f64]) -> f64 {
    let mut wealth = 1.0_f64;
    let mut maximum = f64::NEG_INFINITY;
    for value in values {
        wealth *= 1.0 + value;
        maximum = maximum.max(wealth);
    }
    wealth / maximum.max(1.0) - 1.0
}

/// Bond selection starts from the caller's current bond. The switch test is
/// strictly greater than the original cost hurdle, including a zero gross.
pub fn duration(five: &[f64], ten: &[f64], gross: f64, current: Bond) -> Result<Duration, &'static str> {
    history(five)?;
    history(ten)?;
    if !gross.is_finite() || gross < 0.0 { return Err("aer_invalid_base_gross"); }
    let five_drawdown = drawdown(five);
    let ten_drawdown = drawdown(ten);
    let matched = if ten_drawdown < five_drawdown { Bond::FiveYear } else { Bond::TenYear };
    let (other, improvement) = match current {
        Bond::TenYear => (Bond::FiveYear, five_drawdown - ten_drawdown),
        Bond::FiveYear => (Bond::TenYear, ten_drawdown - five_drawdown),
    };
    let cost_hurdle = if gross > 0.0 { 2.0 * (0.0017 + 0.0003_f64.max(5.0 / (50_000.0 * gross))) }
                      else { f64::INFINITY };
    let switch = improvement > cost_hurdle;
    Ok(Duration { selected: if switch { other } else { current }, matched,
        five_drawdown, ten_drawdown, cost_hurdle, switch })
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Style { Growth, Dividend }

impl Style {
    pub fn symbol(self) -> &'static str {
        match self { Self::Growth => "159915.SZ", Self::Dividend => "510880.SH" }
    }
}

#[derive(Debug, PartialEq)]
pub struct StyleSelection {
    pub selected: Style,
    pub growth_volatility: f64,
    pub dividend_volatility: f64,
}

fn sample_std(values: &[f64]) -> f64 {
    let mean = metrics::numpy_sum(values, |x| x) / values.len() as f64;
    let variance = metrics::numpy_sum(values, |x| { let d = x - mean; d * d }) / (values.len() - 1) as f64;
    variance.sqrt()
}

/// The original style selector uses the final 20 of a verified 63-session
/// window and chooses growth on an exact volatility tie.
pub fn style(growth: &[f64], dividend: &[f64]) -> Result<StyleSelection, &'static str> {
    history(growth)?;
    history(dividend)?;
    let growth_volatility = sample_std(&growth[43..]);
    let dividend_volatility = sample_std(&dividend[43..]);
    Ok(StyleSelection {
        selected: if growth_volatility <= dividend_volatility { Style::Growth } else { Style::Dividend },
        growth_volatility, dividend_volatility,
    })
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Rule { Duration, Style }

#[derive(Debug, PartialEq)]
pub struct Allocation {
    pub ready: bool,
    pub selected_bond: Bond,
    pub base_gross: f64,
    pub base_variance: Option<f64>,
    pub targets: BTreeMap<&'static str, Vec<f64>>,
    pub style_selection: Option<StyleSelection>,
    pub details: BTreeMap<&'static str, AllocationDetail>,
}

#[derive(Debug, PartialEq)]
pub struct AllocationDetail {
    pub scale: f64,
    pub variance: f64,
    pub gross: f64,
    pub raw: String,
}

/// One formation's frozen 63-session risk window. The caller must enforce the
/// information clock and provide observations for all required source codes.
/// This component is experimental until its targets match the signed, installed
/// AER plans; no account or runner is registered here. The layout must describe
/// the original pandas risk window, since NumPy's mean reduction depends on it.
pub fn allocate(blas: &AerBlas, layout: RiskLayout, rule: Rule, codes: &[String], base: &[f64], returns: &[Vec<f64>],
    observed: &BTreeMap<String, Vec<bool>>, current: Bond) -> Result<Allocation, &'static str> {
    if codes.is_empty() || codes.len() != base.len() || codes.iter().any(|c| c.is_empty())
        || codes.iter().collect::<BTreeSet<_>>().len() != codes.len()
        || base.iter().any(|v| !v.is_finite() || *v < 0.0) {
        return Err("aer_invalid_allocation_input");
    }
    let gross = metrics::numpy_sum(base, |x| x);
    if !gross.is_finite() || gross > 1.0 + 1e-12 { return Err("aer_invalid_base_gross"); }
    let roles: &[&str] = match rule {
        Rule::Duration => &["information", "matched", "fixed_five_year", "fixed_ten_year"],
        Rule::Style => &["information", "matched", "fixed_dividend"],
    };
    let required = match rule { Rule::Duration => DURATION_OBSERVED, Rule::Style => STYLE_OBSERVED };
    let mut needed = required.iter().map(|s| (*s).to_owned()).collect::<BTreeSet<_>>();
    for (code, weight) in codes.iter().zip(base) { if *weight > 0.0 { needed.insert(code.clone()); } }
    let ready = returns.len() == 63 && returns.iter().all(|row| row.len() == codes.len() && row.iter().all(|v| v.is_finite()))
        && needed.iter().all(|code| observed.get(code).is_some_and(|v| v.len() == 63 && v.iter().all(|x| *x)));
    if !ready {
        return Ok(Allocation { ready:false, selected_bond:current, base_gross:gross, base_variance:None,
            targets:roles.iter().map(|role| (*role, base.to_vec())).collect(),
            style_selection:None, details:BTreeMap::new() });
    }
    let index = |symbol: &str| codes.iter().position(|code| code == symbol).ok_or("aer_missing_selector_symbol");
    let column = |i: usize| returns.iter().map(|row| row[i]).collect::<Vec<_>>();
    let mut current_bond = current;
    let mut style_selection = None;
    let allocations: Vec<(&str, Vec<(&str, f64)>)> = match rule {
        Rule::Duration => {
            let choice = duration(&column(index(Bond::FiveYear.symbol())?), &column(index(Bond::TenYear.symbol())?), gross, current)?;
            current_bond = choice.selected;
            vec![("information", vec![(choice.selected.symbol(),1.0)]), ("matched", vec![(choice.matched.symbol(),1.0)]),
                ("fixed_five_year",vec![(Bond::FiveYear.symbol(),1.0)]), ("fixed_ten_year",vec![(Bond::TenYear.symbol(),1.0)])]
        }
        Rule::Style => {
            let choice = style(&column(index(Style::Growth.symbol())?), &column(index(Style::Dividend.symbol())?))?;
            let selected = choice.selected;
            style_selection = Some(choice);
            vec![("information",vec![(selected.symbol(),1.0)]),
                ("matched",vec![(Style::Growth.symbol(),0.5),(Style::Dividend.symbol(),0.5)]),
                ("fixed_dividend",vec![(Style::Dividend.symbol(),1.0)])]
        }
    };
    // The frozen source uses pandas/NumPy covariance and native BLAS.
    let width = codes.len();
    let covariance = blas.covariance(returns, layout)?;
    let ceiling = blas.quadratic(&covariance, base)?.max(0.0);
    if !ceiling.is_finite() { return Err("aer_invalid_covariance"); }
    let mut targets = BTreeMap::new();
    let mut details = BTreeMap::new();
    for (role, raw) in allocations {
        let mut weights = vec![0.0; width];
        let raw_text = format!("{{{}}}",raw.iter().map(|(code,fraction)| format!("'{code}': {fraction:.1}"))
            .collect::<Vec<_>>().join(", "));
        for (code, fraction) in raw { weights[index(code)?] = gross * fraction; }
        let risk = blas.quadratic(&covariance, &weights)?.max(0.0);
        if !risk.is_finite() { return Err("aer_invalid_covariance"); }
        let scale = if risk > 1e-28 { (ceiling / risk).sqrt().min(1.0) } else { 0.0 };
        for weight in &mut weights { *weight *= scale; }
        let target_gross = metrics::numpy_sum(&weights, |x| x);
        let final_variance = blas.quadratic(&covariance, &weights)?;
        if weights.iter().any(|v| !v.is_finite() || *v < 0.0)
            || target_gross > gross + 1e-10
            || final_variance > ceiling + 1e-12 { return Err("aer_invalid_allocation"); }
        details.insert(role,AllocationDetail { scale,variance:final_variance,gross:target_gross,raw:raw_text });
        targets.insert(role, weights);
    }
    Ok(Allocation { ready:true, selected_bond:current_bond, base_gross:gross,
        base_variance:Some(ceiling), targets, style_selection, details })
}
