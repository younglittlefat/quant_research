//! Decision checks against a frozen panel and the original signed formation.
#![cfg(windows)]

#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/dividend_search_signal.rs"] mod dividend_search_signal;

use dividend_search_signal::{Feature, select};
use serde_json::{json, Value};
use std::{collections::BTreeMap, fs::{self, OpenOptions}, io::Write, path::{Path, PathBuf}, time::Instant};

#[test]
fn ties_sector_cap_and_vacant_base_follow_original_order() {
    let rows = (1..=6).map(|i| Feature {
        code:format!("{i:06}.SZ"), sector:Some(if i == 6 { "B" } else { "A" }.to_owned()),
        price:Some(10.0), yield_ttm:Some(0.04), stable_yield:Some(0.03), adv20:Some(5_000_000.0),
        downside_rms:Some(0.01), relative_strength:Some(0.1),
    }).collect::<Vec<_>>();
    let got = select(&rows).unwrap();
    let expected = ["000001.SZ", "000002.SZ", "000003.SZ", "000004.SZ", "000006.SZ", "510880.SH"];
    for targets in got.values() {
        assert_eq!(targets.iter().map(|(code, _)| code.as_str()).collect::<Vec<_>>(), expected);
        assert_eq!(targets.last().unwrap().1, 0.75);
    }
}

#[test]
#[ignore = "requires a frozen PIT feature fixture and signed DSS reference"]
fn compare_frozen_dss_decisions() {
    let fixture = fs::read(std::env::var("QR_DSS_FEATURE_FIXTURE").unwrap()).unwrap();
    assert_eq!(wire::sha256(&fixture), std::env::var("QR_DSS_FEATURE_SHA").unwrap());
    let fixture = wire::parse(&fixture).unwrap();
    assert_eq!(fixture["schema"], "qr-dss-frozen-decision-fixture-v1");
    let formations = fixture["formations"].as_array().unwrap();
    let mut comparisons = 0usize;
    let mut differences = Vec::new();
    let started = Instant::now();
    for day in formations {
        let rows:Vec<Feature> = serde_json::from_value(day["rows"].clone()).unwrap();
        let actual = select(&rows).unwrap();
        let mut expected = BTreeMap::<String,Vec<(String,f64)>>::new();
        for row in day["expected"].as_array().unwrap() {
            let role = row["role"].as_str().unwrap().to_owned();
            let values = expected.entry(role).or_default();
            assert_eq!(row["priority"].as_u64().unwrap(), values.len() as u64);
            values.push((row["ts_code"].as_str().unwrap().to_owned(),row["target_weight"].as_f64().unwrap()));
        }
        assert_eq!(actual.len(),expected.len());
        for (role, targets) in actual {
            let original = &expected[role];
            if targets.len() != original.len() {
                differences.push(json!({"date":day["formation_date"],"role":role,"field":"length"}));
                continue;
            }
            for (index, (left, right)) in targets.iter().zip(original).enumerate() {
                comparisons += 1;
                if left.0 != right.0 || left.1.to_bits() != right.1.to_bits() {
                    differences.push(json!({"date":day["formation_date"],"role":role,"index":index,
                        "actual":left,"expected":right}));
                }
            }
        }
    }
    let root = fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")).unwrap();
    let output = PathBuf::from(std::env::var("QR_DSS_DECISION_OUTPUT").unwrap());
    assert!(fs::canonicalize(output.parent().unwrap()).unwrap().starts_with(root));
    let proof = json!({"schema":"qr-dss-decision-comparison-v1", "environment":"engineering",
        "status":if differences.is_empty() {"passed"} else {"different"},
        "fixture_sha256":wire::sha256(&fs::read(std::env::var("QR_DSS_FEATURE_FIXTURE").unwrap()).unwrap()),
        "formations":formations.len(), "target_rows":comparisons, "differences":differences,
        "wall_seconds":started.elapsed().as_secs_f64(),
        "limitations":["input PIT panel is an old frozen intermediate", "not raw signal or service signing"]});
    let raw = wire::canonical(&proof).unwrap();
    let mut file = OpenOptions::new().write(true).create_new(true).open(output).unwrap();
    file.write_all(raw.as_bytes()).unwrap();
    println!("{}",raw);
    assert_eq!(proof["status"],Value::String("passed".to_owned()));
}
