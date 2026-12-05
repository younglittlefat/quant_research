//! Narrow dividend-search decisions from an already established PIT panel.
//!
//! These two selectors do not construct the monthly panel or daily return
//! history, and are not by themselves an admitted service runner.
use serde::Deserialize;
use std::collections::{BTreeMap, BTreeSet};

const BASE: &str = "510880.SH";

#[derive(Clone, Debug, Deserialize)]
pub struct Feature {
    pub code: String,
    pub sector: Option<String>,
    pub price: Option<f64>,
    pub yield_ttm: Option<f64>,
    pub stable_yield: Option<f64>,
    pub adv20: Option<f64>,
    pub downside_rms: Option<f64>,
    pub relative_strength: Option<f64>,
}

pub type Target = Vec<(String, f64)>;

fn valid(value: Option<f64>) -> Option<f64> { value.filter(|v| v.is_finite()) }
fn positive(value: Option<f64>) -> Option<f64> { valid(value).filter(|v| *v > 0.0) }

fn sorted<'a>(rows: &[&'a Feature], score: impl Fn(&Feature) -> f64) -> Vec<&'a Feature> {
    let mut scored = rows.iter().map(|r| (*r, score(r))).collect::<Vec<_>>();
    scored.sort_by(|(a, av), (b, bv)| bv.total_cmp(av).then_with(|| a.code.cmp(&b.code)));
    scored.into_iter().map(|(r, _)| r).collect()
}

fn target(rows: &[&Feature]) -> Target {
    let mut sectors = BTreeMap::<&str, usize>::new();
    let mut selected = Vec::new();
    for row in rows {
        let sector = row.sector.as_deref().unwrap();
        let used = sectors.entry(sector).or_default();
        if *used >= 4 { continue; }
        *used += 1;
        selected.push((row.code.clone(), 0.05));
        if selected.len() == 20 { break; }
    }
    if selected.len() < 20 {
        selected.push((BASE.to_owned(), (20 - selected.len()) as f64 / 20.0));
    }
    selected
}

// Twice the mean rank preserves ties without introducing percentile rounding.
fn mean_ranks(rows: &[&Feature], value: impl Fn(&Feature) -> f64) -> BTreeMap<String, usize> {
    let mut values = rows.iter().map(|r| (*r, value(r))).collect::<Vec<_>>();
    values.sort_by(|(a, av), (b, bv)| av.total_cmp(bv).then_with(|| a.code.cmp(&b.code)));
    let mut ranks = BTreeMap::new();
    let mut start = 0;
    while start < values.len() {
        let mut end = start + 1;
        while end < values.len() && values[end].1 == values[start].1 { end += 1; }
        let rank = 2 * start + (end - start) + 1;
        for (row, _) in &values[start..end] { ranks.insert(row.code.clone(), rank); }
        start = end;
    }
    ranks
}

/// Form DSS01 and DSS04 and their matched controls from a fixed PIT panel.
pub fn select(rows: &[Feature]) -> Result<BTreeMap<&'static str, Target>, &'static str> {
    let mut codes = BTreeSet::new();
    if rows.iter().any(|r| r.code.is_empty() || r.code == BASE || !codes.insert(r.code.as_str())) {
        return Err("invalid_dividend_search_panel");
    }
    let common = rows.iter().filter(|r| positive(r.price).is_some() && positive(r.yield_ttm).is_some()
        && r.sector.as_deref().is_some_and(|s| !s.is_empty() && s != "未知")
        && valid(r.adv20).is_some_and(|v| v >= 5_000_000.0)).collect::<Vec<_>>();
    let downside = common.iter().copied().filter(|r| positive(r.stable_yield).is_some()
        && valid(r.downside_rms).is_some_and(|v| v >= 0.0)).collect::<Vec<_>>();
    let income = |r: &Feature| r.stable_yield.unwrap().min(r.yield_ttm.unwrap());
    let by_risk = sorted(&downside, |r| income(r) / r.downside_rms.unwrap().max(0.005));
    let risk_control = sorted(&downside, income);
    let relative = common.iter().copied().filter(|r| valid(r.relative_strength).is_some()).collect::<Vec<_>>();
    let yield_ranks = mean_ranks(&relative, |r| r.yield_ttm.unwrap());
    let strength_ranks = mean_ranks(&relative, |r| r.relative_strength.unwrap());
    let by_strength = sorted(&relative, |r| (yield_ranks[&r.code] + strength_ranks[&r.code]) as f64);
    let strength_control = sorted(&relative, |r| r.yield_ttm.unwrap());
    Ok(BTreeMap::from([
        ("DSS01", target(&by_risk)), ("control_DSS01", target(&risk_control)),
        ("DSS04", target(&by_strength)), ("control_DSS04", target(&strength_control)),
    ]))
}
