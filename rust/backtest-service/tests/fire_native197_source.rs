//! Source-only frozen FIRE validation. No cohort account is executed here.
#[path = "../src/dividend_definition.rs"]
mod dividend_definition;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/parquet_output.rs"] mod parquet_output;
#[path = "../src/stock_cash_account.rs"]
mod stock_cash_account;
#[path = "../src/stock_cash_tables.rs"] mod stock_cash_tables;
#[path = "../src/stock_cash_ledger_audit.rs"]
mod stock_cash_ledger_audit;
#[path = "../src/stock_cash_market.rs"]
mod stock_cash_market;
#[path = "../src/trend_signal_rolling.rs"]
mod trend_signal_rolling;

use chrono::NaiveDate;
use serde_json::Value;
use sha2::{Digest, Sha256};
use std::{collections::BTreeMap, fs, path::PathBuf};
use stock_cash_market::{
    form_fire49, form_fire54, form_fire65, form_fire66, load_fire_native197_market, Fire49Input,
    FireAmountInputs, FireAmountRule,
};

fn root(key: &str) -> PathBuf {
    PathBuf::from(std::env::var_os(key).unwrap())
}

fn read(reference: &Value) -> Vec<u8> {
    let raw = fs::read(reference["path"].as_str().unwrap()).unwrap();
    assert_eq!(reference["bytes"], raw.len());
    assert_eq!(reference["sha256"], format!("{:x}", Sha256::digest(&raw)));
    raw
}

fn pinned(key: &str, digest_key: &str) -> Value {
    let raw = fs::read(root(key)).unwrap();
    assert_eq!(
        format!("{:x}", Sha256::digest(&raw)),
        std::env::var(digest_key).unwrap()
    );
    serde_json::from_slice(&raw).unwrap()
}

fn resolve_frozen(reference: &Value) -> Result<Vec<u8>, stock_cash_market::MarketError> {
    Ok(reference["path"]
        .as_str()
        .and_then(|path| fs::read(path).ok())
        .or_else(|| {
            let sha = reference["sha256"].as_str()?;
            let path = PathBuf::from(r"\\FNOS\backtesting_archive\quant_research\objects\sha256")
                .join(sha.get(..2)?)
                .join(sha.get(2..4)?)
                .join(sha);
            fs::read(path).ok()
        })
        .unwrap_or_default())
}

#[test]
#[ignore = "requires the pinned native197 six-candidate source inventory and real market snapshot"]
fn binds_six_native197_carrier_contracts() {
    let index = pinned("FIRE_NATIVE197_SIGNED", "FIRE_NATIVE197_SIGNED_SHA");
    let snapshot =
        PathBuf::from(index["FIRE49-02"]["snapshot_root"].as_str().unwrap()).join("fire");
    let manifest = fs::read(snapshot.join("manifest.json")).unwrap();
    let raw = fs::read(snapshot.join("market.json")).unwrap();
    let quotes = fs::read(snapshot.join("quotes.npz")).unwrap();
    for (item, sample) in index.as_object().unwrap() {
        let approved: Value = serde_json::from_slice(&read(&sample["plan"])).unwrap();
        let market =
            load_fire_native197_market(&approved, &manifest, &raw, &quotes, resolve_frozen)
                .unwrap_or_else(|error| panic!("{item}: {error}"));
        assert_eq!(market.item(), item);
        println!("{item}: original market, carrier, identity, roles and exchange sources bound");
    }
}

#[test]
#[ignore = "requires a signed FIRE43 ledger with the real 601989 holdings; read-back only"]
fn audits_the_live_exchange_from_signed_books() {
    let index = pinned("FIRE_EXCHANGE_READBACK", "FIRE_EXCHANGE_READBACK_SHA");
    let approved: Value = serde_json::from_slice(&read(&index["plan"])).unwrap();
    let manifest = read(&index["market_manifest"]);
    let raw = read(&index["market"]);
    let quotes = read(&index["quotes"]);
    let market = stock_cash_market::load_fire43_exchange_audit_market(
        &approved,
        &manifest,
        &raw,
        &quotes,
        resolve_frozen,
    )
    .unwrap();
    let input = market
        .historical_audit_input("candidate", "normal", &read(&index["targets"]))
        .unwrap();
    let tables: BTreeMap<String, stock_cash_ledger_audit::TableRef> = index["tables"]
        .as_object()
        .unwrap()
        .iter()
        .map(|(name, reference)| {
            (
                name.clone(),
                stock_cash_ledger_audit::TableRef {
                    sha256: reference["sha256"].as_str().unwrap().to_owned(),
                    bytes: reference["bytes"].as_u64().unwrap(),
                },
            )
        })
        .collect();
    let directory = PathBuf::from(index["books"].as_str().unwrap());
    let outcome = stock_cash_ledger_audit::audit(&input, &directory, &tables);
    let report = match outcome {
        Ok(report) => {
            assert_eq!(report.exchange_rows, 9);
            serde_json::json!({"status":"passed","report":report})
        }
        Err(error) => serde_json::json!({"status":"failed","code":error.code,"error":error.detail}),
    };
    fs::write(
        root("FIRE_EXCHANGE_REPORT"),
        serde_json::to_vec_pretty(&report).unwrap(),
    )
    .unwrap();
    assert_eq!(report["status"], "passed", "{report}");
}

