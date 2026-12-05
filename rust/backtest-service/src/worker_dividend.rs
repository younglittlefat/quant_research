//! Normal engineering jobs for the operator-frozen dividend core/satellite study.
use crate::{
    dividend_core_signal,
    error::{Error, Result},
    native_sealing, stock_cash_account, stock_cash_ledger_audit,
    stock_cash_market::{self, SourceRef},
    stock_cash_tables, wire, worker,
};
use serde_json::{json, Value};
use std::{
    cell::Cell,
    collections::{BTreeMap, BTreeSet},
    fs,
    io::Write,
    path::Path,
};
use stock_cash_account::{Input, Target};
use stock_cash_ledger_audit::TableRef;

#[path = "worker_dividend_evaluation.rs"]
mod evaluation;
pub(crate) use evaluation::{comparisons as compare_order_accounts, summarize as summarize_order_account, Stress as OrderStress};

const AUDIT: &str = "dividend_core_satellite_v1";
const SCOPE: &str = "independent_engineering_two_etf";
const ROLES: [&str; 3] = ["candidate", "base", "control"];
const TABLES: [&str; 8] = [
    "daily_equity",
    "orders",
    "positions",
    "accounting",
    "corporate_actions",
    "corporate_action_issues",
    "tax_ledger",
    "targets",
];

fn invalid() -> Error {
    Error::bad("invalid_dividend_core_delivery")
}

impl From<stock_cash_ledger_audit::AuditError> for Error {
    fn from(error: stock_cash_ledger_audit::AuditError) -> Self {
        Error::bad(error.code)
    }
}

pub(crate) fn supports(plan: &Value) -> bool {
    plan["runner"] == "dividend_core_satellite"
        && plan["lane"] == "a_share_dividend_income"
        && plan["execution"]["definition_ref"].is_object()
}

fn read_object(root: &Path, reference: &SourceRef) -> Result<Vec<u8>> {
    let digest = &reference.sha256;
    if !wire::digest(digest) || reference.bytes == 0 {
        return Err(invalid());
    }
    let path = root
        .join("quant_research")
        .join("objects")
        .join("sha256")
        .join(&digest[..2])
        .join(&digest[2..4])
        .join(digest);
    if let Err(error) = fs::symlink_metadata(&path) {
        return Err(if error.kind() == std::io::ErrorKind::NotFound && path.parent().is_some_and(|p| p.is_dir()) {
            Error::bad("dividend_core_source_missing")
        } else { Error::new("dividend_core_source_unavailable", 503) });
    }
    let path = crate::checked_file(&path)?;
    if !path.starts_with(root) {
        return Err(invalid());
    }
    let raw = fs::read(path).map_err(|_| Error::new("dividend_core_source_unavailable", 503))?;
    if raw.len() != reference.bytes || wire::sha256(&raw) != *digest {
        return Err(Error::bad("dividend_core_source_differs"));
    }
    Ok(raw)
}

struct Account {
    row: Value,
    mechanism: String,
    input: Input,
}

pub(crate) struct Prepared {
    formation: Vec<Value>,
    accounts: Vec<Account>,
}

pub(crate) fn prepare(plan: &Value, release: &Path) -> Result<Prepared> {
    let config = crate::checked_file(&release.join("installation.json"))?;
    let settings = wire::parse(&fs::read(config).map_err(|_| invalid())?)?;
    let root = Path::new(wire::text(&settings, "archive_root"));
    if !root.is_absolute() || settings["environment"] != "engineering" {
        return Err(invalid());
    }
    let root = root.canonicalize().map_err(|_| invalid())?;
    prepare_with(plan, |reference| read_object(&root, reference))
}

pub(crate) fn freeze_orders(plan: &Value, release: &Path, output: &Path) -> Result<()> {
    let prepared = prepare(plan, release)?;
    let mechanisms = prepared.accounts.iter().map(|account| {
        (wire::text(&account.row, "role"), account.mechanism.as_str())
    }).collect::<BTreeMap<_, _>>();
    let formation = json!({"source_definition_ref":plan["execution"]["definition_ref"],
        "mechanisms":mechanisms,"receipts":prepared.formation});
    crate::stock_order_formation::freeze(plan, formation,
        prepared.accounts.into_iter().map(|account| (account.row, account.input)), output)
}

