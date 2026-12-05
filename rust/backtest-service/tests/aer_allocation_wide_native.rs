#![cfg(windows)]

#[path = "../src/metrics.rs"] mod metrics;
#[path = "../src/aer_blas.rs"] mod aer_blas;
#[path = "../src/aer_selector.rs"] mod aer_selector;

use aer_selector::{Bond, Rule};
use serde_json::Value;
use std::{collections::BTreeMap, path::Path};

fn number(value: &Value) -> f64 {
    f64::from_bits(u64::from_str_radix(value.as_str().unwrap(), 16).unwrap())
}

fn synthetic(mut state: u64, width: usize) -> Vec<Vec<f64>> {
    (0..63).map(|_| (0..width).map(|_| {
        state = state.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        ((state >> 11) as f64) * (1.0 / (1_u64 << 53) as f64) - 0.5
    }).collect()).collect()
}

#[test]
#[ignore = "requires the pinned native OpenBLAS DLL"]
fn wide_allocations_match_frozen_python_targets() {
    let path = std::env::var("QR_AER_BLAS_LIBRARY").expect("pinned OpenBLAS path required");
    let blas = aer_blas::AerBlas::load(Path::new(&path)).unwrap();
    let risk: Value = serde_json::from_slice(include_bytes!("aer_blas_fixture.json")).unwrap();
    let expected: Value = serde_json::from_slice(include_bytes!("aer_allocation_wide_fixture.json")).unwrap();
    assert_eq!(risk["returns_sha256"], expected["source_sha256"]);
    let codes = expected["codes"].as_array().unwrap().iter()
        .map(|v| v.as_str().unwrap().to_owned()).collect::<Vec<_>>();
    let observed = codes.iter().map(|code| (code.clone(), vec![true; 63])).collect::<BTreeMap<_,_>>();
    for case in expected["cases"].as_array().unwrap() {
        let name = case["source_case"].as_str().unwrap();
        let source = risk["cases"].as_array().unwrap().iter().find(|s| s["name"] == name).unwrap();
        let rows = match source["seed"].as_u64() {
            Some(seed) => synthetic(seed, codes.len()),
            None => source["rows_bits"].as_array().unwrap().iter().map(|row|
                row.as_array().unwrap().iter().map(number).collect()).collect(),
        };
        let base = case["base_bits"].as_array().unwrap().iter().map(number).collect::<Vec<_>>();
        for (key, rule) in [("duration", Rule::Duration), ("style", Rule::Style)] {
            let result = aer_selector::allocate(&blas, aer_blas::RiskLayout::ColumnContiguous,
                rule, &codes, &base, &rows, &observed, Bond::TenYear).unwrap();
            let want = &case["rules"][key];
            assert!(result.ready, "{name} {key}");
            assert_eq!(format!("{:016x}",result.base_variance.unwrap().to_bits()),
                want["base_variance"].as_str().unwrap(), "{name} {key} base variance");
            for (role, values) in want["outputs"].as_object().unwrap() {
                let got = result.targets.get(role.as_str()).unwrap();
                let golden = values.as_array().unwrap();
                for (index, (actual, desired)) in got.iter().zip(golden).enumerate() {
                    assert_eq!(format!("{:016x}", actual.to_bits()), desired.as_str().unwrap(),
                        "{name} {key} {role} column {index}");
                }
            }
        }
    }
}
