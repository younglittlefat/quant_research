#[path = "../src/metrics.rs"] mod metrics;
#[path = "../src/aer_blas.rs"] mod aer_blas;
#[path = "../src/aer_selector.rs"] mod aer_selector;

use aer_selector::{Bond, Style};
use serde_json::Value;

fn values(v: &Value) -> Vec<f64> { v.as_array().unwrap().iter().map(|n| n.as_f64().unwrap()).collect() }
fn bits(v: f64) -> String { format!("{:016x}", v.to_bits()) }

#[test]
fn frozen_python_selectors_match_f64_bits_and_decisions() {
    let fixture: Value = serde_json::from_slice(include_bytes!("aer_selector_fixture.json")).unwrap();
    assert_eq!(fixture["source_sha256"], "2bbb9c3afa1cbffe1b01b993047f232965724729c0686db7e66d0e74b71e1e59");
    let five = values(&fixture["history"]["five"]);
    let ten = values(&fixture["history"]["ten"]);
    let growth = values(&fixture["history"]["growth"]);
    let dividend = values(&fixture["history"]["dividend"]);
    for case in fixture["cases"].as_array().unwrap() {
        let name = case["name"].as_str().unwrap();
        let facts = &case["facts"];
        if name.starts_with("duration-") {
            let current = if case["current"] == Bond::FiveYear.symbol() { Bond::FiveYear } else { Bond::TenYear };
            let result = aer_selector::duration(&five, &ten, case["gross"].as_f64().unwrap(), current).unwrap();
            assert_eq!(result.selected.symbol(), case["selected"].as_str().unwrap(), "{name}");
            assert_eq!(result.matched.symbol(), facts["parent"].as_str().unwrap(), "{name}");
            assert_eq!(result.switch, facts["switch"].as_bool().unwrap(), "{name}");
            assert_eq!(bits(result.five_drawdown), facts["bond5_drawdown63"].as_str().unwrap(), "{name}");
            assert_eq!(bits(result.ten_drawdown), facts["bond10_drawdown63"].as_str().unwrap(), "{name}");
            if facts["cost_hurdle"] == "inf" { assert_eq!(result.cost_hurdle, f64::INFINITY); }
            else { assert_eq!(bits(result.cost_hurdle), facts["cost_hurdle"].as_str().unwrap(), "{name}"); }
        } else {
            let other = if case["same_history"] == true { &growth } else { &dividend };
            let result = aer_selector::style(&growth, other).unwrap();
            assert_eq!(result.selected.symbol(), facts["selected"].as_str().unwrap(), "{name}");
            assert_eq!(bits(result.growth_volatility), facts["growth_vol20"].as_str().unwrap(), "{name}");
            assert_eq!(bits(result.dividend_volatility), facts["dividend_vol20"].as_str().unwrap(), "{name}");
            if case["same_history"] == true { assert_eq!(result.selected, Style::Growth); }
        }
    }
}

#[test]
fn malformed_risk_windows_fail_before_selection() {
    assert!(aer_selector::duration(&[0.0; 62], &[0.0; 63], 1.0, Bond::TenYear).is_err());
    assert!(aer_selector::duration(&[0.0; 63], &[0.0; 63], -1.0, Bond::TenYear).is_err());
    let mut bad = [0.0; 63]; bad[10] = f64::NAN;
    assert!(aer_selector::style(&bad, &[0.0; 63]).is_err());
}

#[test]
#[ignore = "requires the pinned native OpenBLAS DLL"]
fn frozen_python_risk_ready_allocations_match() {
    use std::collections::BTreeMap;
    let library = std::env::var("QR_AER_BLAS_LIBRARY").expect("pinned OpenBLAS path required");
    let blas = aer_blas::AerBlas::load(std::path::Path::new(&library)).unwrap();
    let fixture: Value = serde_json::from_slice(include_bytes!("aer_allocation_fixture.json")).unwrap();
    assert_eq!(fixture["source_sha256"], "2bbb9c3afa1cbffe1b01b993047f232965724729c0686db7e66d0e74b71e1e59");
    for (name, rule) in [("duration",aer_selector::Rule::Duration),("style",aer_selector::Rule::Style)] {
        let c = &fixture["cases"][name];
        let codes = c["codes"].as_array().unwrap().iter().map(|v| v.as_str().unwrap().to_owned()).collect::<Vec<_>>();
        let base = values(&c["base"]);
        let returns = c["matrix"].as_array().unwrap().iter().map(values).collect::<Vec<_>>();
        let mut observed = codes.iter().map(|c| (c.clone(),vec![true;63])).collect::<BTreeMap<_,_>>();
        let result = aer_selector::allocate(&blas,aer_blas::RiskLayout::ColumnContiguous,rule,&codes,&base,&returns,&observed,Bond::TenYear).unwrap();
        assert!(result.ready, "{name}");
        assert_eq!(bits(result.base_variance.unwrap()), c["base_variance"].as_str().unwrap(), "{name}");
        for (role, expected) in c["outputs"].as_object().unwrap() {
            let actual = result.targets.get(role.as_str()).unwrap();
            assert_eq!(actual.iter().map(|v|bits(*v)).collect::<Vec<_>>(),
                expected.as_array().unwrap().iter().map(|v|v.as_str().unwrap().to_owned()).collect::<Vec<_>>(),
                "{name} {role}");
        }
        observed.get_mut(&codes[0]).unwrap()[0] = false;
        let fallback = aer_selector::allocate(&blas,aer_blas::RiskLayout::ColumnContiguous,rule,&codes,&base,&returns,&observed,Bond::TenYear).unwrap();
        assert!(!fallback.ready);
        assert!(fallback.targets.values().all(|target| target == &base));
        assert_eq!(fallback.selected_bond,Bond::TenYear);
    }
}