fn prepare_with(plan: &Value, read: impl Fn(&SourceRef) -> Result<Vec<u8>>) -> Result<Prepared> {
    if !supports(plan) {
        return Err(invalid());
    }
    let reference: SourceRef = serde_json::from_value(plan["execution"]["definition_ref"].clone())
        .map_err(|_| invalid())?;
    let definition = read(&reference)?;
    let source_error = Cell::new(None);
    let market = stock_cash_market::load_dcs_market(plan, &definition, |member| {
        read(member).map_err(|error| {
            source_error.set(Some((error.code, error.status)));
            stock_cash_market::service_source_error(error.code)
        })
    }).map_err(|_| match source_error.get() {
        Some((code, status)) => Error::new(code, status),
        None => Error::bad("dividend_core_market_differs"),
    })?;
    let history = serde_json::to_value(&market.history).map_err(|_| invalid())?;
    let formation = dividend_core_signal::form(&history).map_err(Error::bad)?;
    let roles = [market.rule.as_str(), "base", market.control.as_str()];
    let targets = roles
        .iter()
        .map(|role| {
            dividend_core_signal::targets(&formation, role, market.core_weight).map_err(Error::bad)
        })
        .collect::<Result<Vec<Vec<Target>>>>()?;
    let mut accounts = Vec::new();
    for row in ordered_accounts(plan)? {
        let role = wire::text(row, "role");
        let index = ROLES
            .iter()
            .position(|name| *name == role)
            .ok_or_else(invalid)?;
        let input = market
            .account(
                role,
                wire::text(row, "cohort"),
                wire::text(row, "scenario"),
                targets[index].clone(),
            )
            .map_err(|_| Error::bad("dividend_core_account_contract_differs"))?;
        accounts.push(Account {
            row: row.clone(),
            mechanism: roles[index].to_owned(),
            input,
        });
    }
    Ok(Prepared {
        formation,
        accounts,
    })
}

fn ordered_accounts(plan: &Value) -> Result<Vec<&Value>> {
    let mut rows: Vec<_> = plan["accounts"]
        .as_array()
        .ok_or_else(invalid)?
        .iter()
        .collect();
    rows.sort_by_key(|row| {
        (
            wire::text(row, "cohort"),
            wire::text(row, "scenario"),
            ROLES
                .iter()
                .position(|role| *role == wire::text(row, "role")),
        )
    });
    Ok(rows)
}

pub(crate) fn origin(plan: &Value) -> Result<Value> {
    Ok(json!({"schema":"qr-dividend-core-worker-origin-v1", "plan_sha256":wire::hash(plan)?}))
}

fn create(path: &Path, bytes: &[u8]) -> Result<()> {
    fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
        .and_then(|mut file| file.write_all(bytes))
        .map_err(|_| invalid())
}

fn account_dir(index: usize) -> String {
    format!("account-{index:03}")
}

fn evidence(index: usize) -> Vec<String> {
    let dir = account_dir(index);
    let mut paths = vec!["formation.json".to_owned(), format!("{dir}/audit.json")];
    paths.extend(TABLES.iter().map(|name| format!("{dir}/{name}.parquet")));
    paths
}

fn computation_id(plan: &Value, receipt: &Value, row: &Value) -> Result<String> {
    wire::hash(&json!([receipt, plan["execution"], row]))
}

impl Prepared {
    fn formation_bytes(&self) -> Result<Vec<u8>> {
        Ok(wire::canonical(&json!(self.formation))?.into_bytes())
    }

    fn receipt(&self, plan: &Value, formation: &[u8]) -> Value {
        json!({"build":plan["build_sha256"],"trial":plan["trial_id"],"accounts":self.accounts.len(),
            "formation_sha256":wire::sha256(formation)})
    }

    pub(crate) fn replay(&self, plan: &Value, output: &Path) -> Result<Value> {
        let formation = self.formation_bytes()?;
        create(&output.join("formation.json"), &formation)?;
        for (index, account) in self.accounts.iter().enumerate() {
            let folder = output.join(account_dir(index));
            fs::create_dir(&folder).map_err(|_| invalid())?;
            let book = stock_cash_account::replay(&account.input)
                .map_err(|_| Error::bad("dividend_core_replay_failed"))?;
            let files = stock_cash_tables::encode_book(&book, false).map_err(|_| invalid())?;
            for (table, bytes) in files {
                create(&folder.join(format!("{table}.parquet")), &bytes)?;
            }
        }
        Ok(self.receipt(plan, &formation))
    }
}

