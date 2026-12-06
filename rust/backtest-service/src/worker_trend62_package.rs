//! Bind independently audited TREND62 tables to the historical delivery layout.
use crate::{error::{Error, Result}, trend_base_evaluation, wire, worker,
    worker_isolation::is_link_or_reparse, worker_trend62::{self, AuditedReplay}};
use bytes::Bytes;
use parquet::file::reader::{FileReader, SerializedFileReader};
use serde_json::{json, Map, Value};
use std::{collections::{BTreeMap, BTreeSet}, fs::{self, OpenOptions}, io::Write, path::Path};

fn bad() -> Error { Error::bad("invalid_trend62_delivery") }

fn tables(report: &Value) -> Result<Vec<&str>> {
    let names = report["required_tables"].as_array().ok_or_else(bad)?
        .iter().map(|name| name.as_str().ok_or_else(bad)).collect::<Result<Vec<_>>>()?;
    let expected = crate::trend_replay::matrix::TABLES;
    if names.len() != expected.len()
        || names.iter().copied().collect::<BTreeSet<_>>() != expected.iter().copied().collect() {
        return Err(bad());
    }
    Ok(names)
}

fn physical_accounts(report: &Value) -> Result<&Vec<Value>> {
    report["historical_comparison"]["accounts"].as_array().filter(|a| !a.is_empty()).ok_or_else(bad)
}

fn evidence_names(id: &str, original: &str, tables: &[&str]) -> Vec<String> {
    let stem = format!("accounts/{id}/");
    let mut names = vec![format!("{stem}manifest.json"), format!("{stem}verification-{original}.json")];
    names.extend(tables.iter().map(|table| format!("{stem}{table}.parquet")));
    names
}

fn create(path: &Path, bytes: &[u8]) -> Result<()> {
    let mut file = OpenOptions::new().write(true).create_new(true).open(path).map_err(|_| bad())?;
    file.write_all(bytes).and_then(|_| file.sync_all()).map_err(|_| bad())
}

pub(crate) fn table_shape(raw: &[u8]) -> Result<(u64, Vec<String>)> {
    let reader = SerializedFileReader::new(Bytes::copy_from_slice(raw)).map_err(|_| bad())?;
    let meta = reader.metadata().file_metadata();
    let rows = u64::try_from(meta.num_rows()).map_err(|_| bad())?;
    let columns = meta.schema_descr().columns().iter().map(|c| c.name().to_owned()).collect();
    Ok((rows, columns))
}

fn audit_version(plan: &Value) -> &'static str {
    if worker_trend62::supports_registered(plan) { worker_trend62::REGISTERED_AUDIT }
    else { "historical_exact_native_v1" }
}

