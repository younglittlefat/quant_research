//! Read the SHA-pinned TREND62 Source85 market, actions and cohort calendar.
//!
//! This is the engineering source boundary for the one frozen example only.
//! It does not establish general plan admission, PIT certification or signing.

use bytes::Bytes;
use chrono::{Duration, NaiveDate};
use parquet::{file::reader::{FileReader, SerializedFileReader}, record::{Field, Row}};
use serde_json::Value;
use std::{collections::{BTreeMap, BTreeSet}, fs, path::Path};
use crate::{error::{Error, Result}, trend_signal_formation::{ObservedBar, ObservedSeries, SYMBOLS}, wire};

const QUOTES_SHA: &str = "2203f0eab045c84a16011854beee6fe374ed6dd01051a18c5d6823ee01799ea6";
const EVENTS_SHA: &str = "6cb77742a57d89d8c2fbbfd642d677771f8c93e78aa558fd7158c9a9cf092ae0";
const CONTINUOUS_SHA: &str = "dcc0d8cd275511297c9415c69d3c9b90587da890280ddfd9824599186302a9e5";
const ANNUAL_SHA: &str = "8926c42cf144b355bff943e3f24db1768dd3115e7f078148988631e39b71100c";

#[derive(Clone, Debug)]
pub struct SourceQuote {
    pub open: f64, pub close: f64, pub high: f64, pub low: f64, pub pre_close: f64,
    pub volume: f64, pub valuation_only: bool, pub up_limit: Option<f64>, pub down_limit: Option<f64>,
}

pub struct SourceProjection {
    pub sessions: Vec<String>,
    pub quotes: BTreeMap<String, BTreeMap<String, SourceQuote>>,
    pub series: Vec<ObservedSeries>,
    pub events: Value,
}

fn bad() -> Error { Error::bad("trend_native_source_verification_failed") }

fn read_known(path: &Path, hash: &str, size: usize) -> Result<Vec<u8>> {
    let raw = fs::read(path).map_err(|error| {
        if error.kind() == std::io::ErrorKind::NotFound && path.parent().is_some_and(|parent| parent.is_dir()) {
            Error::bad("trend_frozen_source_missing")
        } else { Error::new("trend_frozen_source_unavailable",503) }
    })?;
    if raw.len() != size || wire::sha256(&raw) != hash { return Err(Error::bad("trend_frozen_source_differs")); }
    Ok(raw)
}

fn field<'a>(row: &'a Row, name: &str) -> Result<&'a Field> {
    row.get_column_iter().find_map(|(key, value)| (key == name).then_some(value)).ok_or_else(bad)
}

fn number(row: &Row, name: &str) -> Result<f64> {
    match field(row, name)? {
        Field::Double(value) if value.is_finite() => Ok(*value),
        _ => Err(bad()),
    }
}

fn optional_number(row: &Row, name: &str) -> Result<Option<f64>> {
    match field(row, name)? {
        Field::Null => Ok(None),
        Field::Double(value) if value.is_finite() => Ok(Some(*value)),
        _ => Err(bad()),
    }
}

fn boolean(row: &Row, name: &str) -> Result<bool> {
    match field(row, name)? { Field::Bool(value) => Ok(*value), _ => Err(bad()) }
}

fn text<'a>(row: &'a Row, name: &str) -> Result<&'a str> {
    match field(row, name)? { Field::Str(value) if !value.is_empty() => Ok(value), _ => Err(bad()) }
}

fn date(row: &Row) -> Result<NaiveDate> {
    // The frozen Parquet field is timestamp[ns] and every value is midnight.
    let nanos = match field(row, "trade_date")? { Field::Long(value) => *value, _ => return Err(bad()) };
    const DAY: i64 = 86_400_000_000_000;
    if nanos % DAY != 0 { return Err(bad()); }
    NaiveDate::from_ymd_opt(1970, 1, 1).unwrap()
        .checked_add_signed(Duration::days(nanos / DAY)).ok_or_else(bad)
}

pub fn load(quotes_path: &Path, events_path: &Path, runtime_path: &Path, cohort: &str) -> Result<SourceProjection> {
    let (runtime_sha, runtime_bytes, expected_sessions) = match cohort {
        "continuous" => (CONTINUOUS_SHA, 33_957, 1665),
        "cash_start_2020" => (ANNUAL_SHA, 6939, 243),
        _ => return Err(Error::bad("unsupported_trend_native_cohort")),
    };
    let projection = project(read_known(quotes_path, QUOTES_SHA, 2_484_656)?,
        &read_known(events_path, EVENTS_SHA, 2694)?, &read_known(runtime_path, runtime_sha, runtime_bytes)?)?;
    if projection.sessions.len() != expected_sessions { return Err(bad()); }
    Ok(projection)
}

