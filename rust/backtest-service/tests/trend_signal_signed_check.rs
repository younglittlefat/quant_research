//! Engineering-only full-formation comparison to signed historical targets.
//! This executes signals only: it does not form orders or run a cash account.
//! The calculation uses the same Rust signal formula as replay and therefore
//! is not a second independent Rust implementation.
#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/trend_base.rs"] mod trend_base;
#[path = "../src/trend_signal.rs"] mod trend_signal;
#[path = "../src/trend_signal_cluster.rs"] mod trend_signal_cluster;
#[path = "../src/trend_signal_components.rs"] mod trend_signal_components;
#[path = "../src/trend_signal_csv.rs"] mod trend_signal_csv;
#[path = "../src/trend_signal_formation.rs"] mod trend_signal_formation;
#[path = "../src/trend_signal_momentum.rs"] mod trend_signal_momentum;
#[path = "../src/trend_signal_rolling.rs"] mod trend_signal_rolling;
#[path = "../src/trend_signal_source.rs"] mod trend_signal_source;
#[path = "../src/trend_signal_volatility.rs"] mod trend_signal_volatility;

use chrono::NaiveDate;
use serde::Deserialize;
use serde_json::{json, Value};
use std::{collections::BTreeMap, fs::{self, OpenOptions}, io::{Read, Write}, path::{Path, PathBuf}, time::Instant};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Row { date: String, weights: Vec<f64> }

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Input {
    schema: String,
    cohort: String,
    quotes_path: String,
    events_path: String,
    runtime_path: String,
    symbols: Vec<String>,
    expected: BTreeMap<String, Vec<Row>>,
}

fn env(name: &str) -> String { std::env::var(name).unwrap_or_else(|_| panic!("missing {name}")) }

#[test]
#[ignore = "requires frozen signed target evidence and source paths"]
fn compare_all_signed_formations() {
    let started = Instant::now();
    let input_path = env("QR_TREND_SIGNAL_CHECK_INPUT");
    const MAX_INPUT: u64 = 64*1024*1024;
    let file = fs::File::open(input_path).expect("missing signed-target input");
    let mut raw = Vec::new();
    file.take(MAX_INPUT+1).read_to_end(&mut raw).expect("cannot read signed-target input");
    assert!(raw.len() as u64 <= MAX_INPUT, "signed-target input exceeds engineering limit");
    let digest = env("QR_TREND_SIGNAL_CHECK_INPUT_SHA");
    assert!(wire::digest(&digest) && wire::sha256(&raw) == digest, "target input digest differs");
    let input: Input = serde_json::from_value(wire::parse(&raw).expect("invalid target input JSON"))
        .expect("invalid signed-target input structure");
    assert_eq!(input.schema, "qr-trend62-signed-target-input-v1");
    assert!(input.symbols.iter().map(String::as_str).eq(trend_signal_formation::SYMBOLS));
    let roles = [
        ("candidate", trend_signal::Role::ConsensusTransfer),
        ("control:cash", trend_signal::Role::Cash),
        ("control:direct_parent", trend_signal::Role::DirectParent),
        ("control:simple_transfer", trend_signal::Role::SimpleTransfer),
        ("control:state_parent", trend_signal::Role::StateParent),
    ];
    assert_eq!(input.expected.len(), roles.len());
    let input_time = started.elapsed().as_secs_f64();
    let source = trend_signal_source::load(Path::new(&input.quotes_path), Path::new(&input.events_path),
                                           Path::new(&input.runtime_path), &input.cohort)
        .expect("source or cohort verification failed");
    let source_time = started.elapsed().as_secs_f64() - input_time;
    let formation_start = Instant::now();
    let mut results = serde_json::Map::new();
    let mut mismatches = 0usize;
    let mut failures = Vec::<Value>::new();
    let days = &source.sessions[..source.sessions.len()-1];
    for (role, _) in roles {
        let rows = input.expected.get(role).expect("missing signed target role");
        assert_eq!(rows.len(), days.len(), "role has missing/extra formation dates");
        assert!(rows.iter().zip(days).all(|(row, day)| row.date == *day && row.weights.len() == 20
            && row.weights.iter().all(|v| v.is_finite() && *v >= 0.0)), "invalid expected target grid");
        results.insert(role.to_owned(), json!({"checked":0,"mismatches":0}));
    }
    let mut counts = BTreeMap::<&str, (usize, usize)>::new();
    for (i, date) in days.iter().enumerate() {
        let day = NaiveDate::parse_from_str(date, "%Y-%m-%d").expect("invalid session date");
        let formed = match trend_signal_formation::prepare_day(&source.series, day) {
            Ok(value) => value,
            Err(error) => {
                mismatches += 1;
                failures.push(json!({"day":date,"formation_error":error}));
                continue;
            }
        };
        for (name, role) in roles {
            let actual = match formed.candidate(role) {
                Ok(value) => value.target,
                Err(error) => {
                    mismatches += 1;
                    failures.push(json!({"day":date,"role":name,"error":error}));
                    continue;
                }
            };
            let wanted = &input.expected[name][i].weights;
            let counter = counts.entry(name).or_default();
            for ((symbol, actual), expected) in input.symbols.iter().zip(actual).zip(wanted) {
                counter.0 += 1;
                if actual.to_bits() != expected.to_bits() {
                    counter.1 += 1;
                    mismatches += 1;
                    failures.push(json!({"day":date,"role":name,"symbol":symbol,
                        "actual_f64_bits":format!("{:016x}",actual.to_bits()),
                        "expected_f64_bits":format!("{:016x}",expected.to_bits())}));
                }
            }
        }
    }
    for (name, _) in roles {
        let (checked, differences) = counts.get(name).copied().unwrap_or_default();
        results.insert(name.to_owned(), json!({"checked":checked,"mismatches":differences}));
        if checked != days.len()*20 { mismatches += 1; }
    }
    let formation_time = formation_start.elapsed().as_secs_f64();
    let output = PathBuf::from(env("QR_TREND_SIGNAL_CHECK_OUTPUT"));
    let root = fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205"))
        .expect("engineering root missing");
    let parent = fs::canonicalize(output.parent().expect("output has no parent"))
        .expect("engineering output parent missing");
    assert!(parent.starts_with(&root), "output is outside isolated engineering root");
    let report = json!({"schema":"qr-trend62-signed-target-comparison-v1",
        "status":if mismatches == 0 {"passed"} else {"failed"}, "cohort":input.cohort,
        "input_sha256":digest,"input_bytes":raw.len(),"formation_dates":days.len(),
        "by_role":results,"mismatches":mismatches,"differences":failures,
        "seconds":{"input_validation":input_time,"source_verification_and_decode":source_time,
                   "formation_and_comparison":formation_time},
        "limitations":["shares Rust signal formulas with account replay",
                       "signed historical targets used only as expected outputs",
                       "not independent Rust rederivation, PIT certification, a cash account or signed result"]});
    let mut target = OpenOptions::new().write(true).create_new(true).open(output)
        .expect("comparison output exists or cannot be created");
    target.write_all(serde_json::to_string(&report).unwrap().as_bytes()).unwrap();
    target.write_all(b"\n").unwrap();
    assert_eq!(mismatches, 0, "signed target comparison differs");
}