/// Write only to a pre-created empty sibling directory. Source tables are
/// independently rehashed against the audited inventory and never modified.
pub(crate) fn package(plan: &Value, replay: &AuditedReplay, source: &Path, source_files: &Value,
    destination: &Path) -> Result<(Value, Value)> {
    let report = replay.report();
    check_evaluation(plan, report)?;
    let tables = tables(report)?;
    let physical = physical_accounts(report)?;
    let slots = report["physical_slots"].as_array().filter(|a| a.len() == physical.len()).ok_or_else(bad)?;
    let logical = report["accounts"].as_array().ok_or_else(bad)?;
    let cohort = &plan["execution"]["cohort"];
    let source = source.canonicalize().map_err(|_| bad())?;
    let destination_metadata = fs::symlink_metadata(destination).map_err(|_| bad())?;
    if !destination_metadata.is_dir() || is_link_or_reparse(&destination_metadata) { return Err(bad()); }
    let destination = destination.canonicalize().map_err(|_| bad())?;
    if destination == source || destination.starts_with(&source) || source.starts_with(&destination)
        || fs::read_dir(&destination).map_err(|_| bad())?.next().is_some()
        || worker::evidence_files(&source)? != *source_files
        || source_files.as_object().is_none_or(|files| files.len() != physical.len() * tables.len() + 1)
        || !wire::digest(wire::text(&source_files["receipt.json"], "sha256"))
        || source_files["receipt.json"]["sha256"] != report["replay_receipt_sha256"] {
        return Err(bad());
    }
    let historical = &report["historical_comparison"];
    if report["audit_version"] != "trend62_historical_diagnostic_v1" || historical["status"] != "passed"
        || report["evaluation"]["delivery_compatibility"]["status"] != "unavailable" {
        return Err(bad());
    }
    let account_root = destination.join("accounts");
    fs::create_dir(&account_root).map_err(|_| bad())?;
    let mut bindings: BTreeMap<String, (Value, Vec<String>)> = BTreeMap::new();
    for (index, audited) in physical.iter().enumerate() {
        let role = wire::text(audited, "role");
        let scenario = wire::text(audited, "scenario");
        let audit = &audited["independent_account_audit"];
        if audited["status"] != "passed" || !audited["audit_failure"].is_null()
            || audited["differences"].as_array().is_none_or(|rows| !rows.is_empty())
            || audit["schema"] != "qr-trend-native-independent-audit-v1" || audit["status"] != "passed"
            || audit["cohort"] != *cohort || audit["scenario"] != scenario
            || slots[index] != json!([role, scenario]) {
            return Err(bad());
        }
        let account = logical.iter().find(|a| wire::text(a, "role") == role && wire::text(a, "scenario") == scenario)
            .ok_or_else(bad)?;
        let id = wire::text(account, "computation_id");
        let identity = &account["identity"];
        if !wire::digest(id) || wire::hash(identity)? != id || identity["physical_role"] != role
            || identity["scenario"] != scenario || bindings.contains_key(id) {
            return Err(bad());
        }
        let original_name = format!("{role}:{scenario}");
        let original = &report["historical_result"]["accounts"][original_name.as_str()];
        let old_id = wire::text(original, "account_id");
        let old_manifest = wire::text(original, "manifest_sha256");
        if !wire::digest(old_id) || !wire::digest(old_manifest) || audited["original_account_id"] != old_id
            || audited["original_manifest_sha256"] != old_manifest {
            return Err(bad());
        }
        let dir = account_root.join(id);
        fs::create_dir(&dir).map_err(|_| bad())?;
        let mut schemas = Map::new();
        let evidence = evidence_names(id, old_id, &tables);
        for name in &tables {
            let filename = format!("{name}.parquet");
            let source_name = format!("account-{index:02}/{filename}");
            let source_ref = &source_files[source_name.as_str()];
            if source_ref != &audited["output_tables"][filename.as_str()] { return Err(bad()); }
            let raw = fs::read(source.join(&source_name)).map_err(|_| bad())?;
            if source_ref["bytes"].as_u64() != Some(raw.len() as u64) || source_ref["sha256"] != wire::sha256(&raw) {
                return Err(Error::bad("verified_evidence_changed"));
            }
            let (rows, columns) = table_shape(&raw)?;
            let cells = rows.checked_mul(columns.len() as u64).ok_or_else(bad)?;
            if columns.is_empty() || audited["compared_cells"][*name].as_u64() != Some(cells) { return Err(bad()); }
            create(&dir.join(&filename), &raw)?;
            schemas.insert((*name).to_owned(), json!({"file":filename,"sha256":source_ref["sha256"],"rows":rows,"columns":columns}));
        }
        let manifest = json!({"identity":identity,"audit":audit,"tables":schemas});
        let verification = json!({"new_account_id":id,"original_account_id":old_id,
            "original_manifest_sha256":old_manifest,"independent_audit":audit,
            "exact_table_comparison":{"status":"passed","tables":tables.len(),"compared_cells":audited["compared_cells"]}});
        create(&dir.join("manifest.json"), wire::canonical(&manifest)?.as_bytes())?;
        create(&dir.join(format!("verification-{old_id}.json")), wire::canonical(&verification)?.as_bytes())?;
        bindings.insert(id.to_owned(), (identity.clone(), evidence));
    }
    if bindings.len() != physical.len() { return Err(bad()); }
    let mut accounts = Vec::new();
    let mut seen = BTreeSet::new();
    for account in logical {
        let id = wire::text(account, "computation_id");
        let (identity, evidence) = bindings.get(id).ok_or_else(bad)?;
        let role = wire::text(account, "role");
        if &account["identity"] != identity || account["cohort"] != *cohort
            || !slots.contains(&json!([identity["physical_role"], identity["scenario"]])) || identity["scenario"] != account["scenario"]
            || !seen.insert((role, wire::text(account, "scenario"))) {
            return Err(bad());
        }
        accounts.push(json!({"role":account["role"],"cohort":account["cohort"],"scenario":account["scenario"],
            "computation_id":id,"evidence":evidence}));
    }
    if worker::evidence_files(&source)? != *source_files { return Err(Error::bad("verified_evidence_changed")); }
    let files = worker::evidence_files(&destination)?;
    if files.as_object().is_none_or(|m| m.len() != physical.len() * (tables.len() + 2)) { return Err(bad()); }
    let mut prepared = report.clone();
    prepared["accounts"] = Value::Array(accounts);
    prepared["audit_version"] = json!(audit_version(plan));
    prepared["input_files"] = source_files.clone();
    prepared["evaluation"]["delivery_compatibility"] = delivery_binding(plan, &prepared, &files)?;
    check_delivery(plan, &prepared, &files)?;
    Ok((prepared, files))
}

