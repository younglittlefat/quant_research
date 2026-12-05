//! AER255 independent core signals on fixed daily source panels.
//!
//! The source adapter must authenticate the actual Base and point-in-time
//! returns, observation and eligibility panels before calling this module.
use crate::{aer_blas::{AerBlas, RiskLayout}, metrics};
use serde::Deserialize;
use std::collections::BTreeMap;

const TEN: &str = "511260.SH";
const GOLD: &str = "518880.SH";
const EQUITY: &str = "510300.SH";
const LEADERS: &[&str] = &["510300.SH", "510500.SH", "510880.SH"];
const BASE_EQUITY: &[&str] = &[
    "510050.SH", "510180.SH", "510300.SH", "510500.SH", "510880.SH", "510900.SH", "159915.SZ",
    "159920.SZ", "512000.SH", "512010.SH", "512100.SH", "512880.SH", "513100.SH", "513500.SH",
    "515000.SH", "588000.SH", "512690.SH",
];

#[derive(Deserialize)]
pub struct Panels {
    pub codes: Vec<String>,
    pub dates: Vec<String>,
    pub returns: Vec<Vec<Option<f64>>>,
    pub observed: Vec<Vec<bool>>,
    pub eligible: Vec<Vec<bool>>,
    pub base: Vec<Vec<f64>>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Policy { Model, Trend, Leadership, WeakMarket, RiskShare, IndependentCore }

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Role { Information, ConstantAttack, Core }

pub struct Formation {
    pub targets: Vec<(String, Vec<f64>)>,
    pub decisions: Vec<String>,
}

impl Policy {
    fn lookback(self) -> usize {
        match self { Self::Trend | Self::Leadership | Self::WeakMarket => 126, _ => 63 }
    }
    fn source_codes(self) -> &'static [&'static str] {
        match self {
            Self::Leadership => &[TEN, GOLD, "510300.SH", "510500.SH", "510880.SH"],
            Self::IndependentCore => &[TEN, GOLD],
            _ => &[TEN, GOLD, EQUITY],
        }
    }
}

fn indices(codes: &[String]) -> Result<BTreeMap<&str, usize>, &'static str> {
    let mut map = BTreeMap::new();
    for (index, code) in codes.iter().enumerate() {
        if code.is_empty() || map.insert(code.as_str(), index).is_some() { return Err("aer_core_codes"); }
    }
    Ok(map)
}

fn source_ready(input: &Panels, end: usize, selected: &[usize], length: usize) -> bool {
    if end + 1 < length { return false; }
    let start = end + 1 - length;
    selected.iter().all(|&column| input.eligible[end][column] && (start..=end).all(|row|
        input.observed[row][column] && input.returns[row][column].is_some_and(|v| v.is_finite() && v > -1.0)))
}

fn risk_rows(input: &Panels, end: usize, selected: &[usize]) -> Vec<Vec<f64>> {
    (end + 1 - 63..=end).map(|i| selected.iter().map(|&j| input.returns[i][j].unwrap()).collect()).collect()
}

fn momentum(input: &Panels, end: usize, code: usize, count: usize) -> f64 {
    let values = (end + 1 - count..=end).map(|i| input.returns[i][code].unwrap()).collect::<Vec<_>>();
    metrics::numpy_sum(&values, |v| v.ln_1p()).exp_m1()
}

fn allocation(width: usize, ten: usize, gold: usize, fraction: f64, attacks: &[(usize,f64)]) -> Vec<f64> {
    let mut result = vec![0.0; width];
    result[ten] = (1.0 - fraction) * 0.9;
    result[gold] = (1.0 - fraction) * 0.1;
    for (index, weight) in attacks { result[*index] += fraction * weight; }
    result
}