#[test]
#[ignore = "requires frozen FIRE49 raw-source projection and source-only Python reference"]
fn independently_forms_fire49_roles_from_annual_source() {
    let spec = pinned("FIRE49_FORMATION_SPEC", "FIRE49_FORMATION_SPEC_SHA");
    let tables: [Vec<u8>; 6] = [
        "balance_detail",
        "income_detail",
        "income",
        "cashflow",
        "indicator",
        "eps_supplement",
    ]
    .map(|name| read(&spec["source"]["projected"][name]));
    let features = read(&spec["source"]["projected"]["formation_features"]);
    let calendar: Value = serde_json::from_slice(&read(&spec["calendar"])).unwrap();
    let dates = |values: &Value| -> Vec<NaiveDate> {
        values
            .as_array()
            .unwrap()
            .iter()
            .map(|day| NaiveDate::parse_from_str(day.as_str().unwrap(), "%Y-%m-%d").unwrap())
            .collect()
    };
    let disclosure: Value = serde_json::from_slice(&read(&spec["disclosure_calendar"])).unwrap();
    let result = form_fire49(Fire49Input {
        formation_calendar: &dates(&calendar["calendar"]),
        disclosure_calendar: &dates(&disclosure),
        financial: std::array::from_fn(|i| tables[i].as_slice()),
        formation_features: &features,
    })
    .unwrap();
    compare_formed_roles(
        result,
        &spec,
        "FIRE49_FORMATION_OUTPUT",
        &["candidate", "control", "reverse", "parent"],
    );
}

#[test]
#[ignore = "requires frozen FIRE54 annual and cash input plus source-only Python reference"]
fn independently_forms_fire54_from_frozen_source() {
    let spec = pinned("FIRE54_FORMATION_SPEC", "FIRE54_FORMATION_SPEC_SHA");
    let tables: [Vec<u8>; 6] = [
        "balance_detail",
        "income_detail",
        "income",
        "cashflow",
        "indicator",
        "eps_supplement",
    ]
    .map(|name| read(&spec["source"]["projected"][name]));
    let features = read(&spec["source"]["projected"]["formation_features"]);
    let actions = read(&spec["events"]);
    let calendar: Value = serde_json::from_slice(&read(&spec["calendar"])).unwrap();
    let disclosure: Value = serde_json::from_slice(&read(&spec["disclosure_calendar"])).unwrap();
    let dates = |values: &Value| -> Vec<NaiveDate> {
        values
            .as_array()
            .unwrap()
            .iter()
            .map(|day| NaiveDate::parse_from_str(day.as_str().unwrap(), "%Y-%m-%d").unwrap())
            .collect()
    };
    let result = form_fire54(
        Fire49Input {
            formation_calendar: &dates(&calendar["calendar"]),
            disclosure_calendar: &dates(&disclosure),
            financial: std::array::from_fn(|index| tables[index].as_slice()),
            formation_features: &features,
        },
        &actions,
    )
    .unwrap();
    compare_formed_roles(
        result,
        &spec,
        "FIRE54_FORMATION_OUTPUT",
        &["candidate", "control", "reverse", "parent"],
    );
}

#[test]
#[ignore = "requires frozen FIRE65 inputs and source-only Python reference"]
fn independently_forms_fire65_from_frozen_source() {
    let spec = pinned("FIRE65_FORMATION_SPEC", "FIRE65_FORMATION_SPEC_SHA");
    let features = read(&spec["features"]);
    let actions = read(&spec["events"]);
    let result = form_fire65(&features, &actions).unwrap();
    compare_formed_roles(
        result,
        &spec,
        "FIRE65_FORMATION_OUTPUT",
        &["candidate", "control", "reverse", "parent", "extra"],
    );
}

#[test]
#[ignore = "requires frozen FIRE66 source, sampled raw closes and Python reference"]
fn independently_forms_fire66_from_frozen_source() {
    let spec = pinned("FIRE66_FORMATION_SPEC", "FIRE66_FORMATION_SPEC_SHA");
    let features = read(&spec["features"]);
    let actions = read(&spec["events"]);
    let price_grid = read(&spec["prices"]);
    let calendar: Value = serde_json::from_slice(&read(&spec["market_calendar"])).unwrap();
    let dates: Vec<_> = calendar
        .as_array()
        .unwrap()
        .iter()
        .map(|day| NaiveDate::parse_from_str(day.as_str().unwrap(), "%Y-%m-%d").unwrap())
        .collect();
    let result = form_fire66(&features, &actions, &price_grid, &dates).unwrap();
    compare_formed_roles(
        result,
        &spec,
        "FIRE66_FORMATION_OUTPUT",
        &["candidate", "control", "reverse", "parent", "extra"],
    );
}

