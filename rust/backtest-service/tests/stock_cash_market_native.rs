#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/stock_cash_account.rs"]
mod stock_cash_account;
#[path = "../src/dividend_definition.rs"]
mod dividend_definition;
#[path = "../src/stock_cash_market.rs"]
mod stock_cash_market;
#[path = "../src/trend_signal_rolling.rs"]
mod trend_signal_rolling;

use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};
use std::path::{Path, PathBuf};
use stock_cash_account::{Input, Policy, Target};
use stock_cash_market::{load_dcs_market, load_fire_historical_account, FireFrozen};

fn load(path: &Path) -> Value {
    serde_json::from_slice(&std::fs::read(path).unwrap()).unwrap()
}

#[test]
fn rejects_unregistered_account_contracts_before_reading_sources() {
    let disallowed = json!({
        "lane":"bank_fire_cashflow", "runner":"fire_reserve_reconstruction",
        "execution":{"schema":"fire_reserve_source_v1"}
    });
    let empty = FireFrozen {
        campaign_plan: b"",
        target_catalog: b"",
        market_manifest: b"",
        market: b"",
        quotes: b"",
        role_targets: b"",
    };
    assert!(load_fire_historical_account(&disallowed, empty, "candidate").is_err());
    assert!(load_dcs_market(&json!({"execution": {}}), b"", |_| panic!(
        "unapproved source read"
    ))
    .is_err());
}

fn float(value: &Value) -> f64 {
    value
        .as_f64()
        .or_else(|| value.as_str()?.parse().ok())
        .unwrap()
}

fn market_exact(input: &Input, expected: &Value) {
    assert_eq!(json!(input.sessions), expected["sessions"]);
    assert_eq!(json!(input.codes), expected["codes"]);
    let mut stocks = input.stocks.clone();
    stocks.sort();
    assert_eq!(json!(stocks), expected["stocks"]);
    let suspensions: BTreeSet<_> = input.suspensions.iter().collect();
    assert_eq!(json!(suspensions), expected["suspensions"]);
    assert_eq!(json!(input.delisted), expected["delisted"]);
    assert_eq!(json!(input.pauses), expected["pauses"]);

    let expected_actions = expected["actions"].as_array().unwrap();
    assert_eq!(input.actions.len(), expected_actions.len());
    for (actual, source) in input.actions.iter().zip(expected_actions) {
        assert_eq!(actual.event_id, source["event_id"]);
        assert_eq!(actual.ts_code, source["ts_code"]);
        assert_eq!(actual.record_date, source["record_date"]);
        assert_eq!(actual.ex_date, source["ex_date"]);
        assert_eq!(json!(actual.pay_date), source["pay_date"]);
        assert_eq!(json!(actual.pay_session), source["pay_session"]);
        assert_eq!(
            json!(actual.share_available_date),
            source["share_available_date"]
        );
        assert_eq!(
            actual.cash_per_share.as_f64().unwrap().to_bits(),
            float(&source["cash_per_share"]).to_bits()
        );
        assert_eq!(
            actual.share_ratio.to_bits(),
            float(&source["share_ratio"]).to_bits()
        );
        assert_eq!(
            actual.taxable_bonus_per_share.as_f64().unwrap().to_bits(),
            float(&source["taxable_bonus_per_share"]).to_bits()
        );
        assert_eq!(json!(actual.source_ref), source["source_ref"]);
        assert_eq!(json!(actual.distribution_type), source["distribution_type"]);
    }
    let fields = [
        "open",
        "close",
        "pre_close",
        "volume",
        "adv20",
        "up_limit",
        "down_limit",
    ];
    let mut hasher: Vec<_> = fields.iter().map(|_| Sha256::new()).collect();
    let mut columns: Vec<Vec<u8>> = fields
        .iter()
        .map(|_| Vec::with_capacity(input.codes.len() * 8))
        .collect();
    for row in &input.quotes {
        for col in &mut columns {
            col.clear();
        }
        for quote in row {
            for (data, value) in columns.iter_mut().zip([
                quote.open,
                quote.close,
                quote.pre_close,
                quote.volume,
                quote.adv20,
                quote.up_limit,
                quote.down_limit,
            ]) {
                data.extend_from_slice(&value.unwrap_or(f64::NAN).to_le_bytes());
            }
        }
        for (hash, data) in hasher.iter_mut().zip(&columns) {
            hash.update(data);
        }
    }
    let actual: BTreeMap<_, _> = fields
        .into_iter()
        .zip(
            hasher
                .into_iter()
                .map(|hash| format!("{:x}", hash.finalize())),
        )
        .collect();
    assert_eq!(json!(actual), expected["quotes"]);
}

fn json_exact(actual: &Value, expected: &Value) {
    match (actual, expected) {
        (Value::Number(a), Value::Number(b)) => {
            assert_eq!(a.as_f64().unwrap().to_bits(), b.as_f64().unwrap().to_bits())
        }
        (Value::Array(a), Value::Array(b)) => {
            assert_eq!(a.len(), b.len());
            for (a, b) in a.iter().zip(b) {
                json_exact(a, b);
            }
        }
        (Value::Object(a), Value::Object(b)) => {
            assert_eq!(a.len(), b.len());
            for (key, a) in a {
                json_exact(a, &b[key]);
            }
        }
        _ => assert_eq!(actual, expected),
    }
}

