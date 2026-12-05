//! Intermediate daily deployed-family-mix decision for the TREND62 contract.
//!
//! This code consumes separately prepared, point-in-time market facts and an
//! actual snapshot of ONE account. It is not a complete native provider: raw
//! component scans, scoring, clustering, source admission, decisions JSON,
//! independent verification and signing remain separate requirements. The
//! service must not register this partial function as a supported runner.
//!
//! Reference deployed policy `trend_deployed.py`, SHA-256
//! 9bee93edfa515b42e3a56a03889a1a8ca1b17eac266e2d0641f8e11186c9e817,
//! order policy `trend_orders.py`, SHA-256
//! 9e9e38b9b9d1ed0f1fca4570257265a75991adaabe81e290631fc1469e2089b5.

use chrono::{Duration, NaiveDate};
use crate::trend_signal_rolling::rolling_mean;
use std::collections::{BTreeMap, BTreeSet};

#[path = "trend_base_detail.rs"]
mod detail;
pub use detail::{complete_result, Quote as DetailQuote};

type BaseResult<T> = std::result::Result<T, &'static str>;

#[derive(Clone, Debug)]
pub struct Bar {
    pub day: NaiveDate,
    /// Unadjusted prices, as used for account risk checks and order sizing.
    pub high: f64,
    pub low: f64,
    pub close: f64,
}

#[derive(Clone, Debug)]
pub struct MarketAsset {
    pub symbol: String,
    /// Cross-asset score and its original pandas rank; both absent if unranked.
    pub score: Option<f64>,
    pub rank: Option<usize>,
    pub cluster: Option<i32>,
    pub sigma: Option<f64>,
    /// MACD, Supertrend and Aroon formation-day events, each -1, 0 or 1.
    pub events: [i8; 3],
    /// Observed bars, not valuation-only rows. Future bars are never consumed.
    pub bars: Vec<Bar>,
}

#[derive(Clone, Debug)]
pub struct Holding {
    pub symbol: String,
    pub shares: i64,
    pub cost_basis: f64,
    pub entry_date: NaiveDate,
    /// Zero for the frozen TREND62 account, which does not persist stop levels.
    pub stop_level: f64,
}

#[derive(Clone, Debug)]
pub struct Account {
    pub as_of: NaiveDate,
    pub cash: f64,
    pub total_value: f64,
    pub holdings: Vec<Holding>,
}

