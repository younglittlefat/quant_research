//! Ignored engineering check: observed Source85 bars to TREND62 formations.
//! Run explicitly with two NAS paths in QR_TREND62_FORM_INPUT/OUTPUT.
//! It never executes funds or writes a service result.

#[path = "../src/trend_base.rs"] mod trend_base;
#[path = "../src/trend_signal.rs"] mod trend_signal;
#[path = "../src/trend_signal_cluster.rs"] mod trend_signal_cluster;
#[path = "../src/trend_signal_components.rs"] mod trend_signal_components;
#[path = "../src/trend_signal_csv.rs"] mod trend_signal_csv;
#[path = "../src/trend_signal_formation.rs"] mod trend_signal_formation;
#[path = "../src/trend_signal_momentum.rs"] mod trend_signal_momentum;
#[path = "../src/trend_signal_rolling.rs"] mod trend_signal_rolling;
#[path = "../src/trend_signal_volatility.rs"] mod trend_signal_volatility;

use chrono::{Duration, NaiveDate};
use serde_json::{json, Value};
use std::{collections::BTreeMap, fs::{self, OpenOptions}, io::{Cursor, Read, Write}, path::Path};

fn bytes<const N: usize>(r: &mut Cursor<&[u8]>) -> Result<[u8; N], String> {
    let mut value = [0; N];
    r.read_exact(&mut value).map_err(|_| "truncated input".to_owned())?;
    Ok(value)
}
fn u32v(r: &mut Cursor<&[u8]>) -> Result<u32, String> { Ok(u32::from_le_bytes(bytes(r)?)) }
fn i32v(r: &mut Cursor<&[u8]>) -> Result<i32, String> { Ok(i32::from_le_bytes(bytes(r)?)) }
fn u64v(r: &mut Cursor<&[u8]>) -> Result<u64, String> { Ok(u64::from_le_bytes(bytes(r)?)) }
fn float(r: &mut Cursor<&[u8]>) -> Result<f64, String> { Ok(f64::from_bits(u64v(r)?)) }
fn date(day: i32) -> Result<NaiveDate, String> {
    NaiveDate::from_ymd_opt(1970, 1, 1).unwrap().checked_add_signed(Duration::days(day as i64))
        .ok_or_else(|| "invalid date".into())
}
fn opt_bits(value: Option<f64>) -> u64 { value.map_or(u64::MAX, f64::to_bits) }
fn flag(value: Option<bool>) -> u8 { match value { None => 2, Some(false) => 0, Some(true) => 1 } }

#[derive(Clone)]
struct Expected {
    intent: [u8; 3], events: [i8; 3], sigma: u64, score: u64, cluster: i32,
    targets: [u64; 5],
}