pub(crate) fn audit(
    packet: &Value,
    release: &Path,
    source: &Path,
    destination: &Path,
) -> Result<(Value, Value)> {
    let plan = &packet["plan"];
    let receipt = &packet["replay_receipt"];
    let source_files = &packet["replay_files"];
    if packet["origin"] != origin(plan)? || worker::evidence_files(source)? != *source_files {
        return Err(invalid());
    }
    let prepared = prepare(plan, release)?;
    let formation = prepared.formation_bytes()?;
    if *receipt != prepared.receipt(plan, &formation)
        || fs::read(source.join("formation.json")).map_err(|_| invalid())? != formation
        || source_files
            .as_object()
            .is_none_or(|map| map.len() != prepared.accounts.len() * TABLES.len() + 1)
    {
        return Err(invalid());
    }
    create(&destination.join("formation.json"), &formation)?;
    let mut accounts = Vec::new();
    let mut summary_rows = Vec::new();
    let mut stress = evaluation::Stress::default();
    for (index, account) in prepared.accounts.iter().enumerate() {
        let dir = account_dir(index);
        let references = TABLES
            .iter()
            .map(|&table| {
                let name = format!("{dir}/{table}.parquet");
                let reference = serde_json::from_value(source_files[name.as_str()].clone())
                    .map_err(|_| invalid())?;
                Ok((table.to_owned(), reference))
            })
            .collect::<Result<BTreeMap<String, TableRef>>>()?;
        let audited =
            stock_cash_ledger_audit::audit(&account.input, &source.join(&dir), &references)
                .map_err(|error| Error::bad(error.code))?;
        let target_dir = destination.join(&dir);
        fs::create_dir(&target_dir).map_err(|_| invalid())?;
        for (table, expected) in &references {
            let name = format!("{table}.parquet");
            let raw = fs::read(source.join(&dir).join(&name)).map_err(|_| invalid())?;
            if raw.len() as u64 != expected.bytes || wire::sha256(&raw) != expected.sha256 {
                return Err(invalid());
            }
            create(&target_dir.join(name), &raw)?;
        }
        let summary = evaluation::summarize(
            &account.row,
            &account.input,
            &account.mechanism,
            &prepared.formation,
            &target_dir,
            &references,
            audited.max_residual_cny,
            &mut stress,
        )?;
        let mut audit = serde_json::to_value(audited).map_err(|_| invalid())?;
        audit["summary"] = summary.clone();
        create(
            &target_dir.join("audit.json"),
            wire::canonical(&audit)?.as_bytes(),
        )?;
        let mut summary = summary.as_object().ok_or_else(invalid)?.clone();
        summary.extend(account.row.as_object().ok_or_else(invalid)?.clone());
        summary.insert("initial_cash_cny".into(), json!(account.input.initial_cash));
        summary_rows.push(Value::Object(summary));
        let mut row = account.row.clone();
        row["computation_id"] = json!(computation_id(plan, receipt, &account.row)?);
        row["evidence"] = json!(evidence(index));
        accounts.push(row);
    }
    let comparisons = evaluation::comparisons(&summary_rows)?;
    let stress_reference = stress.finish(accounts.len())?;
    let source_hashes: BTreeMap<_, _> = plan["execution"]["sources"]
        .as_object()
        .ok_or_else(invalid)?
        .iter()
        .map(|(name, reference)| (name, &reference["sha256"]))
        .collect();
    let report = json!({"audit_version":AUDIT,"accounts":accounts,"replay_receipt":receipt,
        "evaluation":{"scope":SCOPE,"accounts":summary_rows,"comparisons":comparisons,
            "stress_reference":stress_reference,"qualification":{
                "schema":"qr-backtest-qualification-v1","basis":"operator_frozen_raw_etf_inputs",
                "production_adoption_certified":false,"live_opening_tradability_certified":false,
                "source_sha256":source_hashes,"limitations":["historical_exploration",
                    "opening_auction_depth_unobserved","underlying_fund_cash_attribution_unverified"]}}});
    let files = worker::evidence_files(destination)?;
    check_delivery(plan, &report, &files)?;
    Ok((report, files))
}