fn check_evaluation(plan: &Value, report: &Value) -> Result<()> {
    let historical = &report["historical_comparison"];
    let checked = &historical["evaluation"];
    let evaluation = &report["evaluation"];
    let original = &report["original_attestation"]["manifest"];
    let execution = &plan["execution"];
    let qualification = &evaluation["qualification"];
    let physical = physical_accounts(report)?.len();
    let planned = plan["accounts"].as_array().ok_or_else(bad)?;
    let pairs = planned.iter().filter(|account| account["role"] != "candidate").count();
    if historical["status"] != "passed" || historical["cohort"] != execution["cohort"]
        || historical["physical_accounts"] != physical || historical["logical_accounts"] != planned.len()
        || historical["evaluation_differences"].as_array().is_none_or(|rows| !rows.is_empty())
        || checked["status"] != "matched" || checked["differences"].as_array().is_none_or(|rows| !rows.is_empty())
        || evaluation["original_review_sha256"] != execution["economic_review_ref"]["sha256"]
        || !["comparisons", "cohorts"].iter().all(|name| evaluation[*name].as_object().is_some_and(|m| m.len() == pairs))
        || !["original_review_sha256", "comparisons", "cohorts", "stress_reference"].iter()
            .all(|name| evaluation[*name] == checked[*name])
        || qualification != &historical["historical_qualification"]
        || qualification["production_adoption_certified"] != false || qualification["live_opening_tradability_certified"] != false
        || qualification["limitations"]["opening_full_session_bar_lookahead"]["original_accounts_proven"] != physical {
        return Err(bad());
    }
    if worker_trend62::supports_registered(plan) {
        let result = &report["historical_result"];
        if report["registered_campaign"] != worker_trend62::registered_binding(plan)?
            || !report["original_attestation"].is_null() || !report["original_installation_ref"].is_null()
            || historical["schema"] != "qr-trend62-registered-verification-v1"
            || result["status"] != "completed" || result["delivery_comparison_id"] != execution["comparison_id"]
            || qualification["basis"] != "historical_exact_reproduction"
            || qualification["original_accounts_checked"] != physical {
            return Err(bad());
        }
    } else if !worker_trend62::supports(plan)
        || original["run_id"] != execution["original_run_id"]
        || original["artifact_ref"]["sha256"] != execution["original_artifact_sha256"]
        || original["plan_sha256"] != execution["original_plan_ref"]["sha256"]
        || report["original_installation_ref"] != execution["original_installation_ref"]
        || historical["original_run_id"] != original["run_id"]
        || historical["original_artifact_sha256"] != original["artifact_ref"]["sha256"]
        || !["original_review_sha256", "comparisons", "cohorts", "stress_reference", "qualification"].iter()
            .all(|name| trend_base_evaluation::compare_reference(&original["evaluation"][*name], &evaluation[*name]).is_empty()) {
        return Err(bad());
    }
    Ok(())
}

