//! TREND62's component-state allocation, after point-in-time market preparation.
//!
//! This module does not read market data, derive component states, or certify a
//! provider. A caller must independently establish that every supplied fact is
//! available at the formation close. This intermediate computation is not a
//! complete native signal implementation or an admitted service runner.
//!
//! Reference: frozen `quant_research_signals/trend.py`, SHA-256
//! 73d3225e1b7137591b3adf99ff006f155778e8ced2068b31ee18e4c73572142b.

use std::collections::{BTreeMap, BTreeSet};
use crate::trend_signal_rolling::numpy_sum;

#[derive(Clone, Debug)]
pub struct Asset {
    /// Symbol in the original fixed-pool order; ties in this policy use that order.
    pub symbol: String,
    pub score: Option<f64>,
    pub cluster: Option<i32>,
    /// EWMA standard deviation. None means there is no usable volatility yet.
    pub sigma: Option<f64>,
    /// Persistent intended positions for MACD, Supertrend, Aroon. None is unknown.
    pub intent: [Option<bool>; 3],
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Role {
    ConsensusTransfer,
    SimpleTransfer,
    DirectParent,
    StateParent,
    Cash,
}

#[derive(Clone, Debug)]
pub struct Formation {
    pub parent: Vec<f64>,
    pub target: Vec<f64>,
    pub all_ready: Vec<bool>,
    pub all_long: Vec<bool>,
    pub mixed: Vec<bool>,
    pub support: Vec<Option<f64>>,
}

type SignalResult<T> = std::result::Result<T, &'static str>;
const COMPONENT_FACTORS: [f64; 3] = [0.56, 0.24, 0.20];

fn validate(assets: &[Asset]) -> SignalResult<()> {
    if assets.len() != 20 {
        return Err("trend62_expected_frozen_twenty_asset_pool");
    }
    let mut names = BTreeSet::new();
    for asset in assets {
        if asset.symbol.is_empty()
            || !names.insert(asset.symbol.as_str())
            || asset.score.is_some_and(|x| !x.is_finite())
            || asset.sigma.is_some_and(|x| !x.is_finite() || x < 0.0001)
            || asset.cluster.is_some_and(|x| x < 0)
        {
            return Err("invalid_trend62_market_fact");
        }
    }
    Ok(())
}

// `_component_members`: -1/unclustered assets do not compete with one another.
fn members(order: &[usize], assets: &[Asset]) -> Vec<usize> {
    let mut selected = Vec::new();
    let mut counts = BTreeMap::<i32, usize>::new();
    for &index in order {
        if selected.len() >= 20 {
            break;
        }
        if let Some(group) = assets[index].cluster {
            let count = counts.entry(group).or_default();
            if *count >= 2 {
                continue;
            }
            *count += 1;
        }
        selected.push(index);
    }
    selected
}

fn limits(weights: &[f64], assets: &[Asset]) -> Vec<f64> {
    let mut order: Vec<_> = (0..weights.len()).filter(|&i| weights[i] > 0.0).collect();
    order.sort_by(|&a, &b| weights[b].total_cmp(&weights[a]).then(a.cmp(&b)));
    let mut result = vec![0.0; weights.len()];
    for i in members(&order, assets) {
        result[i] = weights[i].min(0.15);
    }
    let groups: BTreeSet<_> = assets.iter().filter_map(|a| a.cluster).collect();
    for group in groups {
        let index: Vec<_> = (0..assets.len())
            .filter(|&i| assets[i].cluster == Some(group))
            .collect();
        let total = numpy_sum(&index.iter().map(|&i| result[i]).collect::<Vec<_>>());
        if total > 0.30 {
            let factor = 0.30 / total;
            for i in index {
                result[i] *= factor;
            }
        }
    }
    let total = numpy_sum(&result);
    if total > 0.95 {
        let factor = 0.95 / total;
        for value in &mut result {
            *value *= factor;
        }
    }
    result
}

/// Form one close's TREND62 target from frozen component facts, without using
/// any account fills or pre-existing Base targets as a signal.
pub fn form(assets: &[Asset], role: Role) -> SignalResult<Formation> {
    validate(assets)?;
    let mut ranked: Vec<_> = (0..assets.len()).filter(|&i| assets[i].score.is_some()).collect();
    ranked.sort_by(|&a, &b| {
        assets[b].score.unwrap().total_cmp(&assets[a].score.unwrap()).then(a.cmp(&b))
    });
    ranked.truncate(10);

    let mut sleeves = vec![vec![0.0; assets.len()]; 3];
    for component in 0..3 {
        let eligible: Vec<_> = ranked
            .iter()
            .copied()
            .filter(|&i| assets[i].intent[component] == Some(true) && assets[i].sigma.is_some())
            .collect();
        let selected = members(&eligible, assets);
        if !selected.is_empty() {
            let inverse: Vec<_> = selected.iter().map(|&i| 1.0 / assets[i].sigma.unwrap()).collect();
            let total = numpy_sum(&inverse);
            for (&i, &v) in selected.iter().zip(&inverse) {
                sleeves[component][i] = v / total;
            }
        }
        sleeves[component] = limits(&sleeves[component], assets);
    }

    let mut blended = vec![0.0; assets.len()];
    for i in 0..assets.len() {
        // NumPy's three-term dot product starts with the first multiplication.
        blended[i] = COMPONENT_FACTORS[0] * sleeves[0][i]
            + COMPONENT_FACTORS[1] * sleeves[1][i]
            + COMPONENT_FACTORS[2] * sleeves[2][i];
    }
    let parent = limits(&blended, assets);
    let mut all_ready = Vec::with_capacity(assets.len());
    let mut all_long = Vec::with_capacity(assets.len());
    let mut mixed = Vec::with_capacity(assets.len());
    let mut support = Vec::with_capacity(assets.len());
    for asset in assets {
        let ready = asset.intent.iter().all(Option::is_some);
        let long = ready && asset.intent.iter().all(|v| *v == Some(true));
        let flat = ready && asset.intent.iter().all(|v| *v == Some(false));
        let p = ready.then(|| {
            COMPONENT_FACTORS[0] * f64::from(asset.intent[0].unwrap() as u8)
                + COMPONENT_FACTORS[1] * f64::from(asset.intent[1].unwrap() as u8)
                + COMPONENT_FACTORS[2] * f64::from(asset.intent[2].unwrap() as u8)
        });
        all_ready.push(ready);
        all_long.push(long);
        mixed.push(ready && !long && !flat);
        support.push(p);
    }
    let mut target: Vec<_> = (0..assets.len())
        .map(|i| parent[i] * if mixed[i] { support[i].unwrap() } else { 1.0 })
        .collect();
    match role {
        Role::Cash => target.fill(0.0),
        Role::StateParent => target.clone_from(&parent),
        Role::DirectParent => {}
        Role::ConsensusTransfer | Role::SimpleTransfer => {
            let released = numpy_sum(
                &(0..assets.len()).map(|i| parent[i] - target[i]).collect::<Vec<_>>(),
            );
            let recipients: Vec<_> = (0..assets.len())
                .filter(|&i| parent[i] > 0.0 && (role == Role::SimpleTransfer || all_long[i]))
                .collect();
            if released > 0.0 && !recipients.is_empty() {
                // A positive parent can only be constructed from finite sigma.
                let inverse: Vec<_> = recipients
                    .iter()
                    .map(|&i| 1.0 / assets[i].sigma.expect("positive parent requires volatility"))
                    .collect();
                let total = numpy_sum(&inverse);
                for (&i, &v) in recipients.iter().zip(&inverse) {
                    target[i] += released * v / total;
                }
            }
            target = limits(&target, assets);
        }
    }
    Ok(Formation { parent, target, all_ready, all_long, mixed, support })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn assets() -> Vec<Asset> {
        (0..20).map(|i| Asset {
            symbol: format!("S{i:02}"), score: Some(20.0 - i as f64),
            cluster: Some(i as i32), sigma: Some(0.02),
            intent: [Some(false); 3],
        }).collect()
    }

    #[test]
    fn consensus_transfer_uses_only_selected_fully_ready_legs() {
        let mut input = assets();
        for asset in input.iter_mut().take(8) {
            asset.intent = [Some(true); 3];
        }
        input[1].intent = [Some(true), Some(false), Some(false)];
        input[2].intent = [Some(true), Some(false), None];
        let result = form(&input, Role::ConsensusTransfer).unwrap();
        let direct = form(&input, Role::DirectParent).unwrap();
        assert!(result.all_long[0]);
        assert!(result.mixed[1]);
        assert!(!result.all_ready[2]);
        assert!(result.target[0] > direct.target[0]);
        assert_eq!(result.target[1], direct.target[1]);
        assert_eq!(result.target[2], direct.target[2]);
    }

    #[test]
    fn cluster_limit_uses_pool_order_and_unclustered_members_are_independent() {
        let mut input = assets();
        for asset in &mut input {
            asset.score = Some(0.0);
        }
        for asset in input.iter_mut().take(4) {
            asset.intent = [Some(true); 3];
            asset.score = Some(1.0);
            asset.cluster = Some(3);
        }
        input[3].cluster = None;
        let output = form(&input, Role::StateParent).unwrap();
        assert!(output.parent[0] > 0.0 && output.parent[1] > 0.0);
        assert_eq!(output.parent[2], 0.0);
        assert!(output.parent[3] > 0.0);
    }

    #[test]
    fn malformed_market_facts_are_rejected() {
        let mut input = assets();
        input[0].sigma = Some(f64::NAN);
        assert!(form(&input, Role::ConsensusTransfer).is_err());
        input[0].sigma = Some(0.02);
        input[1].symbol = input[0].symbol.clone();
        assert!(form(&input, Role::ConsensusTransfer).is_err());
        input.pop();
        assert!(form(&input, Role::ConsensusTransfer).is_err());
    }
}
