//! TREND62's frozen 60-observation correlation and average-linkage partition.
//!
//! Only the equivalence classes are emitted. Numeric cluster labels in SciPy
//! are an implementation detail and are not represented as frozen evidence by
//! this module. Input must already be admitted observed adjusted closes.

use chrono::{Duration, NaiveDate};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Clone, Debug)]
pub struct CloseBar { pub day: NaiveDate, pub close: f64 }

#[derive(Clone, Debug)]
pub struct CloseSeries { pub symbol: String, pub bars: Vec<CloseBar> }

type ClusterResult<T> = std::result::Result<T, &'static str>;

fn correlation(x: &[f64], y: &[f64]) -> f64 {
    let (mut mean_x, mut mean_y, mut xx, mut yy, mut xy) = (0.0, 0.0, 0.0, 0.0, 0.0);
    for (i, (&a, &b)) in x.iter().zip(y).enumerate() {
        let dx = a - mean_x;
        let dy = b - mean_y;
        let scale = 1.0 / (i + 1) as f64;
        mean_x += scale * dx;
        mean_y += scale * dy;
        xx += (a - mean_x) * dx;
        yy += (b - mean_y) * dy;
        xy += (a - mean_x) * dy;
    }
    let divisor: f64 = (xx * yy).sqrt();
    if divisor == 0.0 { 0.0 } else { (xy / divisor).clamp(-1.0, 1.0) }
}

fn find(roots: &mut [usize], x: usize) -> usize {
    let mut n = x;
    while roots[n] != n { n = roots[n]; }
    let mut m = x;
    while roots[m] != m {
        let next = roots[m];
        roots[m] = n;
        m = next;
    }
    n
}

/// Return class IDs in input order. None means that series has fewer than 30
/// available returns; if all are too short the candidate policy uses no groups.
pub fn clusters(input: &[CloseSeries], day: NaiveDate) -> ClusterResult<Vec<Option<usize>>> {
    if input.is_empty() || input.len() > 20 { return Err("invalid_trend_cluster_pool"); }
    let start = day.checked_sub_signed(Duration::days(500)).ok_or("invalid_trend_cluster_date")?;
    let mut unique = BTreeSet::new();
    let mut indices = Vec::new();
    let mut returns = Vec::<BTreeMap<NaiveDate, f64>>::new();
    let mut all_dates = BTreeSet::new();
    for (index, series) in input.iter().enumerate() {
        if series.symbol.is_empty() || !unique.insert(series.symbol.as_str()) {
            return Err("invalid_trend_cluster_symbol");
        }
        let visible: Vec<_> = series.bars.iter().filter(|b| b.day >= start && b.day <= day).collect();
        if !visible.windows(2).all(|w| w[0].day < w[1].day)
            || visible.iter().any(|b| !b.close.is_finite() || b.close <= 0.0)
        {
            return Err("invalid_trend_cluster_prices");
        }
        let tail = &visible[visible.len().saturating_sub(61)..];
        let mut row = BTreeMap::new();
        for pair in tail.windows(2) {
            let value = pair[1].close / pair[0].close - 1.0;
            if !value.is_finite() { return Err("invalid_trend_cluster_return"); }
            row.insert(pair[1].day, value);
        }
        if row.len() >= 30 {
            all_dates.extend(row.keys().copied());
            indices.push(index);
            returns.push(row);
        }
    }
    let mut out = vec![None; input.len()];
    let n = indices.len();
    if n == 0 { return Ok(out); }
    let mut last = vec![None; n];
    let mut gap = vec![0usize; n];
    let mut aligned = vec![Vec::<f64>::new(); n];
    for date in all_dates {
        for i in 0..n {
            if let Some(&value) = returns[i].get(&date) {
                last[i] = Some(value);
                gap[i] = 0;
            } else {
                gap[i] += 1;
            }
        }
        if (0..n).all(|i| last[i].is_some() && gap[i] <= 5) {
            for i in 0..n { aligned[i].push(last[i].unwrap()); }
        }
    }
    if aligned[0].is_empty() { return Err("trend_cluster_no_common_return_dates"); }
    if n == 1 { out[indices[0]] = Some(0); return Ok(out); }
    let mut distances = vec![vec![0.0; n]; n];
    for i in 0..n {
        for j in 0..i {
            let corr = correlation(&aligned[i], &aligned[j]);
            let distance = (2.0 * (1.0 - corr)).sqrt();
            if !distance.is_finite() { return Err("invalid_trend_cluster_distance"); }
            distances[i][j] = distance;
            distances[j][i] = distance;
        }
    }
    // Nearest-neighbor chain, with the previous chain link preferred on ties,
    // matching the frozen average-linkage cluster membership semantics.
    let mut size = vec![1usize; n];
    let mut parts: Vec<Vec<usize>> = (0..n).map(|i| vec![i]).collect();
    let mut heights = vec![0.0_f64; n];
    let mut roots: Vec<_> = (0..n).collect();
    let mut chain = Vec::<usize>::new();
    for _ in 0..n-1 {
        if chain.is_empty() { chain.push(size.iter().position(|&s| s > 0).unwrap()); }
        let (mut x, mut y, minimum) = loop {
            let x = *chain.last().unwrap();
            let mut y = if chain.len() > 1 { chain[chain.len()-2] } else { usize::MAX };
            let mut minimum = if y == usize::MAX { f64::INFINITY } else { distances[x][y] };
            for i in 0..n {
                if size[i] > 0 && i != x && distances[x][i] < minimum {
                    minimum = distances[x][i];
                    y = i;
                }
            }
            if y == usize::MAX { return Err("trend_cluster_chain_invalid"); }
            if chain.len() > 1 && y == chain[chain.len()-2] { break (x, y, minimum); }
            chain.push(y);
            if chain.len() > n { return Err("trend_cluster_chain_cycle"); }
        };
        chain.truncate(chain.len()-2);
        if x > y { std::mem::swap(&mut x, &mut y); }
        let nx = size[x];
        let ny = size[y];
        let height = minimum.max(heights[x]).max(heights[y]);
        if height <= 1.0 {
            let anchor = parts[x][0];
            for &member in &parts[y] {
                let a = find(&mut roots, anchor);
                let b = find(&mut roots, member);
                roots[b] = a;
            }
        }
        let moved = std::mem::take(&mut parts[x]);
        parts[y].extend(moved);
        heights[y] = height;
        size[x] = 0;
        size[y] = nx + ny;
        for i in 0..n {
            if size[i] == 0 || i == y { continue; }
            let value = (nx as f64 * distances[i][x] + ny as f64 * distances[i][y]) / (nx+ny) as f64;
            distances[i][y] = value;
            distances[y][i] = value;
        }
    }
    let mut labels = BTreeMap::<usize, usize>::new();
    for i in 0..n {
        let root = find(&mut roots, i);
        let next = labels.len();
        let label = *labels.entry(root).or_insert(next);
        out[indices[i]] = Some(label);
    }
    Ok(out)
}
