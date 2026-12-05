//! Compare five AER255 signals with independently signed historical targets.
#![cfg(windows)]

#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/metrics.rs"] mod metrics;
#[path = "../src/aer_blas.rs"] mod aer_blas;
#[path = "../src/aer_core_signal.rs"] mod aer_core_signal;

use aer_core_signal::{Panels, Policy, Role};
use serde_json::json;
use std::{fs::{self,OpenOptions},io::Write,path::{Path,PathBuf},time::Instant};

#[test]
#[ignore = "requires signed AER255 targets and fixed source panels"]
fn compare_five_aer255_formations() {
    let raw=fs::read(std::env::var("QR_AER255_FIXTURE").unwrap()).unwrap();
    assert_eq!(wire::sha256(&raw),std::env::var("QR_AER255_FIXTURE_SHA").unwrap());
    let fixture=wire::parse(&raw).unwrap();
    assert_eq!(fixture["schema"],"qr-aer255-frozen-signal-fixture-v1");
    let input:Panels=serde_json::from_value(fixture["common"].clone()).unwrap();
    let blas=aer_blas::AerBlas::load(Path::new(&std::env::var("QR_AER_BLAS_LIBRARY").unwrap())).unwrap();
    let cases=fixture["cases"].as_array().unwrap();
    assert_eq!(cases.len(),5);
    let mut results=Vec::new();
    let mut failures=0;
    let started=Instant::now();
    for case in cases {
        let policy=match case["mechanism"].as_str().unwrap() {
            "model_participation"=>Policy::Model,
            "trend_participation"=>Policy::Trend,
            "style_leadership"=>Policy::Leadership,
            "weak_market_recovery"=>Policy::WeakMarket,
            "core_relative_risk"=>Policy::RiskShare,
            _=>panic!("unexpected AER255 mechanism"),
        };
        let now=Instant::now();
        let formed=aer_core_signal::form(&input,policy,Role::Information,
            case["window"]["start"].as_str().unwrap(),case["window"]["end"].as_str().unwrap(),&blas)
            .expect("AER255 signal formation failed");
        let actual=&formed.targets;
        let expected=case["expected"].as_array().unwrap();
        let dates=case["expected_dates"].as_array().unwrap();
        assert_eq!(actual.len(),expected.len());
        assert_eq!(actual.len(),dates.len());
        let mut differences=0usize;
        let mut first=Vec::new();
        let mut cells=0usize;
        let expected_decisions=case["expected_decisions"].as_array().unwrap().iter()
            .map(|date|date.as_str().unwrap()).collect::<Vec<_>>();
        let decision_differences = if formed.decisions.iter().map(String::as_str).collect::<Vec<_>>() == expected_decisions {0} else {1};
        for (i, (day,values)) in actual.iter().enumerate() {
            assert_eq!(day,dates[i].as_str().unwrap());
            let expected_values=expected[i].as_array().unwrap();
            assert_eq!(values.len(),expected_values.len());
            for (j,value) in values.iter().enumerate() {
                let old=expected_values[j].as_f64().unwrap();
                cells+=1;
                if value.to_bits()!=old.to_bits() {
                    differences+=1;
                    if first.len()<30 {first.push(json!({"date":day,"code":input.codes[j],
                        "actual":format!("{:016x}",value.to_bits()),"expected":format!("{:016x}",old.to_bits())}));}
                }
            }
        }
        if differences>0 || decision_differences>0 {failures+=1;}
        results.push(json!({"item":case["item"],"mechanism":case["mechanism"],"sessions":actual.len(),
            "target_values":cells,"bit_differences":differences,"decisions":formed.decisions.len(),
            "decision_differences":decision_differences,"first_differences":first,
            "seconds":now.elapsed().as_secs_f64()}));
    }
    let root=fs::canonicalize(Path::new(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")).unwrap();
    let output=PathBuf::from(std::env::var("QR_AER255_OUTPUT").unwrap());
    assert!(fs::canonicalize(output.parent().unwrap()).unwrap().starts_with(root));
    let proof=json!({"schema":"qr-aer255-signal-comparison-v1","environment":"engineering",
        "status":if failures==0 {"passed"} else {"different"},"fixture_sha256":wire::sha256(&raw),
        "results":results,"wall_seconds":started.elapsed().as_secs_f64(),
        "limitations":["candidate formation only", "Base is the frozen true Base", "no account, independent audit or service signature"]});
    let data=wire::canonical(&proof).unwrap();
    let mut file=OpenOptions::new().write(true).create_new(true).open(output).unwrap();
    file.write_all(data.as_bytes()).unwrap();
    println!("{}",data);
    assert_eq!(failures,0,"AER255 frozen target differences recorded");
}