#[test]
#[ignore = "requires frozen native turnover and original FIRE69/FIRE70 source references"]
fn independently_forms_fire69_and_fire70_from_frozen_source() {
    let spec = pinned(
        "FIRE_AMOUNT_FORMATION_SPEC",
        "FIRE_AMOUNT_FORMATION_SPEC_SHA",
    );
    let features = read(&spec["features"]);
    let actions = read(&spec["events"]);
    let prices = read(&spec["prices"]);
    let calendar: Value = serde_json::from_slice(&read(&spec["market_calendar"])).unwrap();
    let dates: Vec<_> = calendar
        .as_array()
        .unwrap()
        .iter()
        .map(|day| NaiveDate::parse_from_str(day.as_str().unwrap(), "%Y-%m-%d").unwrap())
        .collect();
    let inputs = FireAmountInputs::new(&features, &actions, &prices, dates).unwrap();
    for (item, rule, output) in [
        (
            "FIRE69-03",
            FireAmountRule::NegativeAmountImpact,
            "FIRE69_FORMATION_OUTPUT",
        ),
        (
            "FIRE70-05",
            FireAmountRule::AmountMoveAlignment,
            "FIRE70_FORMATION_OUTPUT",
        ),
    ] {
        let result = inputs
            .form(rule)
            .unwrap_or_else(|err| panic!("{item}: {err}"));
        println!("{item} generated from frozen native observations");
        compare_formed_roles_inner(
            result,
            &serde_json::json!({"expected":spec["expected"][item]}),
            output,
            &["candidate", "control", "reverse", "parent", "extra"],
            2e-13,
        );
    }
}

fn compare_formed_roles(
    result: stock_cash_market::Fire49Formation,
    spec: &Value,
    output: &str,
    roles: &[&str],
) {
    compare_formed_roles_inner(result, spec, output, roles, 0.0);
}

fn compare_formed_roles_inner(
    result: stock_cash_market::Fire49Formation,
    spec: &Value,
    output: &str,
    roles: &[&str],
    feature_tolerance: f64,
) {
    let mut actual = serde_json::to_value(result).unwrap();
    fs::write(root(output), serde_json::to_vec_pretty(&actual).unwrap()).unwrap();
    let mut expected: Value = serde_json::from_slice(&read(&spec["expected"])).unwrap();
    for &role in roles {
        let a = actual["targets"][role].as_array_mut().unwrap();
        let e = expected["targets"][role].as_array_mut().unwrap();
        assert_eq!(a.len(), e.len());
        let target_count = a.len();
        let mut max_feature = 0.0_f64;
        for (index, (left, right)) in a.iter_mut().zip(e).enumerate() {
            for field in ["target_weight", "feature", "beta120", "circ_mv", "adv20"] {
                let observed = left.as_object_mut().unwrap().remove(field).unwrap();
                let expected = right.as_object_mut().unwrap().remove(field).unwrap();
                if field == "feature" && feature_tolerance > 0.0 {
                    if let (Some(left), Some(right)) = (observed.as_f64(), expected.as_f64()) {
                        let diff = (left - right).abs();
                        max_feature = max_feature.max(diff);
                        assert!(
                            diff <= feature_tolerance,
                            "{role} target row {index} numerical feature error {diff}"
                        );
                        continue;
                    }
                }
                assert_eq!(
                    observed.as_f64().map(f64::to_bits),
                    expected.as_f64().map(f64::to_bits),
                    "{role} target row {index} {field}"
                );
            }
            assert_eq!(left, right, "{role} target row {index}");
        }
        let a = actual["receipts"][role].as_array_mut().unwrap();
        let e = expected["receipts"][role].as_array_mut().unwrap();
        assert_eq!(a.len(), e.len());
        let mut max_diff = 0_f64;
        for (index, (left, right)) in a.iter_mut().zip(e).enumerate() {
            let x = left
                .as_object_mut()
                .unwrap()
                .remove("residual_std")
                .unwrap();
            let y = right
                .as_object_mut()
                .unwrap()
                .remove("residual_std")
                .unwrap();
            let diff = (x.as_f64().unwrap() - y.as_f64().unwrap()).abs();
            max_diff = max_diff.max(diff);
            assert!(
                diff <= 2e-13,
                "{role} receipt residual_std row {index} differs by {diff}"
            );
            assert_eq!(left, right, "{role} receipt row {index}");
        }
        println!("{role}: {target_count} target rows and {} structural receipts, maximum feature difference {max_feature:.3e} and residual_std difference {max_diff:.3e}",a.len());
    }
}