#[test]
#[ignore = "requires the verified DCS01 source paths and Python market-only reference"]
fn maps_registered_dividend_sources_without_replaying_an_account() {
    let root = PathBuf::from(std::env::var_os("STOCK_CASH_MARKET_EVIDENCE").unwrap());
    let read = |name| load(&root.join(name));
    let plan = read("dcs01-service-plan.json");
    let paths = read("dcs-paths.json");
    let definition = std::fs::read(paths["definition"].as_str().unwrap()).unwrap();
    let market = load_dcs_market(&plan, &definition, |reference| {
        Ok(std::fs::read(paths["by_sha"][&reference.sha256].as_str().unwrap()).unwrap())
    })
    .unwrap();
    json_exact(
        &serde_json::to_value(&market.history).unwrap(),
        &read("dcs-history-expected.json"),
    );
    assert_eq!(market.candidate, "DCS01");
    assert_eq!(market.rule, "relative_total_return_126");
    let input = market
        .account(
            "candidate",
            "cash_start_2020",
            "delayed",
            vec![Target {
                formation_date: "2016-01-29".into(),
                ts_code: "510880.SH".into(),
                target_weight: 1.0,
                priority: Some(0),
            }, Target {
                formation_date: "2019-12-31".into(),
                ts_code: "510880.SH".into(),
                target_weight: 1.0,
                priority: Some(0),
            }],
        )
        .unwrap();
    assert_eq!(input.targets.len(), 1);
    assert_eq!(input.targets[0].formation_date, "2019-12-31");
    market_exact(&input, &read("dcs-market-expected.json"));
    assert_eq!(input.start, "2020-01-01");
    assert_eq!(input.end, "2020-12-31");
    assert_eq!(input.delay, 2);
    assert_eq!(input.initial_cash, 1_000_000.0);
    assert!(input.dividend_income && matches!(input.policy, Policy::CoreCash));
}

#[test]
#[ignore = "requires an admitted DCS v2 plan, original definition bytes and frozen source paths"]
fn maps_registered_dividend_variant_without_replaying_an_account() {
    let root=PathBuf::from(std::env::var_os("STOCK_CASH_MARKET_EVIDENCE").unwrap());
    let paths=load(&root.join("dcs-paths.json"));
    let plan=load(Path::new(&std::env::var("QR_DCS_V2_PLAN").unwrap()));
    let definition=std::fs::read(std::env::var("QR_DCS_V2_DEFINITION").unwrap()).unwrap();
    let market=load_dcs_market(&plan,&definition,|reference| {
        Ok(std::fs::read(paths["by_sha"][&reference.sha256].as_str().unwrap()).unwrap())
    }).unwrap();
    assert_eq!(market.candidate,"DCS01-CHECK");
    assert_eq!(market.rule,"relative_total_return_126");
    assert_eq!(market.control,"static_dual_etf");
    assert_eq!(market.core_weight.to_bits(),0.70_f64.to_bits());
    json_exact(&serde_json::to_value(&market.history).unwrap(),&load(&root.join("dcs-history-expected.json")));
    let mut changed=plan.clone();
    changed["plan_revision"]=json!("0".repeat(64));
    assert!(load_dcs_market(&changed,&definition,|_| panic!("bad revision must not load sources")).is_err());
}

#[test]
#[ignore = "requires the verified FIRE v4 execution snapshot, archived targets and Python market-only reference"]
fn maps_registered_fire_sources_without_replaying_an_account() {
    let root = PathBuf::from(std::env::var_os("STOCK_CASH_MARKET_EVIDENCE").unwrap());
    let read = |name| load(&root.join(name));
    let plan = read("fire-r6-service-plan.json");
    let paths = read("fire-paths.json");
    let source = Path::new(paths["snapshot"].as_str().unwrap());
    let file = |name| std::fs::read(source.join(name)).unwrap();
    let read_bytes = |name| std::fs::read(root.join(name)).unwrap();
    let (campaign_plan, target_catalog, market_manifest, market, quotes, role_targets) = (
        read_bytes("fire-r6-original-plan.bin"),
        std::fs::read(paths["catalog"].as_str().unwrap()).unwrap(),
        file("manifest.json"),
        file("market.json"),
        file("quotes.npz"),
        read_bytes("fire-r6-source-targets.parquet"),
    );
    let input = load_fire_historical_account(
        &plan,
        FireFrozen {
            campaign_plan: &campaign_plan,
            target_catalog: &target_catalog,
            market_manifest: &market_manifest,
            market: &market,
            quotes: &quotes,
            role_targets: &role_targets,
        },
        paths["job_name"].as_str().unwrap(),
    )
    .unwrap();
    let expected = read("fire-market-expected.json");
    market_exact(&input, &expected);
    let targets = expected["targets"].as_array().unwrap();
    assert_eq!(targets.len(), input.targets.len());
    for (native, python) in input.targets.iter().zip(targets) {
        assert_eq!(native.formation_date, python["formation_date"]);
        assert_eq!(native.ts_code, python["ts_code"]);
        assert_eq!(
            native.target_weight.to_bits(),
            float(&python["target_weight"]).to_bits()
        );
    }
    assert_eq!(input.start, expected["terms"]["start"]);
    assert_eq!(input.end, expected["terms"]["end"]);
    assert_eq!(input.initial_cash, float(&expected["terms"]["capital"]));
    assert_eq!(input.cost_multiple, float(&expected["terms"]["cost"]));
    assert_eq!(
        input.delay,
        expected["terms"]["delay"].as_u64().unwrap() as usize
    );
    assert!(
        input.withdrawal && !input.dividend_income && matches!(input.policy, Policy::Formation)
    );
}
