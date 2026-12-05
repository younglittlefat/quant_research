//! Frozen 500-calendar-day component-state replays for TREND62.
//!
//! Inputs must be admitted, adjusted, observed signal bars, ordered by date.
//! This module intentionally cannot read a database or certify the data's PIT
//! origin. It supports only the pinned MACD(12,26,9) with volume/slope filters,
//! Supertrend(10,3.5), and Aroon hybrid(25), not arbitrary configurations.
//!
//! Frozen source `trend_components.py`: SHA-256
//! 1626d6be9f7829228648ce2fd5baf70f5299730b4d9071209a8c7e95f11d5fd6.

use chrono::{Duration, NaiveDate};
use crate::trend_signal_rolling::rolling_mean;

#[derive(Clone, Debug)]
pub struct SignalBar {
    pub day: NaiveDate,
    pub high: f64,
    pub low: f64,
    pub close: f64,
    pub volume: f64,
}

#[derive(Clone, Copy, Debug)]
pub enum Component { Macd, Supertrend, Aroon }

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ComponentState {
    pub observed: bool,
    pub ready: bool,
    pub position_before_pending: Option<bool>,
    pub pending_order: i8,
    pub intended_position: Option<bool>,
}

type StateResult<T> = std::result::Result<T, &'static str>;

fn window(bars: &[SignalBar], day: NaiveDate) -> StateResult<Vec<&SignalBar>> {
    let start = day.checked_sub_signed(Duration::days(500)).ok_or("invalid_trend_signal_date")?;
    let selected: Vec<_> = bars.iter().filter(|b| b.day >= start && b.day <= day).collect();
    if !selected.windows(2).all(|w| w[0].day < w[1].day)
        || selected.iter().any(|b| !b.high.is_finite() || !b.low.is_finite()
            || !b.close.is_finite() || !b.volume.is_finite()
            || b.high <= 0.0 || b.low <= 0.0 || b.close <= 0.0
            || b.volume < 0.0 || b.high < b.low)
    {
        return Err("invalid_trend_signal_bars");
    }
    Ok(selected)
}

// pandas EWM mean, adjust=False, for the admitted finite input subset. Pandas
// preserves the old value when equal rather than re-rounding a constant run.
fn ema(values: &[f64], span: usize) -> Vec<f64> {
    if values.is_empty() { return Vec::new(); }
    let alpha = 1.0 / (1.0 + (span as f64 - 1.0) / 2.0);
    let old_weight = 1.0 - alpha;
    let mut current = values[0];
    let mut out = Vec::with_capacity(values.len());
    out.push(current);
    for &value in &values[1..] {
        if current != value {
            current = (old_weight * current + alpha * value) / (old_weight + alpha);
        }
        out.push(current);
    }
    out
}

fn macd_events(bars: &[&SignalBar]) -> Vec<i8> {
    let close: Vec<_> = bars.iter().map(|b| b.close).collect();
    let fast = ema(&close, 12);
    let slow = ema(&close, 26);
    let line: Vec<_> = fast.iter().zip(&slow).map(|(a, b)| a - b).collect();
    let signal = ema(&line, 9);
    let volumes: Vec<_> = bars.iter().map(|b| b.volume).collect();
    let volume_means = rolling_mean(&volumes, 20);
    let mut events = vec![0; bars.len()];
    for i in 1..bars.len() {
        if line[i-1] <= signal[i-1] && line[i] > signal[i] {
            if i < 19 || i < 5 { continue; }
            let mean = volume_means[i].expect("twenty observed volumes");
            if mean == 0.0 || bars[i].volume <= mean * 1.2 || (line[i] - line[i-5]) / 5.0 <= 0.0 {
                continue;
            }
            events[i] = 1;
        } else if line[i-1] >= signal[i-1] && line[i] < signal[i] {
            events[i] = -1;
        }
    }
    events
}

fn macd_state(bars: &[&SignalBar]) -> (bool, i8) {
    let events = macd_events(bars);
    let mut held = false;
    let mut pending = 0;
    for event in events.into_iter().skip(1) {
        if pending != 0 { held = pending > 0; pending = 0; }
        if event != 0 { pending = event; }
    }
    (held, pending)
}

fn supertrend_state(bars: &[&SignalBar]) -> (bool, i8) {
    const FIRST: usize = 9;
    if bars.len() <= FIRST { return (false, 0); }
    let mut ranges = Vec::with_capacity(bars.len());
    for (i, b) in bars.iter().enumerate() {
        let spread = b.high - b.low;
        let tr = if i == 0 { spread } else {
            spread.max((b.high-bars[i-1].close).abs()).max((b.low-bars[i-1].close).abs())
        };
        ranges.push(tr);
    }
    let atr = ema(&ranges, 10);
    let midpoint = |i: usize| (bars[i].high + bars[i].low) / 2.0;
    let mut upper = midpoint(FIRST) + 3.5 * atr[FIRST];
    let mut lower = midpoint(FIRST) - 3.5 * atr[FIRST];
    let mut direction = bars[FIRST].close >= midpoint(FIRST);
    let mut held = false;
    let mut pending = 0;
    for i in FIRST+1..bars.len() {
        let raw_upper = midpoint(i) + 3.5 * atr[i];
        let raw_lower = midpoint(i) - 3.5 * atr[i];
        if raw_upper < upper || bars[i-1].close > upper { upper = raw_upper; }
        if raw_lower > lower || bars[i-1].close < lower { lower = raw_lower; }
        let previous = direction;
        direction = if previous { bars[i].close >= lower } else { bars[i].close > upper };
        if pending != 0 { held = pending > 0; pending = 0; }
        if held && previous && !direction { pending = -1; }
        else if !held && !previous && direction { pending = 1; }
    }
    (held, pending)
}

