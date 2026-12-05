//! T43's original close-time seven-ETF targets on the one frozen 2020 cohort.
//!
//! Source: archived `trend_crossasset_momentum.py`, SHA-256
//! b9d62f99d8050cf90b0768e80c0f38b8e937070a5a7cd43cf14edb49de384b3a.
//! This forms targets only. It neither executes nor certifies an account, and
//! its historical input vintage and simulated open remain unqualified.
use crate::{aer_blas::{AerBlas, RiskLayout}, error::{Error, Result}, trend_signal_rolling, wire};
use bytes::Bytes;
use chrono::{Duration, NaiveDate};
use parquet::{file::reader::{FileReader, SerializedFileReader}, record::{Field, Row}};
use serde_json::Value;
use std::{collections::{BTreeMap, BTreeSet}, fs, path::Path};

pub const SYMBOLS: [&str; 7] = ["510300.SH","159920.SZ","513520.SH","518880.SH",
                                 "159980.SZ","159981.SZ","159985.SZ"];
const QUOTES_SHA: &str = "ae9212a1ba12a01f1c858452fe145e38c5d0ed4a398ef88cf00c0b2a39ff5be0";
const RUNTIME_SHA: &str = "9b476f1c8bfe8a5f7e9fb3d6c3f4471a177598a39f0a3c01b2744d1e707de03e";
const ADMISSION_SHA: &str = "01dd0a1b97675b245b15d555010fc1e3d2a6f70afe49c405f35ca24333450ef9";

fn bad() -> Error { Error::bad("t43_frozen_signal_invalid") }
fn known(path: &Path, digest: &str, bytes: usize) -> Result<Vec<u8>> {
    let raw = fs::read(path).map_err(|_| bad())?;
    if raw.len() != bytes || wire::sha256(&raw) != digest { return Err(bad()); }
    Ok(raw)
}
fn field<'a>(row: &'a Row, name: &str) -> Result<&'a Field> {
    row.get_column_iter().find_map(|(key,value)| (key == name).then_some(value)).ok_or_else(bad)
}
fn day(row: &Row) -> Result<NaiveDate> {
    let Field::Long(nanos) = field(row,"trade_date")? else { return Err(bad()); };
    const DAY: i64 = 86_400_000_000_000;
    if nanos % DAY != 0 { return Err(bad()); }
    NaiveDate::from_ymd_opt(1970,1,1).ok_or_else(bad)?
        .checked_add_signed(Duration::days(nanos / DAY)).ok_or_else(bad)
}

#[derive(Clone)]
pub struct Market {
    days: Vec<NaiveDate>,
    prices: Vec<[Option<f64>; 7]>,
    sessions: Vec<NaiveDate>,
}

#[cfg(test)]
pub(crate) fn perturb_after(market: &Market, cutoff: NaiveDate) -> Market {
    let mut altered = market.clone();
    for (day,values) in altered.days.iter().zip(&mut altered.prices) {
        if *day > cutoff {
            for value in values.iter_mut().flatten() { *value *= 1.25; }
        }
    }
    altered
}

/// Independently verify actual bytes, form the admitted-source pivot and drop
/// observations after the cohort end. A later date cannot influence a target.
pub fn load_frozen(quotes: &Path, runtime: &Path, admission: &Path) -> Result<Market> {
    let runtime = wire::parse(&known(runtime,RUNTIME_SHA,21_063)?)?;
    let admission = wire::parse(&known(admission,ADMISSION_SHA,21_627)?)?;
    if runtime["sources"]["quotes"]["sha256"] != QUOTES_SHA || runtime["initial_cash"] != 100_000.0
        || admission["runtime_ref"]["sha256"] != RUNTIME_SHA || admission["status"] != "passed"
        || admission["source_gate_before_candidate_design"] != true { return Err(bad()); }
    let sessions: Vec<_> = runtime["dates"].as_array().ok_or_else(bad)?.iter().map(|v| {
        let text = v.as_str().ok_or_else(bad)?;
        let day = NaiveDate::parse_from_str(text,"%Y-%m-%d").map_err(|_| bad())?;
        if day.to_string() != text { return Err(bad()); }
        Ok(day)
    }).collect::<Result<_>>()?;
    if sessions.len() != 243 || sessions.first().map(ToString::to_string).as_deref() != Some("2020-01-02")
        || sessions.last().map(ToString::to_string).as_deref() != Some("2020-12-31")
        || !sessions.windows(2).all(|v| v[0] < v[1]) { return Err(bad()); }
    let admitted: BTreeSet<_> = admission["ready_symbols"].as_array().ok_or_else(bad)?.iter()
        .map(|v| v.as_str().ok_or_else(bad)).collect::<Result<_>>()?;
    if SYMBOLS.iter().any(|s| !admitted.contains(*s)) { return Err(bad()); }
    let data = known(quotes,QUOTES_SHA,12_788_561)?;
    let reader = SerializedFileReader::new(Bytes::from(data)).map_err(|_| bad())?;
    if reader.metadata().file_metadata().num_rows() != 160_494 { return Err(bad()); }
    let mut pivot = BTreeMap::<NaiveDate,[Option<f64>; 7]>::new();
    let mut seen = BTreeSet::new();
    for row in reader.get_row_iter(None).map_err(|_| bad())? {
        let row = row.map_err(|_| bad())?;
        let Field::Bool(admitted_row) = field(&row,"source_admitted")? else { return Err(bad()); };
        if !admitted_row { continue; }
        let Field::Str(symbol) = field(&row,"ts_code")? else { return Err(bad()); };
        if !admitted.contains(symbol.as_str()) { continue; }
        let date = day(&row)?;
        if date > *sessions.last().ok_or_else(bad)? { continue; }
        if !seen.insert((date,symbol.to_owned())) { return Err(bad()); }
        let values = pivot.entry(date).or_insert([None; 7]);
        if let Some(index) = SYMBOLS.iter().position(|s| *s == symbol.as_str()) {
            values[index] = match field(&row,"adjusted_close")? {
                Field::Null => None,
                Field::Double(value) if value.is_finite() && *value > 0.0 => Some(*value),
                _ => return Err(bad()),
            };
        }
    }
    if sessions.iter().any(|date| !pivot.contains_key(date)) { return Err(bad()); }
    let (days,prices) = pivot.into_iter().unzip();
    Ok(Market { days,prices,sessions })
}