fn delivery_binding(plan: &Value, report: &Value, files: &Value) -> Result<Value> {
    let mut binding = json!({"status":"verified", "scope":worker_trend62::DELIVERY_SCOPE,
        "plan_sha256":wire::hash(plan)?, "evidence_sha256":wire::hash(files)?,
        "original_review_sha256":plan["execution"]["economic_review_ref"]["sha256"],
        "physical_accounts":physical_accounts(report)?.len(), "logical_accounts":plan["accounts"].as_array().ok_or_else(bad)?.len(),
        "members":files.as_object().ok_or_else(bad)?.len(),
        "independent_signal_certified":false, "pit_first_release_certified":false});
    if worker_trend62::supports_registered(plan) {
        binding["registered_campaign"] = report["registered_campaign"].clone();
    } else {
        binding["original_attestation_sha256"] = json!(wire::hash(&report["original_attestation"])?);
    }
    Ok(binding)
}

/// The independent proof signs the entire audited snapshot. The normal
/// signer also checks its exact plan, financial scope and member inventory.
pub(crate) fn check_delivery(plan: &Value, report: &Value, files: &Value) -> Result<()> {
    check_evaluation(plan, report)?;
    worker::checked_audit(plan, report)?;
    worker::checked_audit_files(report, files)?;
    let accounts = report["accounts"].as_array().ok_or_else(bad)?;
    let tables = tables(report)?;
    let originals = &report["historical_result"]["accounts"];
    let bases = &report["historical_result"]["base_accounts"];
    let mut members = BTreeSet::new();
    let mut identities = BTreeSet::new();
    for account in accounts {
        let role = wire::text(account, "role");
        let name = format!("{role}:{}", wire::text(account, "scenario"));
        let original = originals.get(&name).or_else(|| bases.get(&name)).ok_or_else(bad)?;
        let old_id = wire::text(original, "account_id");
        let id = wire::text(account, "computation_id");
        if !wire::digest(old_id) || account["evidence"] != json!(evidence_names(id, old_id, &tables)) {
            return Err(bad());
        }
        members.extend(evidence_names(id, old_id, &tables));
        identities.insert(id);
    }
    let physical = physical_accounts(report)?.len();
    if report["audit_version"] != audit_version(plan) || identities.len() != physical
        || members.len() != physical * (tables.len() + 2)
        || files.as_object().is_none_or(|m| m.len() != members.len())
        || report["evaluation"]["delivery_compatibility"] != delivery_binding(plan, report, files)? {
        return Err(bad());
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    #[ignore = "requires retained engineering release and original persisted replay"]
    fn audits_and_packages_retained_books_without_running_accounts() {
        use std::path::PathBuf;
        let path = |name| PathBuf::from(std::env::var_os(name).unwrap());
        let plan = wire::parse(&fs::read(path("QR_HISTORICAL_PLAN")).unwrap()).unwrap();
        let release = path("QR_HISTORICAL_RELEASE");
        let source = path("QR_HISTORICAL_REPLAY");
        let receipt = wire::parse(&fs::read(source.join("receipt.json")).unwrap()).unwrap();
        let input_files = worker::evidence_files(&source).unwrap();
        let (scope, trusted) = worker_trend62::prepare(&plan, &release).unwrap();
        let origin = trusted.for_plan(&plan).unwrap();
        let child_scope = worker_trend62::prepare_replay(&plan, &release, &origin).unwrap();
        assert_eq!(child_scope.physical_accounts(), scope.physical_accounts());
        assert_eq!(child_scope.logical_accounts(), scope.logical_accounts());
        let mut bad_origin = origin.clone();
        bad_origin["envelope"]["manifest"]["artifact_ref"]["sha256"] = json!("0".repeat(64));
        assert!(worker_trend62::prepare_replay(&plan, &release, &bad_origin).is_err());
        let audit = worker_trend62::audit(&plan, &release, &origin, &source, &input_files, &receipt).unwrap();
        let output = path("QR_HISTORICAL_REPACK");
        fs::create_dir(&output).unwrap();
        let (report, files) = package(&plan, &audit, &source, &input_files, &output).unwrap();
        assert!(check_delivery(&plan, &report, &files).is_ok());
        assert_eq!(files.as_object().unwrap().len(), scope.physical_accounts().len() * (scope.tables().len() + 2));
        let mut invalid = report.clone();
        invalid["accounts"][0]["evidence"].as_array_mut().unwrap().pop();
        assert!(check_delivery(&plan, &invalid, &files).is_err());
        let mut changed = plan.clone();
        changed["execution"]["original_installation_ref"]["path"] = json!(output.join("installation.json"));
        assert!(worker_trend62::prepare(&changed, &release).is_err());
        let x = &plan["execution"];
        let read = |key| fs::read(wire::text(&x[key], "path")).unwrap();
        let old = wire::parse(&read("original_plan_ref")).unwrap();
        let mut packet = wire::parse(&read("packet_ref")).unwrap();
        packet["cohorts"][scope.cohort()]["roles"]["candidate"]["parameters"]["policy_config_sha256"] = json!("a".repeat(64));
        let unsupported = crate::trend_replay::matrix::from_contract(&old, wire::canonical(&packet).unwrap().as_bytes(),
            &read("workload_ref"), &read("plan_ref")).unwrap_err();
        assert_eq!(unsupported.code, "unsupported_trend_native_signal_or_parameters");
        println!("{}", report["evaluation"]["delivery_compatibility"]);
    }

    #[test]
    #[ignore = "requires the frozen local plan and prior diagnostic response"]
    fn exact_scope_and_evaluation_reject_fixture_promotion_or_missing_evidence() {
        let load = |variable| wire::parse(&fs::read(std::env::var_os(variable).unwrap()).unwrap()).unwrap();
        let plan = load("QR_TREND62_CHECK_PLAN");
        let audit = load("QR_TREND62_CHECK_AUDIT");
        let report = &audit["audit"]["report"];
        let files = &audit["audit"]["files"];
        assert!(worker::complete_runner_available(&plan));
        let mut changed = plan.clone();
        changed["build_sha256"] = json!("f".repeat(64));
        assert!(worker::complete_runner_available(&changed));
        changed["execution"]["cohort"] = Value::Null;
        assert!(worker::complete_runner_available(&changed));
        assert_eq!(worker_trend62::prepare(&changed, Path::new("unused")).err().unwrap().code, "unsupported_trend62_rust_plan");
        changed = plan.clone();
        changed["accounts"].as_array_mut().unwrap().pop();
        assert!(worker::checked_audit(&changed, report).is_err());
        changed = plan.clone();
        changed["execution"]["schema"] = json!("qr-historical-unspecified-v1");
        assert!(!worker::complete_runner_available(&changed));
        assert!(check_evaluation(&plan, report).is_ok());
        assert!(check_delivery(&plan, report, files).is_err());
        let mut changed = report.clone();
        changed["evaluation"]["delivery_compatibility"] = json!({"status":"verified", "scope":"engineering_fixture"});
        assert!(check_delivery(&plan, &changed, files).is_err());
        changed = report.clone();
        changed["evaluation"]["original_review_sha256"] = json!("f".repeat(64));
        assert!(check_evaluation(&plan, &changed).is_err());
        changed = report.clone();
        changed["historical_comparison"]["evaluation_differences"] = Value::Null;
        assert!(check_evaluation(&plan, &changed).is_err());
        changed = report.clone();
        changed["evaluation"]["qualification"]["live_opening_tradability_certified"] = json!(true);
        assert!(check_evaluation(&plan, &changed).is_err());
    }
}