pub(crate) fn check_delivery(plan: &Value, report: &Value, files: &Value) -> Result<()> {
    worker::checked_audit(plan, report)?;
    worker::checked_audit_files(report, files)?;
    native_sealing::validate_stress_reference(
        &plan["accounts"],
        &report["evaluation"]["stress_reference"],
    )?;
    let rows = ordered_accounts(plan)?;
    let receipt = &report["replay_receipt"];
    let summaries = report["evaluation"]["accounts"]
        .as_array()
        .filter(|a| a.len() == rows.len())
        .ok_or_else(invalid)?;
    let accounts = report["accounts"]
        .as_array()
        .filter(|a| a.len() == rows.len())
        .ok_or_else(invalid)?;
    if !supports(plan)
        || report["audit_version"] != AUDIT
        || report["evaluation"]["scope"] != SCOPE
        || receipt["trial"] != plan["trial_id"]
        || receipt["build"] != plan["build_sha256"]
        || receipt["accounts"] != rows.len()
        || receipt["formation_sha256"] != files["formation.json"]["sha256"]
        || files
            .as_object()
            .is_none_or(|map| map.len() != rows.len() * (TABLES.len() + 1) + 1)
        || wire::canonical(&report["evaluation"]["comparisons"])?
            != wire::canonical(&json!(evaluation::comparisons(summaries)?))?
    {
        return Err(invalid());
    }
    let mut ids = BTreeSet::new();
    for (index, ((expected, summary), account)) in
        rows.iter().zip(summaries).zip(accounts).enumerate()
    {
        for key in ["role", "cohort", "scenario"] {
            if summary[key] != expected[key] || account[key] != expected[key] {
                return Err(invalid());
            }
        }
        let id = computation_id(plan, receipt, expected)?;
        if account["computation_id"] != id
            || !ids.insert(id)
            || account["evidence"] != json!(evidence(index))
        {
            return Err(invalid());
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn canonical_comparison_matches_after_auditor_wire_roundtrip() {
        let rows = [0.00000041, 0.00000023, 0.00000019]
            .into_iter()
            .zip(ROLES)
            .map(|(value, role)| {
                json!({"cohort":"continuous","scenario":"normal","role":role,
                "annual_return":value,"total_return":value,"max_drawdown":-value,
                "net_cash_dividends_cny":0.0,"annual_volatility":value})
            })
            .collect::<Vec<_>>();
        let comparisons = json!(evaluation::comparisons(&rows).unwrap());
        let packet = json!({"summaries":rows,"comparisons":comparisons});
        let decoded = wire::parse(wire::canonical(&packet).unwrap().as_bytes()).unwrap();
        let actual =
            json!(evaluation::comparisons(decoded["summaries"].as_array().unwrap()).unwrap());
        assert_ne!(decoded["comparisons"], actual);
        assert_eq!(
            wire::canonical(&decoded["comparisons"]).unwrap(),
            wire::canonical(&actual).unwrap()
        );
    }

    #[test]
    #[ignore = "requires operator-frozen DCS plans, their archive and decisions; performs no account replay"]
    fn prepares_registered_dividend_without_funding() {
        let plans = std::path::PathBuf::from(std::env::var_os("QR_DCS_PREFLIGHT_PLANS").unwrap());
        let archive =
            std::path::PathBuf::from(std::env::var_os("QR_DCS_PREFLIGHT_ARCHIVE").unwrap());
        let archive = archive.canonicalize().unwrap();
        let reference =
            std::path::PathBuf::from(std::env::var_os("QR_DCS_PREFLIGHT_FORMATION").unwrap());
        let expected = wire::parse(&fs::read(reference).unwrap()).unwrap();
        let mut checked = 0;
        for file in fs::read_dir(plans).unwrap() {
            let plan = wire::parse(&fs::read(file.unwrap().path()).unwrap()).unwrap();
            crate::plan::check_plan(&plan).unwrap();
            let prepared = prepare_with(&plan, |r| read_object(&archive, r)).unwrap();
            assert_eq!(prepared.accounts.len(), 96);
            let expected = expected.as_array().unwrap();
            assert_eq!(prepared.formation.len(), expected.len());
            for (actual, expected) in prepared.formation.iter().zip(expected) {
                for key in ["formation_date", "alternate_eligible", "choices"] {
                    assert_eq!(actual[key], expected[key]);
                }
            }
            for account in prepared.accounts {
                let initial = if account.row["scenario"] == "capital_500k" {
                    500_000.0
                } else {
                    1_000_000.0
                };
                let cost = if account.row["scenario"] == "high_cost" {
                    2.0
                } else {
                    1.0
                };
                let delay = if account.row["scenario"] == "delayed" {
                    2
                } else {
                    1
                };
                assert_eq!(
                    (
                        account.input.initial_cash,
                        account.input.cost_multiple,
                        account.input.delay
                    ),
                    (initial, cost, delay)
                );
            }
            checked += 1;
        }
        assert_eq!(checked, 5);
        if let Some(dir) = std::env::var_os("QR_DCS_PREFLIGHT_VARIANT") {
            let dir = std::path::PathBuf::from(dir);
            let plan = wire::parse(&fs::read(dir.join("plan.json")).unwrap()).unwrap();
            let definition = fs::read(dir.join("definition.json")).unwrap();
            let hash = wire::sha256(&definition);
            assert_eq!(plan["execution"]["definition_ref"]["sha256"], hash);
            let prepared = prepare_with(&plan, |r| {
                if r.sha256 == hash {
                    Ok(definition.clone())
                } else {
                    read_object(&archive, r)
                }
            })
            .unwrap();
            assert_eq!(prepared.accounts.len(), 96);
            assert_eq!(prepared.accounts[0].mechanism, "relative_total_return_126");
        }
    }

    #[test]
    #[ignore = "requires the verified old DCS01 JSON and selected Parquet members; performs no account replay"]
    fn checks_existing_dcs_evaluation_without_funding() {
        let root = std::path::PathBuf::from(std::env::var_os("QR_DCS_PREFLIGHT_LEDGER").unwrap());
        let archive =
            std::path::PathBuf::from(std::env::var_os("QR_DCS_PREFLIGHT_ARCHIVE").unwrap());
        let archive = archive.canonicalize().unwrap();
        let plan = wire::parse(&fs::read(root.join("plan.json")).unwrap()).unwrap();
        let old = wire::parse(&fs::read(root.join("verification.json")).unwrap()).unwrap();
        assert_eq!(
            wire::hash(&plan).unwrap(),
            old["plan_sha256"].as_str().unwrap()
        );
        let prepared = prepare_with(&plan, |reference| read_object(&archive, reference)).unwrap();
        let rows = old["payload"]["report"]["evaluation"]["accounts"]
            .as_array()
            .unwrap();
        let mut count = 0;
        let mut stress = evaluation::Stress::default();
        fn compare(observed: &Value, expected: &Value) {
            if let (Some(x), Some(y)) = (observed.as_f64(), expected.as_f64()) {
                assert!((x - y).abs() <= 1e-8, "{x} vs {y}");
            } else if let (Some(x), Some(y)) = (observed.as_object(), expected.as_object()) {
                assert_eq!(x.keys().collect::<Vec<_>>(), y.keys().collect::<Vec<_>>());
                for (key, value) in x {
                    compare(value, &y[key]);
                }
            } else {
                assert_eq!(observed, expected);
            }
        }
        for (index, account) in prepared.accounts.iter().enumerate() {
            let dir = account_dir(index);
            let folder = root.join(&dir);
            if !folder.is_dir() {
                continue;
            }
            assert!(
                account.row["cohort"] != "cash_start_2026" || account.row["scenario"] != "normal"
            );
            let references = TABLES
                .iter()
                .map(|&table| {
                    let key = format!("{dir}/{table}.parquet");
                    let old_ref = &old["payload"]["files"][key.as_str()];
                    let raw = fs::read(folder.join(format!("{table}.parquet"))).unwrap();
                    assert_eq!(wire::sha256(&raw), old_ref["sha256"].as_str().unwrap());
                    (
                        table.to_owned(),
                        TableRef {
                            sha256: wire::sha256(&raw),
                            bytes: raw.len() as u64,
                        },
                    )
                })
                .collect();
            let audit =
                stock_cash_ledger_audit::audit(&account.input, &folder, &references).unwrap();
            assert_eq!(audit.status, "passed");
            let summary = evaluation::summarize(
                &account.row,
                &account.input,
                &account.mechanism,
                &prepared.formation,
                &folder,
                &references,
                audit.max_residual_cny,
                &mut stress,
            )
            .unwrap();
            for key in ["role", "cohort", "scenario"] {
                assert_eq!(account.row[key], rows[index][key]);
            }
            for (key, value) in summary.as_object().unwrap() {
                if key != "audit_residual_cny" {
                    compare(value, &rows[index][key]);
                }
            }
            count += 1;
        }
        assert!(count > 0);
    }
}