fn check() -> Result<Value, String> {
    let path = std::env::var_os("QR_TREND62_FORM_INPUT").ok_or("missing input path")?;
    let raw = fs::read(Path::new(&path)).map_err(|e| e.to_string())?;
    let mut rd = Cursor::new(raw.as_slice());
    if &bytes::<8>(&mut rd)? != b"QR62SIG2" { return Err("invalid input schema".into()); }
    let assets_count = u32v(&mut rd)? as usize;
    if assets_count != 20 { return Err("expected frozen twenty-asset universe".into()); }
    let mut names = Vec::new();
    let mut series = Vec::<trend_signal_formation::ObservedSeries>::new();
    for _ in 0..assets_count {
        let length = u32v(&mut rd)? as usize;
        if length == 0 || length > 64 { return Err("invalid symbol".into()); }
        let mut name = vec![0; length];
        rd.read_exact(&mut name).map_err(|e| e.to_string())?;
        let name = String::from_utf8(name).map_err(|e| e.to_string())?;
        names.push(name.clone());
        let count = u32v(&mut rd)? as usize;
        if count > 10_000 { return Err("invalid source row count".into()); }
        let mut bars = Vec::with_capacity(count);
        for _ in 0..count {
            let day = date(i32v(&mut rd)?)?;
            let open = float(&mut rd)?;
            let high = float(&mut rd)?;
            let low = float(&mut rd)?;
            let close = float(&mut rd)?;
            let volume = float(&mut rd)?;
            let factor = float(&mut rd)?;
            bars.push(trend_signal_formation::ObservedBar { day, open, high, low, close, volume, adj_factor: factor });
        }
        series.push(trend_signal_formation::ObservedSeries { symbol: name, bars });
    }
    let count = u32v(&mut rd)? as usize;
    if count == 0 || count > 10 { return Err("invalid formation count".into()); }
    let mut expected_days = Vec::new();
    for _ in 0..count {
        let day = date(i32v(&mut rd)?)?;
        let mut expected = Vec::new();
        for _ in 0..assets_count {
            let intent = bytes::<3>(&mut rd)?;
            let e = bytes::<3>(&mut rd)?;
            let events = [e[0] as i8, e[1] as i8, e[2] as i8];
            let sigma = u64v(&mut rd)?;
            let score = u64v(&mut rd)?;
            let cluster = i32v(&mut rd)?;
            let targets = [u64v(&mut rd)?, u64v(&mut rd)?, u64v(&mut rd)?, u64v(&mut rd)?, u64v(&mut rd)?];
            expected.push(Expected { intent, events, sigma, score, cluster, targets });
        }
        expected_days.push((day, expected));
    }
    if rd.position() as usize != raw.len() { return Err("trailing input bytes".into()); }

    let roles = [trend_signal::Role::StateParent, trend_signal::Role::DirectParent,
                 trend_signal::Role::ConsensusTransfer, trend_signal::Role::SimpleTransfer,
                 trend_signal::Role::Cash];
    let mut counts = BTreeMap::<String, usize>::new();
    let mut first = Vec::<Value>::new();
    let mut checks = 0usize;
    for (day, expected) in &expected_days {
        let formed = trend_signal_formation::prepare_day(&series, *day).map_err(str::to_owned)?;
        let assets = &formed.assets;
        let all_events = &formed.base_events;
        let mut targets = Vec::new();
        for role in roles { targets.push(formed.candidate(role).map_err(str::to_owned)?.target); }
        let mut compare = |field: &str, i: usize, actual: u64, wanted: u64| {
            checks += 1;
            if actual != wanted {
                *counts.entry(field.to_owned()).or_default() += 1;
                if first.len() < 40 {
                    first.push(json!({"day": day.to_string(), "symbol": names[i], "field": field,
                                      "actual_bits": format!("{actual:016x}"), "expected_bits": format!("{wanted:016x}")}));
                }
            }
        };
        for i in 0..assets_count {
            for c in 0..3 {
                compare(&format!("intent_{c}"), i, flag(assets[i].intent[c]) as u64, expected[i].intent[c] as u64);
                compare(&format!("event_{c}"), i, all_events[i][c] as i64 as u64, expected[i].events[c] as i64 as u64);
            }
            compare("sigma", i, opt_bits(assets[i].sigma), expected[i].sigma);
            compare("score", i, opt_bits(assets[i].score), expected[i].score);
            compare("cluster", i, assets[i].cluster.map_or(-1, |c| c) as i64 as u64, expected[i].cluster as i64 as u64);
            for role in 0..5 {
                compare(&format!("target_{role}"), i, targets[role][i].to_bits(), expected[i].targets[role]);
            }
        }
    }
    let mismatches: usize = counts.values().sum();
    Ok(json!({"schema":"qr-trend62-formation-check-v1", "status":if mismatches==0 {"passed"} else {"failed"},
        "formation_days":expected_days.iter().map(|x| x.0.to_string()).collect::<Vec<_>>(),
        "assets":assets_count, "checks":checks, "mismatches":mismatches,
        "mismatch_counts":counts, "first_differences":first}))
}

#[test]
#[ignore = "requires SHA-bound real source fixture and isolated NAS output"]
fn verify_real_formations() {
    let output = std::env::var_os("QR_TREND62_FORM_OUTPUT").expect("missing output path");
    let result = match std::panic::catch_unwind(check) {
        Ok(Ok(result)) => result,
        Ok(Err(error)) => json!({"schema":"qr-trend62-formation-check-v1","status":"error","error":error}),
        Err(_) => json!({"schema":"qr-trend62-formation-check-v1","status":"error","error":"panic"}),
    };
    let mut file = OpenOptions::new().write(true).create_new(true).open(Path::new(&output)).unwrap();
    serde_json::to_writer(&mut file, &result).unwrap();
    file.write_all(b"\n").unwrap();
    file.sync_all().unwrap();
    assert_eq!(result["status"], "passed", "real formation check did not pass");
}
