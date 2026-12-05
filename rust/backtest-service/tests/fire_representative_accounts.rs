//! Representative historical engineering comparisons against authenticated originals.
#![cfg(windows)]

#[path = "../src/dividend_definition.rs"]
mod dividend_definition;
#[path = "../src/parquet_output.rs"]
mod parquet_output;
#[path = "../src/stock_cash_account.rs"]
mod stock_cash_account;
#[path = "../src/stock_cash_ledger_audit.rs"]
mod stock_cash_ledger_audit;
#[path = "../src/stock_cash_market.rs"]
mod stock_cash_market;
#[path = "../src/stock_cash_tables.rs"]
mod stock_cash_tables;
#[path = "../src/trend_signal_rolling.rs"]
mod trend_signal_rolling;

use chrono::NaiveDate;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    fs,
    path::{Path, PathBuf},
    time::Instant,
};
use stock_cash_ledger_audit::TableRef;

fn digest(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

fn check(reference: &Value) -> Vec<u8> {
    let bytes = fs::read(reference["path"].as_str().unwrap()).unwrap();
    assert_eq!(reference["bytes"], bytes.len());
    assert_eq!(reference["sha256"], digest(&bytes));
    bytes
}

fn data(reference: &Value) -> Value {
    serde_json::from_slice(&check(reference)).unwrap()
}

fn path_env(name: &str) -> PathBuf {
    PathBuf::from(std::env::var_os(name).unwrap())
}

use stock_cash_account::Input;
use stock_cash_market::{
    Fire49Input, FireAmountInputs, FireNative197FormationInput as Source, FireSpecialComparison,
};

struct References<'a> {
    manifest: &'a [u8],
    market: &'a [u8],
    quotes: &'a [u8],
    lookup: &'a Value,
}

impl References<'_> {
    fn read(&self, reference: &Value) -> Result<Vec<u8>, stock_cash_market::MarketError> {
        Ok(check(&self.lookup[reference["sha256"].as_str().unwrap()]))
    }
}

fn prepare(case: &Value, refs: &References<'_>, shared: &Value) -> Input {
    let plan = data(&case["service_plan"]);
    let requested = &case["account"];
    let role = requested["role"].as_str().unwrap();
    let scenario = requested["scenario"].as_str().unwrap();
    let basis = case["basis"].as_str().unwrap();
    if matches!(
        basis,
        "rust_original_daily_inverse_risk" | "signed_target_witness"
    ) {
        let signed = check(&case["old_evidence"]["frozen_targets.parquet"]);
        let native = (basis == "rust_original_daily_inverse_risk").then(|| {
            let formation = &shared["daily"];
            let end = formation["end"].as_str().unwrap();
            let base = stock_cash_market::form_deployed_fire(
                &check(&formation["base"]),
                NaiveDate::parse_from_str(end, "%Y-%m-%d").unwrap(),
                |reference| Ok(check(reference)),
            )
            .unwrap();
            stock_cash_market::form_fire_inverse_risk(
                &base,
                refs.manifest,
                refs.market,
                refs.quotes,
                formation["source_identity"].as_str().unwrap(),
                formation["start"].as_str().unwrap(),
                end,
                2,
            )
            .unwrap()
        });
        return stock_cash_market::load_fire_special_comparison(
            &plan,
            FireSpecialComparison {
                campaign: &check(&case["campaign"]),
                market_manifest: refs.manifest,
                market: refs.market,
                quotes: refs.quotes,
                account_manifest: &check(&case["old_evidence"]["manifest.json"]),
            },
            &signed,
            native,
            |reference| refs.read(reference),
        )
        .unwrap();
    }
    let market = stock_cash_market::load_fire_native197_market(
        &plan,
        refs.manifest,
        refs.market,
        refs.quotes,
        |reference| refs.read(reference),
    )
    .unwrap();
    assert_eq!(case["item"], market.item());
    let spec = data(&case["formation"]);
    let calendar = |v: &Value| -> Vec<NaiveDate> {
        v.as_array()
            .unwrap()
            .iter()
            .map(|day| NaiveDate::parse_from_str(day.as_str().unwrap(), "%Y-%m-%d").unwrap())
            .collect()
    };
    let events = check(&spec["events"]);
    match basis {
        "rust_original_monthly_cash" => {
            let tables = [
                "balance_detail",
                "income_detail",
                "income",
                "cashflow",
                "indicator",
                "eps_supplement",
            ]
            .map(|name| check(&spec["source"]["projected"][name]));
            market
                .form_account(
                    role,
                    scenario,
                    Source::MonthlyCash {
                        annual: Fire49Input {
                            formation_calendar: &calendar(&data(&spec["calendar"])["calendar"]),
                            disclosure_calendar: &calendar(&data(&spec["disclosure_calendar"])),
                            financial: std::array::from_fn(|i| tables[i].as_slice()),
                            formation_features: &check(
                                &spec["source"]["projected"]["formation_features"],
                            ),
                        },
                        actions: &events,
                    },
                )
                .unwrap()
        }
        "rust_original_complete_annual_cash" => market
            .form_account(
                role,
                scenario,
                Source::CompleteAnnualCash {
                    features: &check(&spec["features"]),
                    actions: &events,
                },
            )
            .unwrap(),
        "rust_original_seasonal_budget" => market
            .form_account(
                role,
                scenario,
                Source::SeasonalBudget {
                    features: &check(&spec["features"]),
                    actions: &events,
                    prices: &check(&spec["prices"]),
                    calendar: &calendar(&data(&spec["market_calendar"])),
                },
            )
            .unwrap(),
        "rust_original_turnover" => {
            let data = FireAmountInputs::new(
                &check(&spec["features"]),
                &events,
                &check(&spec["prices"]),
                calendar(&data(&spec["market_calendar"])),
            )
            .unwrap();
            market
                .form_account(role, scenario, Source::Turnover(&data))
                .unwrap()
        }
        _ => panic!("unknown test formation source basis"),
    }
}