#[derive(Clone, Debug)]
pub struct Position {
    pub symbol: String,
    pub shares: i64,
    pub weight: f64,
    pub price: f64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Action { Buy, Sell }

#[derive(Clone, Debug)]
pub struct Order {
    pub symbol: String,
    pub action: Action,
    pub shares: i64,
    pub price: f64,
    pub reason: String,
    pub signal_strength: f64,
    pub momentum_score: f64,
    pub target_weight: f64,
}

#[derive(Clone, Debug)]
pub struct Decision {
    pub target_positions: Vec<Position>,
    pub orders: Vec<Order>,
    pub deferred_orders: Vec<Order>,
    /// Decision traces carry no account authority by themselves. They permit
    /// reconstruction of the original provider's complete result JSON.
    pub raw_orders: Vec<Order>,
    pub risks: BTreeMap<String, Risk>,
    pub components: Vec<ComponentDecision>,
    pub origins: BTreeMap<String, usize>,
}

#[derive(Clone, Debug, Default)]
pub struct Risk { pub stop: bool, pub time_stop: bool, pub reason: String }

#[derive(Clone, Debug)]
pub struct ComponentBuy {
    pub symbol: String,
    pub shares: i64,
    pub reason: String,
    pub target_weight: Option<f64>,
}

#[derive(Clone, Debug)]
pub struct ComponentDecision {
    pub to_sell: Vec<(String, String)>,
    pub to_hold: Vec<String>,
    pub to_buy: Vec<ComponentBuy>,
    pub target_positions: Vec<Position>,
}

fn risk(asset: &MarketAsset, holding: &Holding, day: NaiveDate) -> BaseResult<Risk> {
    let start = day.checked_sub_signed(Duration::days(500)).ok_or("invalid_trend_base_date")?;
    let bars: Vec<_> = asset.bars.iter()
        .filter(|b| b.day >= start && b.day <= day)
        .collect();
    let Some(current) = bars.last() else { return Ok(Risk::default()); };
    let since: Vec<_> = bars.iter().copied().filter(|b| b.day >= holding.entry_date).collect();
    let mut out = Risk::default();
    let mut atr = 0.0;
    let mut highest = 0.0;
    if since.len() >= 14 {
        // pandas rolling(14).mean() considers only the last 14 true ranges;
        // each range has the preceding close within the since-entry window.
        let mut ranges = Vec::with_capacity(since.len());
        for (i, bar) in since.iter().enumerate() {
            let spread = bar.high - bar.low;
            let tr = if i == 0 { spread } else {
                spread.max((bar.high - since[i-1].close).abs())
                    .max((bar.low - since[i-1].close).abs())
            };
            ranges.push(tr);
        }
        atr = rolling_mean(&ranges, 14).last().copied().flatten().expect("fourteen true ranges");
        highest = since.iter().map(|b| b.high).fold(f64::NEG_INFINITY, f64::max);
        let stop = (highest - atr * 2.0).max(holding.stop_level);
        if current.close < stop {
            out.stop = true;
            out.reason = format!("Chandelier Exit triggered (price={:.2}, stop={:.2}, highest={:.2})",
                                 current.close, stop, highest);
        }
    }
    if (day - holding.entry_date).num_days() >= 60 && !out.stop {
        if since.len() >= 14 {
            let profit_atr = if atr > 0.0 { (current.close - holding.cost_basis) / atr } else { 0.0 };
            if profit_atr < 1.0 && highest <= holding.cost_basis {
                out.time_stop = true;
                out.reason = format!(" Time stop triggered (days={}, profit={:.2}×ATR, no new high)",
                                     (day - holding.entry_date).num_days(), profit_atr);
            }
        } else if holding.cost_basis > 0.0 {
            let pnl = (current.close - holding.cost_basis) / holding.cost_basis;
            if pnl < -0.05 {
                out.time_stop = true;
                out.reason = format!(" Time stop triggered (days={}, PnL={:.2}%)",
                                     (day - holding.entry_date).num_days(), pnl * 100.0);
            }
        }
    }
    Ok(out)
}

fn observed_price(asset: &MarketAsset, day: NaiveDate) -> Option<f64> {
    let start = day.checked_sub_signed(Duration::days(500))?;
    asset.bars.iter().rev().find(|b| b.day >= start && b.day <= day).map(|b| b.close)
}

fn validate(assets: &[MarketAsset], account: &Account) -> BaseResult<()> {
    if assets.len() != 20 || !account.cash.is_finite() || account.cash < -1e-8
        || !account.total_value.is_finite() || account.total_value <= 0.0 {
        return Err("invalid_trend_base_scope_or_value");
    }
    let mut symbols = BTreeSet::new();
    let mut ranks = BTreeSet::new();
    let start = account.as_of.checked_sub_signed(Duration::days(500)).ok_or("invalid_trend_base_date")?;
    for asset in assets {
        let selected: Vec<_> = asset.bars.iter()
            .filter(|b| b.day >= start && b.day <= account.as_of).collect();
        if asset.symbol.is_empty() || !symbols.insert(asset.symbol.as_str())
            || asset.score.is_some() != asset.rank.is_some()
            || asset.score.is_some_and(|x| !x.is_finite())
            || asset.rank.is_some_and(|x| x == 0 || !ranks.insert(x))
            || asset.cluster.is_some_and(|x| x < 0)
            || asset.sigma.is_some_and(|x| !x.is_finite() || x < 0.0001)
            || asset.events.iter().any(|x| !(-1..=1).contains(x))
            || !selected.windows(2).all(|w| w[0].day < w[1].day)
            || selected.iter().any(|bar| !bar.high.is_finite() || !bar.low.is_finite()
                || !bar.close.is_finite() || bar.high <= 0.0 || bar.low <= 0.0
                || bar.close <= 0.0 || bar.high < bar.low)
        {
            return Err("invalid_trend_base_market_fact");
        }
        if asset.rank.is_some() && observed_price(asset, account.as_of).is_none() {
            return Err("trend_base_rank_missing_observed_market");
        }
        if asset.events != [0, 0, 0]
            && selected.last().map(|b| b.day)
                != Some(account.as_of)
        {
            return Err("trend_base_event_without_formation_bar");
        }
    }
    if ranks.iter().copied().ne(1..=ranks.len()) {
        return Err("invalid_trend_base_score_rank");
    }
    let mut held = BTreeSet::new();
    for h in &account.holdings {
        if !symbols.contains(h.symbol.as_str()) || !held.insert(h.symbol.as_str()) || h.shares <= 0
            || !h.cost_basis.is_finite() || h.cost_basis < 0.0
            || !h.stop_level.is_finite() || h.stop_level < 0.0 || h.entry_date > account.as_of
        {
            return Err("invalid_trend_base_account_snapshot");
        }
        let asset = assets.iter().find(|a| a.symbol == h.symbol).unwrap();
        if observed_price(asset, account.as_of).is_none() {
            return Err("trend_base_holding_missing_observed_market");
        }
    }
    Ok(())
}

fn lots(value: f64, price: f64) -> BaseResult<i64> {
    let quantity = (value / price / 100.0).trunc();
    if !quantity.is_finite() || quantity < 0.0 || quantity > (i64::MAX / 100) as f64 {
        return Err("invalid_trend_base_order_size");
    }
    Ok(quantity as i64 * 100)
}

/// Compute the frozen Base's account-dependent target and actionable orders.
/// This restricted form applies the frozen empty execution-policy history used
/// by `trend_account.replay`; callers with any history must use another path.
pub fn decide(assets: &[MarketAsset], account: &Account) -> BaseResult<Decision> {
    validate(assets, account)?;
    let by_name: BTreeMap<_, _> = assets.iter().enumerate().map(|(i, a)| (a.symbol.as_str(), i)).collect();
    let held: BTreeMap<_, _> = account.holdings.iter().map(|h| (h.symbol.as_str(), h)).collect();
    let mut risks = BTreeMap::new();
    for h in held.values() {
        risks.insert(h.symbol.as_str(), risk(&assets[by_name[h.symbol.as_str()]], h, account.as_of)?);
    }

    // Dict insertion order is material: each sleeve visits sorted holdings
    // first, then signal events in the frozen market-pool order.
    let mut blended: Vec<(usize, f64, usize)> = Vec::new();
    let mut component_details = Vec::new();
    for component in 0..3 {
        let mut selected = Vec::<usize>::new();
        let mut to_sell = Vec::new();
        let mut to_hold = Vec::new();
        let mut to_buy = Vec::new();
        for (name, h) in &held {
            let index = by_name[name];
            let a = &assets[index];
            let r = &risks[name];
            if !r.stop && !r.time_stop && a.events[component] != -1
                && !a.rank.is_some_and(|rank| rank > 15) {
                selected.push(index);
                to_hold.push((*name).to_owned());
            } else {
                let reason = if r.stop || r.time_stop { r.reason.clone() }
                    else if a.events[component] == -1 { "Strategy sell signal (trend reversal)".into() }
                    else { format!("Dropped out of buffer zone (rank={} > 15)", a.rank.unwrap()) };
                to_sell.push(((*name).to_owned(), reason));
            }
            let _ = h;
        }
        let mut candidates: Vec<_> = (0..assets.len())
            .filter(|&i| assets[i].events[component] == 1
                && assets[i].rank.is_some_and(|rank| rank <= 10) && !selected.contains(&i))
            .collect();
        candidates.sort_by(|&a, &b| assets[b].score.unwrap().total_cmp(&assets[a].score.unwrap()));
        let mut counts = BTreeMap::<i32, usize>::new();
        for &i in &selected {
            if let Some(c) = assets[i].cluster { *counts.entry(c).or_default() += 1; }
        }
        for i in candidates {
            if selected.len() >= 20 { break; }
            if let Some(c) = assets[i].cluster {
                let count = counts.entry(c).or_default();
                if *count >= 2 { continue; }
                *count += 1;
            }
            selected.push(i);
            to_buy.push(ComponentBuy { symbol: assets[i].symbol.clone(), shares: 0,
                reason: format!("Top N buy signal (score={:.4})", assets[i].score.unwrap()), target_weight: None });
        }
        let selected: Vec<_> = selected.into_iter()
            .filter(|&i| assets[i].sigma.is_some() && observed_price(&assets[i], account.as_of).is_some())
            .collect();
        let mut inverse = Vec::with_capacity(selected.len());
        let mut inverse_sum = 0.0;
        for &i in &selected {
            let v = 1.0 / assets[i].sigma.unwrap();
            inverse.push(v);
            inverse_sum += v; // Python sum(dict.values()), not numpy.sum.
        }
        let mut weights: Vec<_> = inverse.iter().map(|v| (v / inverse_sum).min(0.15)).collect();
        let mut groups = BTreeMap::<i32, (f64, Vec<usize>)>::new();
        for (j, &i) in selected.iter().enumerate() {
            if let Some(group) = assets[i].cluster {
                let entry = groups.entry(group).or_default();
                entry.0 += weights[j];
                entry.1.push(j);
            }
        }
        for (_, (total, members)) in groups {
            if total > 0.3 {
                let scale = 0.3 / total;
                for j in members { weights[j] *= scale; }
            }
        }
        let total: f64 = weights.iter().copied().sum();
        if total > 0.95 {
            let scale = 0.95 / total;
            for w in &mut weights { *w *= scale; }
        }
        let mut component_positions = Vec::new();
        for (&i, &weight) in selected.iter().zip(&weights) {
            let price = observed_price(&assets[i], account.as_of).unwrap();
            let shares = lots(account.total_value * 0.95 * weight, price)?;
            if shares == 0 { continue; }
            if let Some(buy) = to_buy.iter_mut().find(|buy| buy.symbol == assets[i].symbol) {
                buy.shares = shares;
                buy.target_weight = Some(weight);
            }
            component_positions.push(Position { symbol: assets[i].symbol.clone(), shares, weight, price });
            let contribution = [0.56, 0.24, 0.20][component] * weight;
            if let Some(existing) = blended.iter_mut().find(|x| x.0 == i) {
                existing.1 += contribution;
            } else {
                blended.push((i, contribution, component));
            }
        }
        component_details.push(ComponentDecision { to_sell, to_hold, to_buy,
                                                    target_positions: component_positions });
    }
    // The original retains a first-sleeve reason even for a symbol later
    // excluded by portfolio constraints or share sizing.
    let origins: BTreeMap<String, usize> = blended.iter()
        .map(|(i, _, component)| (assets[*i].symbol.clone(), *component)).collect();
    blended.sort_by(|a, b| b.1.total_cmp(&a.1));
    let mut counts = BTreeMap::<i32, usize>::new();
    let mut constrained = Vec::new();
    for (i, weight, first_component) in blended {
        if constrained.len() >= 20 { break; }
        if let Some(group) = assets[i].cluster {
            let count = counts.entry(group).or_default();
            if *count >= 2 { continue; }
            *count += 1;
        }
        constrained.push((i, weight.min(0.15), first_component));
    }
    let total: f64 = constrained.iter().map(|x| x.1).sum();
    if total > 0.95 && total > 0.0 {
        let scale = 0.95 / total;
        for x in &mut constrained { x.1 *= scale; }
    }
    let mut positions = Vec::new();
    for (i, weight, first_component) in constrained {
        let price = observed_price(&assets[i], account.as_of).ok_or("trend_base_target_missing_quote")?;
        let shares = lots(account.total_value * weight, price)?;
        if shares > 0 {
            positions.push((Position { symbol: assets[i].symbol.clone(), shares, weight, price }, first_component));
        }
    }
    let target_lookup: BTreeMap<_, _> = positions.iter().map(|(p, _)| (p.symbol.as_str(), p)).collect();
    let mut raw = Vec::new();
    for (name, h) in &held {
        let target = target_lookup.get(name).map_or(0, |p| p.shares);
        if target >= h.shares || h.entry_date >= account.as_of { continue; }
        let r = &risks[name];
        let reason = if target == 0 {
            if let Some(component) = origins.get(*name) {
                format!("family_mix:{}", ["macd_core", "supertrend_capture", "aroon_hybrid_sleeve"][*component])
            } else if !r.reason.is_empty() { r.reason.clone() }
            else { "risk_exit".into() }
        } else if r.stop || r.time_stop { r.reason.clone() }
            else { "rebalance_reduce".into() };
        let price = observed_price(&assets[by_name[name]], account.as_of).unwrap();
        raw.push(Order { symbol: (*name).to_owned(), action: Action::Sell, shares: h.shares-target,
            price, reason, signal_strength: 0.0, momentum_score: 0.0, target_weight: 0.0 });
    }
    for (p, component) in &positions {
        let current = held.get(p.symbol.as_str()).map_or(0, |h| h.shares);
        if p.shares <= current { continue; }
        let asset = &assets[by_name[p.symbol.as_str()]];
        let reason = if current > 0 { "rebalance_add".to_owned() }
            else { format!("family_mix:{}", ["macd_core", "supertrend_capture", "aroon_hybrid_sleeve"][*component]) };
        let signal = if current == 0 { 1.0 } else if risks[p.symbol.as_str()].stop
            || risks[p.symbol.as_str()].time_stop { -1.0 } else { 0.0 };
        raw.push(Order { symbol: p.symbol.clone(), action: Action::Buy, shares: p.shares-current,
            price: p.price, reason, signal_strength: signal,
            momentum_score: asset.score.unwrap_or(0.0), target_weight: p.weight });
    }
    let raw_orders = raw.clone();
    let mut orders = Vec::new();
    let mut deferred_orders = Vec::new();
    for order in raw {
        let reason = order.reason.to_lowercase();
        let forced = order.action == Action::Sell && (reason == "sell" ||
            ["risk", "stop", "circuit", "force", "forced", "trend reversal", "strategy sell signal",
             "target_out", "exit"].iter().any(|token| reason.contains(token)));
        if !forced && order.shares as f64 * order.price < 500.0 {
            deferred_orders.push(order);
        } else {
            orders.push(order);
        }
    }
    let risks = risks.into_iter().map(|(symbol, state)| (symbol.to_owned(), state)).collect();
    Ok(Decision { target_positions: positions.into_iter().map(|(p, _)| p).collect(), orders,
                  deferred_orders, raw_orders, risks, components: component_details, origins })
}
