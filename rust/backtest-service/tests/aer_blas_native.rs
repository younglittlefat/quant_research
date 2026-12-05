#![cfg(windows)]

#[path = "../src/metrics.rs"] mod metrics;
#[path = "../src/aer_blas.rs"] mod aer_blas;

use aer_blas::{AerBlas, RiskLayout, OPENBLAS_SHA256};
use serde_json::Value;
use sha2::{Digest, Sha256};
use std::path::Path;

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
fn rejects_a_library_with_the_wrong_digest() {
    assert!(matches!(AerBlas::load(Path::new("Cargo.toml")), Err("aer_blas_digest")));
}

#[test]
#[ignore = "requires the pinned native OpenBLAS DLL"]
fn frozen_python_covariance_and_quadratic_match() {
    let path = std::env::var("QR_AER_BLAS_LIBRARY").expect("pinned OpenBLAS path required");
    let blas = AerBlas::load(Path::new(&path)).expect("cannot load pinned OpenBLAS");
    let fixture: Value = serde_json::from_slice(include_bytes!("aer_blas_fixture.json")).unwrap();
    assert_eq!(fixture["dll_sha256"], OPENBLAS_SHA256);
    assert_eq!(fixture["returns_sha256"], "d3f5d75c2eaa770290e8d6ff362045fe74015eb3bb74da347d43334ab06f648a");
    for item in fixture["cases"].as_array().unwrap() {
        let name = item["name"].as_str().unwrap();
        let width = item["width"].as_u64().unwrap() as usize;
        let rows = match item["seed"].as_u64() {
            Some(seed) => synthetic(seed, width),
            None => item["rows_bits"].as_array().unwrap().iter().map(|r|
                r.as_array().unwrap().iter().map(number).collect()).collect(),
        };
        let layout = match item["layout"].as_str().unwrap() {
            "column" => RiskLayout::ColumnContiguous,
            "row" => RiskLayout::RowContiguous,
            _ => panic!("unexpected layout"),
        };
        let cov = blas.covariance(&rows, layout).unwrap();
        let mut hasher = Sha256::new();
        for value in &cov { hasher.update(value.to_bits().to_le_bytes()); }
        assert_eq!(hex::encode(hasher.finalize()), item["covariance_sha256"].as_str().unwrap(), "{name} covariance");
        let weights = item["weights"].as_array().unwrap().iter().map(number).collect::<Vec<_>>();
        assert_eq!(format!("{:016x}", blas.quadratic(&cov, &weights).unwrap().to_bits()),
                   item["quadratic_bits"].as_str().unwrap(), "{name} quadratic");
    }
}
