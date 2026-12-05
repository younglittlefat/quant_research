//! Read-back audit of five persisted accounts using authenticated formations.
#![cfg(windows)]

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
    collections::{BTreeMap, BTreeSet},
    fs,
    path::{Path, PathBuf},
    time::Instant,
};
use stock_cash_ledger_audit::TableRef;
use stock_cash_market::{DividendSearchMarket, SourceRef};

const ROLES: [&str; 5] = ["DSB03", "DSC05", "DSD01", "DSS01", "DSS04"];
type Result<T> = std::result::Result<T, String>;

fn sha(raw: &[u8]) -> String {
    format!("{:x}", Sha256::digest(raw))
}

fn read(path: &Path) -> Result<Vec<u8>> {
    fs::read(path).map_err(|error| format!("{}: {error}", path.display()))
}

fn pinned(reference: &Value) -> Result<Vec<u8>> {
    let path = reference["path"].as_str().ok_or("missing frozen path")?;
    let raw = read(Path::new(path))?;
    if reference["bytes"] != raw.len() || reference["sha256"] != sha(&raw) {
        return Err(format!("frozen digest or bytes changed: {path}"));
    }
    Ok(raw)
}

fn parse(raw: &[u8]) -> Result<Value> {
    serde_json::from_slice(raw).map_err(|error| error.to_string())
}

fn environment_path(name: &str) -> PathBuf {
    PathBuf::from(std::env::var_os(name).unwrap_or_else(|| panic!("missing {name}")))
}

fn sample_roles(value: &Value) -> Result<Vec<&str>> {
    let map = value.as_object().ok_or("missing frozen role map")?;
    Ok(map.keys().map(String::as_str).collect())
}

struct Sample {
    source: Value,
    formation: Vec<u8>,
    formation_ref: SourceRef,
}

fn inspect(
    market: &DividendSearchMarket,
    role: &str,
    sample: Sample,
    contract: &Value,
    published: &Value,
    root: &Path,
) -> Result<Value> {
    let started = Instant::now();
    let directory = fs::canonicalize(root.join(role)).map_err(|error| error.to_string())?;
    if directory.parent() != Some(root) {
        return Err(format!("account directory escaped output root: {role}"));
    }
    let receipt_raw = read(&directory.join("receipt.json"))?;
    let receipt = parse(&receipt_raw)?;
    if &receipt != published
        || receipt["status"] != "compared_pending"
        || receipt["role"] != role
        || receipt["cohort"] != "continuous"
        || receipt["scenario"] != "normal"
        || receipt["original_run_id"] != sample.source["run_id"]
        || receipt["original_artifact"] != sample.source["artifact"]
    {
        return Err(format!(
            "account receipt differs from the frozen sample: {role}"
        ));
    }
    let definition = pinned(&contract["definition_ref"])?;
    let frozen = pinned(&contract["freeze_ref"])?;
    let account = market
        .account(
            &sample.source["plan"],
            &definition,
            &frozen,
            &sample.formation,
            &sample.formation_ref,
            role,
            "continuous",
            "normal",
        )
        .map_err(|error| error.to_string())?;
    let tables: BTreeMap<String, TableRef> =
        serde_json::from_value(receipt["tables"].clone()).map_err(|error| error.to_string())?;
    let prepared = started.elapsed().as_secs_f64();
    let report = stock_cash_ledger_audit::audit(&account, &directory, &tables)
        .map_err(|error| error.to_string())?;
    let elapsed = started.elapsed().as_secs_f64();
    Ok(json!({
        "status": "passed", "role": role, "cohort": "continuous", "scenario": "normal",
        "original_run_id": receipt["original_run_id"], "original_artifact": receipt["original_artifact"],
        "receipt": {"sha256": sha(&receipt_raw), "bytes": receipt_raw.len()},
        "formation": sample.source["formation"], "projection": {"instruments": account.codes.len(),
            "targets": account.targets.len(), "actions": account.actions.len(), "source_issues": account.action_issues.len()},
        "tables": tables, "read_and_audit_seconds": elapsed - prepared,
        "account_prepared_seconds": prepared, "report": report,
    }))
}

