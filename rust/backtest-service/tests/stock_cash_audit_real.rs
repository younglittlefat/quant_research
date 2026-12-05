//! Read-back audit of already-persisted engineering accounts. No replay calls.
#![cfg(windows)]

#[path = "../src/dividend_core_signal.rs"]
mod dividend_core_signal;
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

use serde_json::{json, Map, Value};
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    fs,
    path::{Path, PathBuf},
    time::Instant,
};
use stock_cash_account::Input;
use stock_cash_ledger_audit::TableRef;

type Result<T> = std::result::Result<T, String>;

fn parse(bytes: &[u8]) -> Result<Value> {
    serde_json::from_slice(bytes).map_err(|err| err.to_string())
}

fn text<'a>(value: &'a Value, name: &str) -> Result<&'a str> {
    value[name]
        .as_str()
        .filter(|text| !text.is_empty())
        .ok_or_else(|| format!("missing {name}"))
}

fn read_file(path: &Path) -> Result<Vec<u8>> {
    fs::read(path).map_err(|err| format!("{}: {err}", path.display()))
}

fn sha(raw: &[u8]) -> String {
    format!("{:x}", Sha256::digest(raw))
}

fn read_ref(reference: &Value) -> Result<Vec<u8>> {
    let path = Path::new(text(reference, "path")?);
    let bytes = read_file(path)?;
    if reference["sha256"] != sha(&bytes) || reference["bytes"].as_u64() != Some(bytes.len() as u64)
    {
        return Err(format!(
            "frozen source bytes or digest changed: {}",
            path.display()
        ));
    }
    Ok(bytes)
}

fn listed_member(directory: &Path, name: &str, reference: &Value) -> Result<Vec<u8>> {
    let path = directory.join(name);
    let bytes = read_file(&path)?;
    if reference["sha256"] != sha(&bytes) || reference["bytes"].as_u64() != Some(bytes.len() as u64)
    {
        return Err(format!(
            "persisted member bytes or digest changed: {}",
            path.display()
        ));
    }
    Ok(bytes)
}

fn dcs_input(spec: &Value, receipt: &Value, directory: &Path, id: &str) -> Result<Input> {
    let plan = parse(&read_ref(&spec["plan"])?)?;
    let paths = parse(&read_ref(&spec["paths"])?)?;
    let definition = read_file(Path::new(text(&paths, "definition")?))?;
    let market = stock_cash_market::load_dcs_market(&plan, &definition, |reference| {
        // The loader verifies every supplied CAS member against its approved
        // bytes and SHA. A missing file must fail the same verification.
        Ok(paths["by_sha"][&reference.sha256]
            .as_str()
            .and_then(|path| fs::read(path).ok())
            .unwrap_or_default())
    })
    .map_err(|err| err.to_string())?;
    if market.candidate != id
        || !matches!(
            spec["schema"].as_str(),
            Some("qr-dcs01-account-freeze-v1" | "qr-dcs-account-freeze-v1")
        )
    {
        return Err("persisted DCS account does not match the approved candidate".into());
    }
    // Project already-persisted formation choices. Recalculating signals is
    // outside this audit, as is the original engine's order-sizing function.
    let formation = parse(&listed_member(
        directory,
        "formation.json",
        &receipt["formation"],
    )?)?;
    let rows = formation
        .as_array()
        .ok_or_else(|| "invalid persisted DCS formation rows".to_owned())?;
    let targets = dividend_core_signal::targets(rows, &market.rule, market.core_weight)
        .map_err(str::to_owned)?;
    if receipt["formation_rows"].as_u64() != Some(rows.len() as u64)
        || receipt["source_target_rows"].as_u64() != Some(targets.len() as u64)
    {
        return Err("persisted DCS receipt disagrees with its frozen formation count".into());
    }
    market
        .account(
            text(receipt, "role")?,
            text(receipt, "cohort")?,
            text(receipt, "scenario")?,
            targets,
        )
        .map_err(|err| err.to_string())
}

fn fire_input(spec: &Value) -> Result<Input> {
    if spec["schema"] != "qr-fire-account-freeze-v1"
        || spec["role"] != "candidate"
        || spec["cohort"] != "continuous"
        || spec["scenario"] != "withdrawal_cost"
    {
        return Err("unsupported FIRE read-back account scope".into());
    }
    let service = parse(&read_ref(&spec["service_plan"])?)?;
    let campaign_plan = read_ref(&spec["campaign_plan"])?;
    let target_catalog = read_ref(&spec["target_catalog"])?;
    let market_manifest = read_ref(&spec["market_manifest"])?;
    let market = read_ref(&spec["market"])?;
    let quotes = read_ref(&spec["quotes"])?;
    let role_targets = read_ref(&spec["targets"])?;
    stock_cash_market::load_fire_historical_account(
        &service,
        stock_cash_market::FireFrozen {
            campaign_plan: &campaign_plan,
            target_catalog: &target_catalog,
            market_manifest: &market_manifest,
            market: &market,
            quotes: &quotes,
            role_targets: &role_targets,
        },
        "candidate_withdrawal_cost",
    )
    .map_err(|err| err.to_string())
}