fn aroon(bars: &[&SignalBar], i: usize, maximum: bool) -> f64 {
    let mut best = if maximum { f64::NEG_INFINITY } else { f64::INFINITY };
    let mut ago = 0;
    // Reverse chronological iteration makes the most recent equal extremum win.
    for k in 0..25 {
        let v = if maximum { bars[i-k].high } else { bars[i-k].low };
        if (maximum && v > best) || (!maximum && v < best) { best = v; ago = k; }
    }
    100.0 * (25 - ago) as f64 / 25.0
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum AroonMode { Neutral, Hold, Grace, RiskOff, Balanced }

fn aroon_state(bars: &[&SignalBar]) -> (bool, i8) {
    if bars.len() < 26 { return (false, 0); }
    let mut held = false;
    let mut pending = 0;
    let mut pending_exit = None::<usize>;
    let mut mode = AroonMode::Neutral;
    let mut bar = 0;
    for i in 25..bars.len() {
        if pending != 0 { held = pending > 0; pending = 0; }
        bar += 1;
        let up = aroon(bars, i, true);
        let down = aroon(bars, i, false);
        let prev_up = aroon(bars, i-1, true);
        let prev_down = aroon(bars, i-1, false);
        let spread = up - down;
        let strong = up >= 80.0 && spread >= 25.0 && down <= 60.0;
        let keep = up >= 65.0 && spread >= 0.0 && down <= 85.0;
        let risk_off = down >= 85.0 || up <= 45.0 || spread <= -25.0;
        let long_entry = prev_up < prev_down && up > down && up >= 70.0;
        let bearish = prev_down < prev_up && down > up && down >= 70.0;
        if held {
            if strong { mode = AroonMode::Hold; }
            else if mode == AroonMode::Hold && keep && !risk_off { }
            else if pending_exit.is_some() && !risk_off { mode = AroonMode::Grace; }
            else if risk_off { mode = AroonMode::RiskOff; }
            else { mode = AroonMode::Balanced; }
            if let Some(exit) = pending_exit {
                if up > down && keep { mode = AroonMode::Hold; pending_exit = None; }
                else if risk_off || bar > exit { pending = -1; mode = AroonMode::Neutral; pending_exit = None; }
                continue;
            }
            if mode == AroonMode::Hold {
                if bearish && !risk_off { pending_exit = Some(bar+1); mode = AroonMode::Grace; }
                else if risk_off && down > up { pending = -1; mode = AroonMode::Neutral; pending_exit = None; }
                continue;
            }
            if risk_off && down > up { pending = -1; mode = AroonMode::Neutral; pending_exit = None; continue; }
            if bearish { pending = -1; mode = AroonMode::Neutral; pending_exit = None; }
            continue;
        }
        if !long_entry { continue; }
        pending_exit = None;
        mode = if strong { AroonMode::Hold } else if risk_off { AroonMode::RiskOff } else { AroonMode::Balanced };
        pending = 1;
    }
    (held, pending)
}

/// Replays the component on its physically available 500-day history. A
/// pending final-bar event describes intent, not an executed market fill.
pub fn component_state(bars: &[SignalBar], day: NaiveDate, component: Component) -> StateResult<ComponentState> {
    let selected = window(bars, day)?;
    let mut result = ComponentState { observed: false, ready: false, position_before_pending: None,
                                      pending_order: 0, intended_position: None };
    if selected.last().is_none_or(|b| b.day != day) { return Ok(result); }
    result.observed = true;
    let minimum = match component { Component::Macd => 2, Component::Supertrend => 11, Component::Aroon => 26 };
    if selected.len() < minimum { return Ok(result); }
    let (position, pending) = match component {
        Component::Macd => macd_state(&selected),
        Component::Supertrend => supertrend_state(&selected),
        Component::Aroon => aroon_state(&selected),
    };
    result.ready = true;
    result.position_before_pending = Some(position);
    result.pending_order = pending;
    result.intended_position = Some(if pending == 0 { position } else { pending > 0 });
    Ok(result)
}

/// The deployed Base receives only final-day events, not the persistent state.
pub fn scan_event(bars: &[SignalBar], day: NaiveDate, component: Component) -> StateResult<i8> {
    let selected = window(bars, day)?;
    if selected.last().is_none_or(|b| b.day != day) { return Ok(0); }
    Ok(match component {
        Component::Macd => macd_events(&selected).last().copied().unwrap_or(0),
        Component::Supertrend => supertrend_state(&selected).1,
        Component::Aroon => aroon_state(&selected).1,
    })
}