/// The original provider uses pandas 2.3.3 rolling variance with compensated
/// online additions and removals, including its constant-value correction.
/// See https://github.com/pandas-dev/pandas/blob/v2.3.3/pandas/_libs/window/aggregations.pyx
fn rolling_std(values: &[Option<f64>]) -> Vec<Option<f64>> {
    const WINDOW: usize = 63;
    let (mut count,mut mean,mut ssq,mut add,mut remove) = (0.0_f64,0.0_f64,0.0_f64,0.0_f64,0.0_f64);
    let (mut consecutive,mut previous) = (0usize,None::<f64>);
    let mut out = Vec::with_capacity(values.len());
    for (i,value) in values.iter().copied().enumerate() {
        if i >= WINDOW {
            if let Some(old) = values[i-WINDOW] {
                count -= 1.0;
                if count != 0.0 {
                    let old_mean = mean-remove;
                    let y = old-remove;
                    let delta = y-mean;
                    remove = delta+mean-y;
                    mean -= delta/count;
                    ssq -= (old-old_mean)*(old-mean);
                } else { mean=0.0; ssq=0.0; }
            }
        }
        if let Some(value) = value {
            count += 1.0;
            if previous == Some(value) { consecutive += 1; }
            else { consecutive=1; previous=Some(value); }
            let old_mean = mean-add;
            let y = value-add;
            let delta = y-mean;
            add = delta+mean-y;
            mean += delta/count;
            ssq += (value-old_mean)*(value-mean);
        }
        if count >= WINDOW as f64 {
            let variance = if consecutive >= count as usize {0.0} else {ssq/(count-1.0)};
            out.push(Some(variance.max(0.0).sqrt()*252.0_f64.sqrt()));
        } else { out.push(None); }
    }
    out
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Arm { Trend, Cash, NoTrend }

#[derive(Clone, Debug)]
pub struct Decision {
    pub date: NaiveDate,
    pub selected: [bool; 7],
    pub sigma: [Option<f64>; 7],
    pub momentum: [Option<f64>; 7],
    pub raw: Vec<f64>,
    pub covariance: Vec<f64>,
    pub risk: Option<f64>,
    pub target: [f64; 7],
}

#[derive(Clone, Debug)]
pub struct Formed {
    pub dates: Vec<NaiveDate>,
    pub targets: Vec<[f64; 7]>,
    pub decisions: Vec<Decision>,
}

/// Compute each actual 20-session decision and carry its target until the next
/// decision. `blas` verifies the exact historical native OpenBLAS library.
pub fn form(market: &Market, arm: Arm, blas: &AerBlas) -> Result<Formed> {
    if market.days.len() != market.prices.len() || market.days.is_empty()
        || !market.days.windows(2).all(|d| d[0] < d[1]) { return Err(bad()); }
    let n = market.days.len();
    let mut returns = vec![[None;7];n];
    let mut momentum = vec![[None;7];n];
    for i in 0..n {
        for col in 0..7 {
            if i > 0 {
                if let (Some(now),Some(prior)) = (market.prices[i][col],market.prices[i-1][col]) {
                    let value = now/prior-1.0;
                    if !value.is_finite() { return Err(bad()); }
                    returns[i][col] = Some(value);
                }
            }
            if i >= 252 {
                if let (Some(now),Some(prior)) = (market.prices[i][col],market.prices[i-252][col]) {
                    let value = now/prior-1.0;
                    if !value.is_finite() { return Err(bad()); }
                    momentum[i][col] = Some(value);
                }
            }
        }
    }
    let mut sigmas = vec![[None;7];n];
    for col in 0..7 {
        let input: Vec<_> = returns.iter().map(|row| row[col]).collect();
        for (row,sigma) in sigmas.iter_mut().zip(rolling_std(&input)) { row[col]=sigma; }
    }
    let index: BTreeMap<_,_> = market.days.iter().copied().enumerate().map(|(i,d)| (d,i)).collect();
    let mut targets = Vec::with_capacity(market.sessions.len());
    let mut decisions = Vec::new();
    let mut prior = [0.0;7];
    for (number,date) in market.sessions.iter().copied().enumerate() {
        if number % 20 == 0 && number+1 < market.sessions.len() {
            let i = *index.get(&date).ok_or_else(bad)?;
            let mut selected = [false;7];
            for col in 0..7 {
                selected[col] = arm != Arm::Cash && momentum[i][col].is_some()
                    && sigmas[i][col].is_some_and(|v| v > 0.0)
                    && (arm != Arm::Trend || momentum[i][col].is_some_and(|v| v > 0.0));
            }
            let eligible: Vec<_> = (0..7).filter(|&col| selected[col]).collect();
            let mut target = [0.0;7];
            let (mut raw,mut covariance,mut risk) = (Vec::new(),Vec::new(),None);
            if !eligible.is_empty() {
                let inverse: Vec<_> = eligible.iter().map(|&col| 1.0/sigmas[i][col].unwrap()).collect();
                let denominator = trend_signal_rolling::numpy_sum(&inverse);
                if !denominator.is_finite() || denominator <= 0.0 || i+1 < 63 { return Err(bad()); }
                raw = inverse.iter().map(|v| (v/denominator).min(0.25)*0.75).collect();
                let history: Vec<Vec<f64>> = returns[i+1-63..=i].iter().map(|row|
                    eligible.iter().map(|&col| row[col].ok_or_else(bad)).collect()).collect::<Result<_>>()?;
                covariance = blas.covariance_numpy(&history,RiskLayout::ColumnContiguous).map_err(|_| bad())?;
                for value in &mut covariance { *value *= 252.0; }
                let variance = blas.quadratic(&covariance,&raw).map_err(|_| bad())?;
                let sigma = variance.max(0.0).sqrt();
                if !sigma.is_finite() { return Err(bad()); }
                let scale = if sigma != 0.0 {(0.045/sigma).min(1.0)} else {0.0};
                for (j,&col) in eligible.iter().enumerate() { target[col]=raw[j]*scale; }
                risk=Some(sigma);
            }
            prior=target;
            decisions.push(Decision {date,selected,sigma:sigmas[i],momentum:momentum[i],
                                     raw,covariance,risk,target});
        }
        targets.push(prior);
    }
    Ok(Formed {dates:market.sessions.clone(),targets,decisions})
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rolling_sigma_matches_frozen_pandas_with_and_without_missing_values() {
        let mut values: Vec<_> = (0..180).map(|i| Some(((i*37)%211-105) as f64/10000.0)).collect();
        let actual = rolling_std(&values);
        for (index,expected) in [(62,0x3fb915c4fcaec964_u64),(63,0x3fb8fa65ccf5b512),
            (64,0x3fb8e9005c0f12e5),(100,0x3fb8f156d65f9546),
            (145,0x3fb8dc2716500b12),(179,0x3fb8e1a9967a4dc7)] {
            assert_eq!(actual[index].unwrap().to_bits(),expected,"index {index}");
        }
        for index in [25,81,145] { values[index]=None; }
        let actual = rolling_std(&values);
        for index in [0,62,63,80,81,87,143,145,179] { assert!(actual[index].is_none()); }
        assert_eq!(actual[144].unwrap().to_bits(),0x3fb8e1a9967a4dc9);
    }

    #[test]
    fn changed_source_bytes_do_not_pass_the_frozen_digest() {
        let path=std::env::temp_dir().join(format!("qr-t43-source-{}",uuid::Uuid::new_v4()));
        let digest=wire::sha256(b"ABC");
        fs::write(&path,b"ABC").unwrap();
        assert_eq!(known(&path,&digest,3).unwrap(),b"ABC");
        fs::write(&path,b"ABD").unwrap();
        assert!(known(&path,&digest,3).is_err());
        fs::remove_file(path).unwrap();
    }
}