/// Return one independently formed target vector per session in the window.
/// The Base and full pre-window history are supplied separately from the output.
pub fn form(input: &Panels, policy: Policy, role: Role, start: &str, end: &str,
    blas: &AerBlas) -> Result<Formation, &'static str> {
    if (policy == Policy::IndependentCore) != (role == Role::Core) { return Err("aer_core_role"); }
    let width = input.codes.len();
    let count = input.dates.len();
    if width == 0 || count == 0 || input.returns.len() != count || input.observed.len() != count
        || input.eligible.len() != count || input.base.len() != count || start > end
        || input.dates.windows(2).any(|v| v[0] >= v[1]) || input.dates.iter().any(|d|
            chrono::NaiveDate::parse_from_str(d,"%Y-%m-%d").is_err())
        || (0..count).any(|i| input.returns[i].len()!=width || input.observed[i].len()!=width
            || input.eligible[i].len()!=width || input.base[i].len()!=width
            || input.base[i].iter().any(|v| !v.is_finite() || *v < 0.0)
            || metrics::numpy_sum(&input.base[i], |v| v) > 1.0 + 1e-10) {
        return Err("aer_core_panels");
    }
    let lookup = indices(&input.codes)?;
    let lookup_code = |code: &str| lookup.get(code).copied().ok_or("aer_core_missing_code");
    let ten = lookup_code(TEN)?;
    let gold = lookup_code(GOLD)?;
    let equity = if policy == Policy::IndependentCore { None } else { Some(lookup_code(EQUITY)?) };
    let required = policy.source_codes().iter().map(|c| lookup_code(c)).collect::<Result<Vec<_>,_>>()?;
    let base_equity = if policy == Policy::Model {
        BASE_EQUITY.iter().map(|c| lookup_code(c)).collect::<Result<Vec<_>,_>>()?
    } else { Vec::new() };
    let leaders = if policy == Policy::Leadership {
        LEADERS.iter().map(|c| lookup_code(c)).collect::<Result<Vec<_>,_>>()?
    } else { Vec::new() };
    let mut origin = None;
    let mut raw: Option<Vec<f64>> = None;
    let mut output = Vec::new();
    let mut decisions = Vec::new();
    let mut previous = vec![0.0; width];
    for (position, index) in input.dates.iter().enumerate().filter(|(_, date)| date.as_str() >= start && date.as_str() <= end).map(|(i,_)| i).enumerate() {
        let ready = source_ready(input,index,&required,policy.lookback());
        let scheduled = origin.is_some_and(|first| (position-first) % 20 == 0);
        let refresh = raw.is_none() || scheduled;
        let mut proposed = raw.clone();
        if ready && refresh {
            let mut fraction = 0.0;
            let mut attacks:Vec<(usize,f64)> = Vec::new();
            match policy {
                Policy::Model => {
                    let values = base_equity.iter().map(|&j|input.base[index][j]).collect::<Vec<_>>();
                    if metrics::numpy_sum(&values, |v| v) > 1e-12 { fraction = 0.2; }
                    attacks.push((equity.unwrap(),1.0));
                }
                Policy::Trend => {
                    let j = equity.unwrap();
                    if momentum(input,index,j,126) > 0.0 { fraction = 0.2; }
                    attacks.push((j,1.0));
                }
                Policy::Leadership => {
                    let mut choices = leaders.iter().map(|&j|(j,momentum(input,index,j,126))).collect::<Vec<_>>();
                    choices.sort_by(|(a,av),(b,bv)| bv.total_cmp(av).then_with(||input.codes[*a].cmp(&input.codes[*b])));
                    if choices[0].1 > 0.0 { fraction = 0.2; }
                    attacks.push((choices[0].0,1.0));
                }
                Policy::WeakMarket => {
                    let j = equity.unwrap();
                    if momentum(input,index,j,126) < 0.0 && momentum(input,index,j,20) > 0.0 { fraction = 0.2; }
                    attacks.push((j,1.0));
                }
                Policy::RiskShare => {
                    let selected = [ten,gold,equity.unwrap()];
                    let covariance = blas.covariance(&risk_rows(input,index,&selected),RiskLayout::ColumnContiguous)?;
                    let core = blas.quadratic(&covariance,&[0.9,0.1,0.0])?.max(0.0).sqrt();
                    let stock = covariance[8].max(0.0).sqrt();
                    if core > 1e-14 && stock > 1e-14 { fraction = (core / (core + stock)).min(0.2); }
                    attacks.push((equity.unwrap(),1.0));
                }
                Policy::IndependentCore => {}
            }
            if role == Role::ConstantAttack {
                fraction = 0.2;
                attacks = if policy == Policy::Leadership { leaders.iter().map(|&j|(j,1.0/3.0)).collect() }
                          else { vec![(equity.unwrap(),1.0)] };
            }
            proposed = Some(allocation(width,ten,gold,fraction,&attacks));
        }
        let mut target = vec![0.0; width];
        let mut risk_ready = false;
        if ready {
            let weights = proposed.as_ref().ok_or("aer_core_state")?;
            let active = (0..width).filter(|&j| input.base[index][j] > 0.0 || weights[j] > 0.0).collect::<Vec<_>>();
            if source_ready(input,index,&active,63) {
                risk_ready = true;
                let covariance = blas.covariance(&risk_rows(input,index,&active),RiskLayout::ColumnContiguous)?;
                let b = active.iter().map(|&j|input.base[index][j]).collect::<Vec<_>>();
                let w = active.iter().map(|&j|weights[j]).collect::<Vec<_>>();
                let base_variance = blas.quadratic(&covariance,&b)?.max(0.0);
                let raw_variance = blas.quadratic(&covariance,&w)?.max(0.0);
                let sigma = raw_variance.sqrt();
                let scale = if sigma > 1e-14 { (base_variance.sqrt() / sigma).min(1.0) } else { 0.0 };
                if origin.is_none() { origin = Some(position); }
                for (j,value) in weights.iter().enumerate() { target[j] = value * scale; }
                let scaled = active.iter().map(|&j|target[j]).collect::<Vec<_>>();
                let final_variance = blas.quadratic(&covariance,&scaled)?.max(0.0);
                if target.iter().any(|v| !v.is_finite() || *v < 0.0)
                    || metrics::numpy_sum(&target,|v|v) > 1.0 + 1e-10 || final_variance > base_variance + 1e-12 {
                    return Err("aer_core_risk_limit");
                }
                if refresh { raw = proposed; }
            } else { raw = None; }
        } else { raw = None; }
        let changed = target.iter().zip(&previous).any(|(left,right)| left != right);
        if (risk_ready && refresh) || changed { decisions.push(input.dates[index].clone()); }
        previous.clone_from(&target);
        output.push((input.dates[index].clone(),target));
    }
    if output.is_empty() { return Err("aer_core_window"); }
    Ok(Formation { targets:output, decisions })
}