fn audit_case(id: &str, entry: &Value, engineering: &Path) -> Result<Value> {
    let started = Instant::now();
    let spec = parse(&read_ref(&entry["spec"])?)?;
    let receipt = parse(&read_ref(&entry["receipt"])?)?;
    let directory = fs::canonicalize(text(entry, "output")?).map_err(|err| err.to_string())?;
    if directory == engineering
        || !directory.starts_with(engineering)
        || fs::canonicalize(text(&entry["receipt"], "path")?).map_err(|err| err.to_string())?
            != directory.join("receipt.json")
        || receipt["spec_sha256"] != entry["spec"]["sha256"]
        || receipt["role"] != entry["role"]
        || receipt["cohort"] != entry["cohort"]
        || receipt["scenario"] != entry["scenario"]
        || receipt.get("candidate").is_some_and(|value| value != id)
    {
        return Err("account artifact does not identify the frozen engineering output".into());
    }
    let input = if id == "FIRE-R6-03" {
        if receipt["schema"] != "qr-fire-account-output-v1" {
            return Err("invalid FIRE receipt".into());
        }
        fire_input(&spec)?
    } else {
        if !matches!(
            receipt["schema"].as_str(),
            Some("qr-dcs01-account-output-v1" | "qr-dcs-account-output-v1")
        ) {
            return Err("invalid DCS receipt".into());
        }
        dcs_input(&spec, &receipt, &directory, id)?
    };
    let references: BTreeMap<String, TableRef> =
        serde_json::from_value(receipt["tables"].clone()).map_err(|err| err.to_string())?;
    let prepared = started.elapsed().as_secs_f64();
    let report = stock_cash_ledger_audit::audit(&input, &directory, &references)
        .map_err(|err| err.to_string())?;
    let elapsed = started.elapsed().as_secs_f64();
    Ok(json!({
        "status":"passed", "role":receipt["role"], "cohort":receipt["cohort"],"scenario":receipt["scenario"],
        "original_run_id":spec["original_run_id"], "original_artifact_sha256":spec["original_artifact_sha256"],
        "spec":entry["spec"],"account_receipt":entry["receipt"],"prepared_seconds":prepared,
        "read_and_audit_seconds":elapsed-prepared,"wall_seconds":elapsed,"tables":references,
        "report":report,
    }))
}

#[test]
#[ignore = "requires pinned already-persisted DCS and FIRE engineering ledger files"]
fn audits_persisted_engineering_accounts_without_replay() {
    let started = Instant::now();
    let evidence = PathBuf::from(std::env::var_os("STOCK_CASH_AUDIT_REAL_EVIDENCE").unwrap());
    let frozen_bytes = read_file(&evidence.join("cases.json")).unwrap();
    let frozen_digest = sha(&frozen_bytes);
    assert_eq!(
        frozen_digest,
        std::env::var("STOCK_CASH_AUDIT_REAL_CASES_SHA").unwrap()
    );
    let frozen = parse(&frozen_bytes).unwrap();
    assert_eq!(frozen["schema"], "qr-stock-cash-audit-real-freeze-v1");
    let engineering = fs::canonicalize(Path::new(
        r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205",
    ))
    .unwrap();
    let cases = frozen["cases"].as_object().unwrap();
    assert_eq!(
        cases.keys().map(String::as_str).collect::<Vec<_>>(),
        vec!["DCS01", "DCS02", "DCS03", "DCS04", "DCS05", "FIRE-R6-03"]
    );
    let mut all = Map::new();
    let mut failed = 0;
    for (name, case) in cases {
        let result = match audit_case(name, case, &engineering) {
            Ok(report) => report,
            Err(error) => {
                failed += 1;
                json!({"status":"failed","error":error,"spec":case["spec"],"account_receipt":case["receipt"]})
            }
        };
        println!(
            "{name} {} {}",
            result["status"],
            result.get("error").and_then(Value::as_str).unwrap_or("")
        );
        all.insert(name.clone(), result);
    }
    let document = json!({"schema":"qr-stock-cash-audit-real-result-v1","input_sha256":frozen_digest,
        "failed":failed,"accounts":all,"wall_seconds":started.elapsed().as_secs_f64(),
        "scope":"read-back engineering ledger audit; no account replay, signal reconstruction or service attestation"});
    fs::write(
        evidence.join("audit-results.json"),
        serde_json::to_vec_pretty(&document).unwrap(),
    )
    .unwrap();
    assert_eq!(failed, 0, "see audit-results.json for every account result");
}