/// Service inputs are selected by an approved contract and checked against its
/// source references and trading calendar before use.
pub(crate) fn load_verified(refs: &Value, expected_sessions: &[String]) -> Result<SourceProjection> {
    let read = |key: &str| {
        let reference = &refs[key];
        let path = Path::new(wire::text(reference, "path"));
        let sha = wire::text(reference, "sha256");
        if !path.is_absolute() || !wire::digest(sha) { return Err(bad()); }
        let size = reference["bytes"].as_u64().and_then(|n| usize::try_from(n).ok()).ok_or_else(bad)?;
        read_known(path, sha, size)
    };
    let projection = project(read("quotes")?, &read("events")?, &read("runtime")?)?;
    if projection.sessions != expected_sessions { return Err(bad()); }
    Ok(projection)
}

fn project(raw: Vec<u8>, events: &[u8], runtime: &[u8]) -> Result<SourceProjection> {
    let runtime = wire::parse(runtime)?;
    let sessions: Vec<String> = runtime.get("dates").and_then(Value::as_array).ok_or_else(bad)?
        .iter().map(|v| v.as_str().filter(|s| !s.is_empty()).map(str::to_owned).ok_or_else(bad))
        .collect::<Result<_>>()?;
    if sessions.len() < 2 || !sessions.windows(2).all(|x| x[0] < x[1])
        || runtime.get("initial_cash").and_then(Value::as_f64) != Some(100_000.0)
        || sessions.iter().any(|s| NaiveDate::parse_from_str(s, "%Y-%m-%d")
            .map_or(true, |d| d.format("%Y-%m-%d").to_string() != *s))
    { return Err(bad()); }
    let session_set: BTreeSet<_> = sessions.iter().map(String::as_str).collect();
    let events = wire::parse(events)?;
    if !events.is_array() { return Err(bad()); }
    let reader = SerializedFileReader::new(Bytes::from(raw)).map_err(|_| bad())?;
    let mut quotes: BTreeMap<String, BTreeMap<String, SourceQuote>> = BTreeMap::new();
    let mut series: Vec<_> = SYMBOLS.iter().map(|s| ObservedSeries { symbol: (*s).to_owned(), bars: Vec::new() }).collect();
    let mut seen = BTreeSet::new();
    for result in reader.get_row_iter(None).map_err(|_| bad())? {
        let row = result.map_err(|_| bad())?;
        let symbol = text(&row, "ts_code")?;
        let index = SYMBOLS.iter().position(|s| *s == symbol).ok_or_else(bad)?;
        let day = date(&row)?;
        if !seen.insert((index, day)) { return Err(bad()); }
        if !boolean(&row, "source_admitted")? { continue; }
        let key = day.format("%Y-%m-%d").to_string();
        if session_set.contains(key.as_str()) {
            let quote = SourceQuote { open: number(&row, "open")?, close: number(&row, "close")?,
                high: number(&row, "high")?, low: number(&row, "low")?, pre_close: number(&row, "pre_close")?,
                volume: number(&row, "volume_shares")?, valuation_only: boolean(&row, "valuation_only")?,
                up_limit: optional_number(&row, "up_limit")?, down_limit: optional_number(&row, "down_limit")? };
            if quotes.entry(key).or_default().insert(symbol.to_owned(), quote).is_some() { return Err(bad()); }
        }
        if !matches!(field(&row, "observed_close")?, Field::Null) {
            series[index].bars.push(ObservedBar { day, open: number(&row, "observed_open")?,
                high: number(&row, "observed_high")?, low: number(&row, "observed_low")?,
                close: number(&row, "observed_close")?, volume: number(&row, "observed_vol")?,
                adj_factor: number(&row, "observed_adj_factor")? });
        }
    }
    if quotes.len() != sessions.len() || series.iter().any(|asset| asset.bars.is_empty()) { return Err(bad()); }
    for asset in &mut series {
        asset.bars.sort_by_key(|bar| bar.day);
        if !asset.bars.windows(2).all(|w| w[0].day < w[1].day) { return Err(bad()); }
    }
    Ok(SourceProjection { sessions, quotes, series, events })
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn changed_bytes_do_not_pass_the_same_declared_digest() {
        let root = if cfg!(windows) { std::path::PathBuf::from("D:/cleanup") } else { std::env::temp_dir() };
        let name = format!("qr-trend-source-{}",uuid::Uuid::new_v4());
        let path = root.join(&name);
        let expected = wire::sha256(b"ABC");
        fs::write(&path, b"ABC").unwrap();
        assert_eq!(read_known(&path, &expected, 3).unwrap(), b"ABC");
        fs::write(&path, b"ABD").unwrap();
        assert_eq!(read_known(&path, &expected, 3).unwrap_err().code,"trend_frozen_source_differs");
        fs::remove_file(&path).unwrap();
        assert_eq!(read_known(&path, &expected, 3).unwrap_err().code,"trend_frozen_source_missing");
        assert_eq!(read_known(&root.join(name).join("source"), &expected, 3).unwrap_err().code,"trend_frozen_source_unavailable");
    }
}