#[test]
#[ignore = "requires a frozen source spec and the five existing dividend-search ledger directories"]
fn audits_persisted_dividend_search_ledgers() {
    let started = Instant::now();
    let spec_raw = read(&environment_path("QR_DIVIDEND_LEDGER_SPEC")).unwrap();
    let spec_sha = sha(&spec_raw);
    assert_eq!(
        spec_sha,
        std::env::var("QR_DIVIDEND_LEDGER_SPEC_SHA").unwrap()
    );
    let spec = parse(&spec_raw).unwrap();
    assert_eq!(spec["schema"], "qr-dividend-search-account-freeze-v1");
    let portfolio: BTreeSet<_> = spec["accounts"]
        .as_array()
        .unwrap()
        .iter()
        .map(|row| {
            assert_eq!(row["cohort"], "continuous");
            assert_eq!(row["scenario"], "normal");
            row["role"].as_str().unwrap()
        })
        .collect();
    assert_eq!(spec["accounts"].as_array().unwrap().len(), ROLES.len());
    assert_eq!(portfolio, BTreeSet::from(ROLES));

    let engineering = fs::canonicalize(Path::new(
        r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205",
    ))
    .unwrap();
    let output = fs::canonicalize(environment_path("QR_DIVIDEND_LEDGER_OUTPUT")).unwrap();
    assert_ne!(output, engineering);
    assert!(output.starts_with(engineering));
    let receipt_raw = read(&output.join("receipt.json")).unwrap();
    let receipt_sha = sha(&receipt_raw);
    assert_eq!(
        receipt_sha,
        std::env::var("QR_DIVIDEND_LEDGER_RECEIPT_SHA").unwrap()
    );
    let receipt = parse(&receipt_raw).unwrap();
    assert_eq!(receipt["schema"], "qr-dividend-search-accounts-output-v1");
    assert_eq!(receipt["spec_sha256"], spec_sha);
    assert_eq!(receipt["failed"], 0);

    let index = parse(&pinned(&spec["index"]).unwrap()).unwrap();
    let projection = parse(&pinned(&spec["market_projection"]).unwrap()).unwrap();
    let contracts = parse(&pinned(&spec["contracts"]).unwrap()).unwrap();
    for members in [
        &index["candidates"],
        &projection["samples"],
        &contracts["samples"],
        &receipt["accounts"],
    ] {
        assert_eq!(sample_roles(members).unwrap(), ROLES);
    }
    assert_eq!(projection["index_sha256"], spec["index"]["sha256"]);
    assert_eq!(projection["input_zip"]["sha256"], index["input_zip_sha256"]);
    let zip = pinned(&projection["input_zip"]).unwrap();
    let mut wanted = BTreeSet::new();
    let mut samples = BTreeMap::new();
    for role in ROLES {
        let source = parse(&pinned(&index["candidates"][role]).unwrap()).unwrap();
        assert_eq!(source["candidate"], role);
        assert_eq!(source["account"]["role"], role);
        assert_eq!(source["account"]["cohort"], "continuous");
        assert_eq!(source["account"]["scenario"], "normal");
        assert_eq!(
            source["source_zip"]["sha256"],
            projection["input_zip"]["sha256"]
        );
        for key in ["sha256", "bytes"] {
            assert_eq!(
                source["formation"][key],
                projection["samples"][role]["signed_formation"][key]
            );
        }
        let formation = pinned(&source["formation"]).unwrap();
        let formation_ref = SourceRef {
            sha256: sha(&formation),
            bytes: formation.len(),
        };
        let targets =
            stock_cash_market::dividend_search_targets(&formation, &formation_ref, role).unwrap();
        wanted.extend(targets.into_iter().map(|target| target.ts_code));
        samples.insert(
            role,
            Sample {
                source,
                formation,
                formation_ref,
            },
        );
    }
    let market = stock_cash_market::load_dividend_search_market(&zip, &wanted).unwrap();
    let prepared = started.elapsed().as_secs_f64();
    let mut results = Map::new();
    let mut failed = 0;
    for (role, sample) in samples {
        let value = match inspect(
            &market,
            role,
            sample,
            &contracts["samples"][role],
            &receipt["accounts"][role],
            &output,
        ) {
            Ok(value) => value,
            Err(error) => {
                failed += 1;
                json!({"status":"failed", "error":error, "role":role})
            }
        };
        println!(
            "{role}: {} {}",
            value["status"],
            value.get("error").and_then(Value::as_str).unwrap_or("")
        );
        results.insert(role.to_owned(), value);
    }
    let document = json!({
        "schema":"qr-dividend-search-ledger-audit-real-v1", "spec_sha256":spec_sha,
        "output_receipt_sha256":receipt_sha, "failed":failed, "accounts":results,
        "market_prepared_seconds":prepared, "wall_seconds":started.elapsed().as_secs_f64(),
        "limitations":["original signed formations are inputs; stock selection was not reconstructed",
            "engineering ledger read-back; no economic evaluation or service attestation"],
    });
    fs::write(
        environment_path("QR_DIVIDEND_LEDGER_REPORT"),
        serde_json::to_vec_pretty(&document).unwrap(),
    )
    .unwrap();
    assert_eq!(failed, 0, "inspect the read-back report for account errors");
}
