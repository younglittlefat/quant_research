//! Read-only T43 formation; never starts a financial account.
#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/metrics.rs"] mod metrics;
#[path = "../src/aer_blas.rs"] mod aer_blas;
#[path = "../src/trend_signal_rolling.rs"] mod trend_signal_rolling;
#[path = "../src/trend_signal_t43.rs"] mod trend_signal_t43;

use serde_json::{json, Value};
use std::{fs,path::Path};

fn env(name: &str) -> String { std::env::var(name).unwrap_or_else(|_| panic!("missing {name}")) }

fn scalar(differences: &mut Vec<Value>, path: String, expected: &Value, actual: Option<f64>) {
    let old = expected.as_u64();
    let new = actual.map(f64::to_bits);
    if (expected.is_null() && new.is_some()) || (!expected.is_null() && old != new) {
        differences.push(json!({"path":path,"expected_bits":expected,"actual_bits":new}));
    }
}

#[test]
#[ignore = "compares frozen T43 source and already-signed formation targets; no account"]
fn compare_frozen_t43_targets() {
    let frozen_raw = fs::read(env("QR_T43_SIGNAL_FREEZE")).unwrap();
    assert_eq!(wire::sha256(&frozen_raw),env("QR_T43_SIGNAL_FREEZE_SHA"));
    let frozen = wire::parse(&frozen_raw).unwrap();
    let oracle_raw = fs::read(env("QR_T43_SIGNAL_ORACLE")).unwrap();
    assert_eq!(wire::sha256(&oracle_raw),env("QR_T43_SIGNAL_ORACLE_SHA"));
    let oracle = wire::parse(&oracle_raw).unwrap();
    assert_eq!(oracle["freeze"]["sha256"],env("QR_T43_SIGNAL_FREEZE_SHA"));
    let path = |key: &str| frozen["source_refs"][key]["path"].as_str().unwrap().to_owned();
    let market = trend_signal_t43::load_frozen(Path::new(&path("quotes")),Path::new(&path("runtime")),
                                                Path::new(&path("admission"))).expect("source rejected");
    let blas = aer_blas::AerBlas::load(Path::new(&env("QR_T43_SIGNAL_BLAS"))).expect("BLAS rejected");
    let mut differences = Vec::new();
    let mut target_values = 0usize;
    for (name,arm) in [("trend",trend_signal_t43::Arm::Trend),("cash",trend_signal_t43::Arm::Cash),
                       ("no_trend",trend_signal_t43::Arm::NoTrend)] {
        let formed = trend_signal_t43::form(&market,arm,&blas).expect("formation rejected");
        if name == "trend" {
            let cutoff = formed.decisions[3].date;
            let altered = trend_signal_t43::perturb_after(&market,cutoff);
            let recalculated = trend_signal_t43::form(&altered,arm,&blas).expect("future perturbation rejected");
            for (before,after) in formed.decisions.iter().zip(&recalculated.decisions)
                .filter(|(before,_)| before.date <= cutoff) {
                if before.selected != after.selected || before.target.map(f64::to_bits) != after.target.map(f64::to_bits) {
                    differences.push(json!({"path":format!("/future_invariance/{}",before.date),
                        "error":"future price change altered a prior formation"}));
                }
            }
        }
        let trace = oracle["trace"].as_array().unwrap().iter().find(|v| v["arm"] == name).unwrap();
        let rows = trace["days"].as_array().unwrap();
        assert_eq!(rows.len(),formed.decisions.len());
        for (index,(expected,actual)) in rows.iter().zip(&formed.decisions).enumerate() {
            assert_eq!(expected["date"],actual.date.to_string());
            for col in 0..7 {
                let prefix = format!("/{name}/{index}/{col}");
                if expected["selected"][col].as_bool() != Some(actual.selected[col]) {
                    differences.push(json!({"path":format!("{prefix}/selected"),
                        "expected":expected["selected"][col],"actual":actual.selected[col]}));
                }
                scalar(&mut differences,format!("{prefix}/sigma"),&expected["sigma_bits"][col],actual.sigma[col]);
                scalar(&mut differences,format!("{prefix}/momentum"),&expected["momentum_bits"][col],actual.momentum[col]);
                scalar(&mut differences,format!("{prefix}/target"),&expected["target_bits"][col],Some(actual.target[col]));
            }
            let expected_raw = expected["raw_bits"].as_array();
            let expected_cov = expected["covariance_bits"].as_array();
            if expected_raw.map_or(0,Vec::len) != actual.raw.len() ||
                expected_cov.map_or(0,Vec::len).pow(2) != actual.covariance.len() {
                differences.push(json!({"path":format!("/{name}/{index}/risk_dimensions"),
                    "expected_raw":expected_raw.map(Vec::len),"actual_raw":actual.raw.len(),
                    "expected_cov":expected_cov.map(Vec::len),"actual_cov":actual.covariance.len()}));
            } else if let (Some(raw),Some(cov)) = (expected_raw,expected_cov) {
                for (j,value) in actual.raw.iter().enumerate() {
                    scalar(&mut differences,format!("/{name}/{index}/raw/{j}"),&raw[j],Some(*value));
                }
                for (j,value) in actual.covariance.iter().enumerate() {
                    scalar(&mut differences,format!("/{name}/{index}/covariance/{j}"),
                        &cov[j/actual.raw.len()][j%actual.raw.len()],Some(*value));
                }
            }
            scalar(&mut differences,format!("/{name}/{index}/risk"),&expected["risk_bits"],actual.risk);
        }
        for (i,(date,weights)) in formed.dates.iter().zip(&formed.targets).enumerate() {
            let expected = &rows[(i/20).min(rows.len()-1)];
            if i%20 == 0 && i+1 < formed.dates.len() { assert_eq!(expected["date"],date.to_string()); }
            for col in 0..7 {
                scalar(&mut differences,format!("/{name}/grid/{i}/{col}"),
                    &expected["target_bits"][col],Some(weights[col]));
                target_values += 1;
            }
        }
    }
    println!("{}",json!({"schema":"qr-t43-rust-formation-comparison-v1",
        "status":if differences.is_empty() {"matched"} else {"different"},
        "source_freeze_sha256":env("QR_T43_SIGNAL_FREEZE_SHA"),
        "python_oracle_sha256":env("QR_T43_SIGNAL_ORACLE_SHA"),
        "target_values":target_values,"future_perturbation":"checked", "differences":differences}));
    assert!(differences.is_empty(),"full differences were printed above");
}