fn specification() -> (String, Value) {
    let raw = fs::read(path_env("QR_FIRE_REPRESENTATIVE_SPEC")).unwrap();
    let spec_sha = digest(&raw);
    assert_eq!(
        spec_sha,
        std::env::var("QR_FIRE_REPRESENTATIVE_SPEC_SHA").unwrap()
    );
    let specification: Value = serde_json::from_slice(&raw).unwrap();
    assert_eq!(
        specification["schema"],
        "qr-fire-representative-accounts-freeze-v1"
    );
    (spec_sha, specification)
}

fn prepare_matrix(specification: &Value, cases: &[&Value]) -> Vec<Input> {
    let shared = &specification["shared"];
    let refs = References {
        manifest: &check(&shared["market_manifest"]),
        market: &check(&shared["market"]),
        quotes: &check(&shared["quotes"]),
        lookup: &shared["by_sha"],
    };
    let mut inputs = Vec::with_capacity(cases.len());
    for case in cases {
        let start = Instant::now();
        let input = prepare(case, &refs, shared);
        println!(
            "{} {} targets={} prepared_seconds={:.3}",
            case["item"],
            case["basis"],
            input.targets.len(),
            start.elapsed().as_secs_f64()
        );
        inputs.push(input);
    }
    inputs
}

#[test]
#[ignore = "requires frozen real inputs, forms targets only and does not fund"]
fn prepares_seven_representative_fire_inputs() {
    let (_, spec) = specification();
    let only = std::env::var("QR_FIRE_REPRESENTATIVE_PREPARE_ONLY").ok();
    let cases: Vec<_> = spec["cases"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|case| only.as_deref().is_none_or(|item| case["item"] == item))
        .collect();
    assert_eq!(cases.len(), if only.is_some() { 1 } else { 7 });
    let inputs = prepare_matrix(&spec, &cases);
    for (case, input) in cases.into_iter().zip(&inputs) {
        assert_eq!(
            input.targets.len(),
            case["expected_target_rows"].as_u64().unwrap() as usize
        );
    }
}

#[test]
#[ignore = "funds seven separately frozen historical representative accounts; coordinate one execution"]
fn funds_seven_representative_fire_accounts() {
    let clock = Instant::now();
    let archive_scope = Path::new(
        r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205",
    )
    .canonicalize()
    .unwrap();
    let out = path_env("QR_FIRE_REPRESENTATIVE_OUTPUT")
        .canonicalize()
        .unwrap();
    assert_eq!(out.parent(), Some(archive_scope.as_path()));
    assert_eq!(out.read_dir().unwrap().count(), 0);
    let (spec_sha, spec) = specification();
    let cases: Vec<_> = spec["cases"].as_array().unwrap().iter().collect();
    let inputs = prepare_matrix(&spec, &cases);
    let mut audit_statuses = BTreeMap::new();
    for (case, input) in cases.into_iter().zip(inputs) {
        let item = case["item"].as_str().unwrap();
        assert!(item
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || byte == b'-'));
        let destination = out.join(item);
        fs::create_dir(&destination).unwrap();
        let run = Instant::now();
        let book =
            stock_cash_account::replay(&input).unwrap_or_else(|error| panic!("{item}: {error}"));
        let replay_seconds = run.elapsed().as_secs_f64();
        let write = Instant::now();
        let tables = stock_cash_tables::encode_book(&book, false).unwrap();
        let mut refs = BTreeMap::new();
        for (name, bytes) in tables {
            fs::write(destination.join(format!("{name}.parquet")), &bytes).unwrap();
            refs.insert(
                name.to_owned(),
                TableRef {
                    sha256: digest(&bytes),
                    bytes: bytes.len() as u64,
                },
            );
        }
        let write_seconds = write.elapsed().as_secs_f64();
        let audit_clock = Instant::now();
        let audit = stock_cash_ledger_audit::audit(&input, &destination, &refs);
        let passed = audit.is_ok();
        let receipt = json!({
            "spec_sha256":spec_sha,"original_run_id":case["original_run_id"],"original_artifact":case["original_artifact"],
            "basis":case["basis"],"account":case["account"],"tables":refs,"formation_rows":input.targets.len(),
            "replay_seconds":replay_seconds,"write_seconds":write_seconds,"audit_seconds":audit_clock.elapsed().as_secs_f64(),
            "audit":match audit {Ok(value)=>json!(value),Err(error)=>json!({"status":"failed","code":error.code,"error":error.detail})}
        });
        fs::write(
            destination.join("receipt.json"),
            serde_json::to_vec_pretty(&receipt).unwrap(),
        )
        .unwrap();
        audit_statuses.insert(item, passed);
        println!(
            "{item} written; independent audit passed={passed}; replay_seconds={replay_seconds:.3}"
        );
    }
    fs::write(out.join("matrix.json"),serde_json::to_vec_pretty(&json!({
        "spec_sha256":spec_sha,"wall_seconds":clock.elapsed().as_secs_f64(),"audits":audit_statuses
    })).unwrap()).unwrap();
    assert!(audit_statuses.values().all(|passed| *passed));
}
