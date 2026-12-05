//! Historical trend engineering replay and audit for an approved native definition.
use crate::{attestation, error::{Error, Result}, plan, queue::Store, trend_replay,
    trend_base_tables, trend_base_verify, wire};
use serde_json::{json, Value};
use std::{fs::{self, OpenOptions}, io::Write, path::{Path, PathBuf}};

pub(crate) const SCHEMA: &str = "qr-trend62-rust-historical-v1";
pub(crate) const DELIVERY_SCOPE: &str = "trend_historical_engineering";

fn bad() -> Error { Error::bad("unsupported_trend62_rust_plan") }

fn bytes(reference: &Value) -> Result<Vec<u8>> {
    let path = Path::new(wire::text(reference, "path"));
    let digest = wire::text(reference, "sha256");
    if !wire::fields(reference, &["path", "sha256", "bytes"]) || !path.is_absolute() || !wire::digest(digest) {
        return Err(bad());
    }
    let raw = fs::read(path).map_err(|_| bad())?;
    if reference["bytes"].as_u64() != Some(raw.len() as u64) || wire::sha256(&raw) != digest { return Err(bad()); }
    Ok(raw)
}

struct Inputs {
    original_plan: Value,
    scope: trend_replay::matrix::MatrixPlan,
    review: Vec<u8>,
    original_result: Value,
    original_install: Value,
}

/// The path selects a retained installation under the operator's release
/// directory. Its registration supplies the trust key and CAS namespace.
fn registered_release(current: &Path, reference: &Value) -> Result<PathBuf> {
    let path = Path::new(wire::text(reference, "path"));
    let directory = path.parent().ok_or_else(bad)?;
    if path.file_name().and_then(|n| n.to_str()) != Some("installation.json")
        || !fs::symlink_metadata(directory).is_ok_and(|m|
            m.is_dir() && !crate::worker_isolation::is_link_or_reparse(&m)) {
        return Err(bad());
    }
    let installation = crate::checked_file(path)?;
    let registered = installation.parent().ok_or_else(bad)?;
    let own = current.canonicalize().map_err(|_| bad())?;
    if registered == own || registered.parent() != own.parent() { return Err(bad()); }
    Ok(registered.to_path_buf())
}

fn inputs(new_plan: &Value, release: &Path) -> Result<Inputs> {
    if !supports(new_plan) { return Err(bad()); }
    let x = &new_plan["execution"];
    if !wire::fields(x, &["schema", "cohort", "run_id", "workspace", "comparison_id", "plan_ref", "result_ref", "original_plan_ref", "packet_ref", "workload_ref",
        "economic_review_ref", "source_refs", "original_installation_ref", "original_run_id", "original_artifact_sha256"])
        || !wire::token(wire::text(x, "cohort")) || new_plan["lane"] != "trend_following"
        || !wire::run_id(wire::text(x, "original_run_id")) || !wire::digest(wire::text(x, "original_artifact_sha256")) {
        return Err(bad());
    }
    let original_release = registered_release(release, &x["original_installation_ref"])?;
    let trusted_path = original_release.join("installation.json");
    let installation_raw = fs::read(trusted_path).map_err(|_| bad())?;
    if x["original_installation_ref"]["bytes"].as_u64() != Some(installation_raw.len() as u64)
        || x["original_installation_ref"]["sha256"] != wire::sha256(&installation_raw) { return Err(bad()); }
    let original_install = wire::parse(&installation_raw)?;
    let original_plan = wire::parse(&bytes(&x["original_plan_ref"])?)?;
    plan::check_plan(&original_plan)?;
    let principal = original_plan["principals"][0].as_str().ok_or_else(bad)?;
    let plans = original_release.join("plans");
    if !fs::symlink_metadata(&plans).is_ok_and(|m| m.is_dir() && !crate::worker_isolation::is_link_or_reparse(&m)) {
        return Err(bad());
    }
    let approved = plan::Registry::new(&json!([]), Some(&plans))?.get(wire::text(&original_plan, "trial_id"),
        wire::text(&original_plan, "definition_sha256"), principal)?;
    if approved != original_plan || original_install["environment"] != "engineering"
        || original_install["build_sha256"] != original_plan["build_sha256"] { return Err(bad()); }

    let packet = bytes(&x["packet_ref"])?;
    let workload = bytes(&x["workload_ref"])?;
    let review = bytes(&x["economic_review_ref"])?;
    let research = bytes(&x["plan_ref"])?;
    let original_result = wire::parse(&bytes(&x["result_ref"])?)?;
    let old = &original_plan["execution"];
    if !["cohort", "workload_ref", "economic_review_ref", "comparison_id", "run_id", "workspace", "plan_ref", "result_ref"]
        .iter().all(|key| x[*key] == old[*key])
        || new_plan["trial_id"] != x["comparison_id"] || new_plan["plan_revision"] != x["plan_ref"]["sha256"]
        || original_result["status"] != "completed" || original_result["item_id"] != wire::parse(&workload)?["item_id"]
        || original_result["delivery_comparison_id"] != x["comparison_id"]
        || original_result["plan_id"] != wire::hash(&wire::parse(&research)?)?
        || !["task_id", "lane", "definition_sha256", "disclosure", "principals"].iter().all(|k| new_plan[*k] == original_plan[*k])
        || plan::account_matrix(&new_plan["accounts"], true)? != plan::account_matrix(&original_plan["accounts"], true)? {
        return Err(bad());
    }
    let cohort = wire::text(x, "cohort");
    let packet_value = wire::parse(&packet)?;
    if !wire::fields(&x["source_refs"], &["quotes", "events", "runtime"])
        || !["quotes", "events", "runtime"].iter().all(|k|
            x["source_refs"][*k] == packet_value["cohorts"][cohort]["references"][*k]) { return Err(bad()); }
    let scope = trend_replay::matrix::from_contract(&original_plan, &packet, &workload, &research)?;
    scope.original_review(&review)?;
    Ok(Inputs { original_plan, scope, review, original_result, original_install })
}

/// Identify the historical adapter's schema. The adapter's preflight uses
/// original signed inputs and account capabilities to validate the contract.
pub(crate) fn supports(plan: &Value) -> bool {
    plan["runner"] == "historical" && plan["execution"]["schema"] == SCHEMA && plan::check_plan(plan).is_ok()
}

/// Parent-only read of the original authoritative MySQL job, catalog and CAS.
/// This uses the worker's central connection settings and performs no writes.
pub(crate) struct VerifiedOriginal {
    plan_sha256: String,
    evidence: Value,
}

impl VerifiedOriginal {
    pub(crate) fn for_plan(&self, plan: &Value) -> Result<Value> {
        if wire::hash(plan)? != self.plan_sha256 { return Err(bad()); }
        Ok(self.evidence.clone())
    }
}

/// Verify the original job, its authenticated envelope and every archived
/// object before claiming a new historical replay. New-strategy runners do not
/// need this legacy evidence path.
pub(crate) fn prepare(plan: &Value, release: &Path) -> Result<(trend_replay::matrix::MatrixPlan, VerifiedOriginal)> {
    let input = inputs(plan, release)?;
    let original_store = Store::new(wire::text(&input.original_install, "store_prefix"), "engineering")?;
    let x = &plan["execution"];
    let run = wire::text(x, "original_run_id");
    let job = original_store.get(run)?.ok_or_else(bad)?;
    if job["state"] != "succeeded" || job["run_id"] != run || job["plan_sha256"] != wire::hash(&input.original_plan)?
        || job["trial_id"] != input.original_plan["trial_id"] || job["definition_sha256"] != input.original_plan["definition_sha256"]
        || !input.original_plan["principals"].as_array().is_some_and(|p| p.contains(&job["principal"])) { return Err(bad()); }
    let envelope = &job["attestation"];
    let manifest = attestation::verify_manifest(envelope, &input.original_install, &input.original_plan, run)?;
    let archive = Path::new(wire::text(&input.original_install, "archive_root"));
    if !archive.is_absolute() || manifest["artifact_ref"]["sha256"] != x["original_artifact_sha256"]
        || manifest["audit_version"] != "historical_exact_native_v1" { return Err(bad()); }
    attestation::verify_members(manifest, archive, &original_store)?;
    input.scope.verified_source()?;
    let original = VerifiedOriginal { plan_sha256: wire::hash(plan)?,
        evidence: json!({"schema":"qr-trend62-original-evidence-v1", "envelope":envelope}) };
    Ok((input.scope, original))
}

/// Reconstruct the replay inputs from the frozen plan and old signed receipt.
/// The coordinator already checked the authoritative old job and CAS catalog.
pub(crate) fn prepare_replay(plan: &Value, release: &Path, origin: &Value) -> Result<trend_replay::matrix::MatrixPlan> {
    if !wire::fields(origin, &["schema", "envelope"]) || origin["schema"] != "qr-trend62-original-evidence-v1" {
        return Err(bad());
    }
    let input = inputs(plan, release)?;
    let x = &plan["execution"];
    let manifest = attestation::verify_manifest(&origin["envelope"], &input.original_install,
        &input.original_plan, wire::text(x, "original_run_id"))?;
    if manifest["artifact_ref"]["sha256"] != x["original_artifact_sha256"]
        || manifest["audit_version"] != "historical_exact_native_v1" {
        return Err(bad());
    }
    Ok(input.scope)
}

fn create(path: &Path, raw: &[u8]) -> Result<Value> {
    let mut file = OpenOptions::new().write(true).create_new(true).open(path)
        .map_err(|_| Error::bad("trend62_output_create_failed"))?;
    file.write_all(raw).and_then(|_| file.sync_all()).map_err(|_| Error::bad("trend62_output_write_failed"))?;
    Ok(json!({"sha256":wire::sha256(raw),"bytes":raw.len()}))
}

/// Execute the one approved matrix once into a fresh run directory. No prior
/// account, checkpoint, interrupted stage or retry is read by this function.
pub(crate) fn replay(scope: &trend_replay::matrix::MatrixPlan, plan: &Value, output: &Path) -> Result<Value> {
    if !output.is_absolute() || !fs::symlink_metadata(output).is_ok_and(|m|
        m.is_dir() && !crate::worker_isolation::is_link_or_reparse(&m))
        || fs::read_dir(output).map_err(|_| Error::bad("trend62_output_create_failed"))?.next().is_some() {
        return Err(Error::bad("trend62_output_create_failed"));
    }
    let mut accounts = Vec::new();
    let work = trend_replay::matrix::execute_frozen(scope, |index, job, book| {
        let dir = output.join(format!("account-{index:02}"));
        fs::create_dir(&dir).map_err(|_| Error::bad("trend62_output_create_failed"))?;
        let mut tables = serde_json::Map::new();
        for (name, raw) in trend_base_tables::encode_native_book(&book)? {
            if !table_member(scope, &name) { return Err(bad()); }
            tables.insert(name.clone(), create(&dir.join(name), &raw)?);
        }
        if tables.len() != scope.tables().len() { return Err(bad()); }
        accounts.push(json!({"index":index,"role":job.role,"scenario":job.scenario,"tables":tables}));
        Ok(())
    })?;
    let logical:Vec<_> = scope.logical_accounts().iter().map(|a|
        json!({"role":a.role,"scenario":a.scenario,"physical":a.physical})).collect();
    let receipt = json!({"schema":"qr-trend62-rust-replay-v1","plan_sha256":wire::hash(plan)?,
        "execution_sha256":wire::hash(&plan["execution"])?,"cohort":scope.cohort(),
        "accounts":accounts,"logical_accounts":logical,"work":work});
    create(&output.join("receipt.json"), wire::canonical(&receipt)?.as_bytes())?;
    Ok(receipt)
}

fn table_member(scope: &trend_replay::matrix::MatrixPlan, name: &str) -> bool {
    name.strip_suffix(".parquet").is_some_and(|name| scope.tables().iter().any(|table| table == name))
}

fn checked_receipt(plan: &Value, scope: &trend_replay::matrix::MatrixPlan, receipt: &Value, files: &Value) -> Result<()> {
    if !wire::fields(receipt, &["schema", "plan_sha256", "execution_sha256", "cohort", "accounts", "logical_accounts", "work"])
        || receipt["schema"] != "qr-trend62-rust-replay-v1" || receipt["plan_sha256"] != wire::hash(plan)?
        || receipt["execution_sha256"] != wire::hash(&plan["execution"])? || receipt["cohort"] != scope.cohort() {
        return Err(bad());
    }
    let accounts = receipt["accounts"].as_array().filter(|a| a.len() == scope.physical_accounts().len()).ok_or_else(bad)?;
    for (index, physical) in scope.physical_accounts().iter().enumerate() {
        let row = &accounts[index];
        if !wire::fields(row, &["index", "role", "scenario", "tables"]) || row["index"].as_u64() != Some(index as u64)
            || row["role"] != physical.role || row["scenario"] != physical.scenario
            || row["tables"].as_object().is_none_or(|tables| tables.len() != scope.tables().len()) {
            return Err(bad());
        }
        for table in scope.tables() {
            let name = format!("{table}.parquet");
            let relative = format!("account-{index:02}/{name}");
            if row["tables"][&name] != files[relative.as_str()] || row["tables"][&name].is_null() { return Err(bad()); }
        }
    }
    let logical:Vec<_> = scope.logical_accounts().iter().map(|a|
        json!({"role":a.role,"scenario":a.scenario,"physical":a.physical})).collect();
    if receipt["logical_accounts"] != Value::Array(logical) { return Err(bad()); }
    let raw = wire::canonical(receipt)?.into_bytes();
    if files["receipt.json"]["sha256"] != wire::sha256(&raw)
        || files["receipt.json"]["bytes"].as_u64() != Some(raw.len() as u64) { return Err(bad()); }
    Ok(())
}

/// Verify signed original bytes and every persisted new table again inside the
/// audit process. The parent first checks the original MySQL catalog and CAS.
pub(crate) struct AuditedReplay(Value);

impl AuditedReplay {
    pub(crate) fn report(&self) -> &Value { &self.0 }
}

pub(crate) fn audit(new_plan: &Value, release: &Path, origin: &Value, output: &Path, files: &Value, receipt: &Value) -> Result<AuditedReplay> {
    if !wire::fields(origin, &["schema", "envelope"]) || origin["schema"] != "qr-trend62-original-evidence-v1" {
        return Err(bad());
    }
    let input = inputs(new_plan, release)?;
    let scope = &input.scope;
    checked_receipt(new_plan, scope, receipt, files)?;
    let archive = Path::new(wire::text(&input.original_install, "archive_root"));
    if !archive.is_absolute() { return Err(bad()); }
    let read_original = |reference: &Value| -> Result<Vec<u8>> {
        let sha = wire::text(reference, "sha256");
        if !wire::digest(sha) { return Err(bad()); }
        let path = archive.join("quant_research").join("objects").join("sha256")
            .join(&sha[..2]).join(&sha[2..4]).join(sha);
        fs::read(path).map_err(|_| bad())
    };
    let read_output = |index: usize, name: &str| -> Result<Vec<u8>> {
        if index >= scope.physical_accounts().len() || !table_member(scope, name) { return Err(bad()); }
        let relative = format!("account-{index:02}/{name}");
        let reference = &files[relative.as_str()];
        let raw = fs::read(output.join(&relative)).map_err(|_| bad())?;
        if reference["sha256"] != wire::sha256(&raw) || reference["bytes"].as_u64() != Some(raw.len() as u64) {
            return Err(Error::bad("verified_evidence_changed"));
        }
        Ok(raw)
    };
    let x = &new_plan["execution"];
    let verified = trend_base_verify::audit_contract(scope, &input.original_plan, &input.review,
        &origin["envelope"], &input.original_install, wire::text(x, "original_run_id"),
        wire::text(x, "original_artifact_sha256"), read_original, read_output)?;
    if verified["status"] != "passed" { return Err(Error::bad("trend62_independent_audit_failed")); }
    let reports = verified["accounts"].as_array().filter(|a| a.len() == scope.physical_accounts().len()).ok_or_else(bad)?;
    let originals = input.original_result["accounts"].as_object().filter(|a| a.len() == scope.physical_accounts().len()).ok_or_else(bad)?;
    let bases = input.original_result["base_accounts"].as_object().filter(|a| a.len() == scope.logical_accounts().len() - scope.physical_accounts().len()).ok_or_else(bad)?;
    let mut identities = Vec::new();
    for (index, physical) in scope.physical_accounts().iter().enumerate() {
        if reports[index]["role"] != physical.role || reports[index]["scenario"] != physical.scenario {
            return Err(bad());
        }
        let original_name = format!("{}:{}", physical.role, physical.scenario);
        let original = originals.get(&original_name).ok_or_else(bad)?;
        if original["account_id"] != physical.original_account_id
            || original["identity"] != physical.original_identity || original["audit"]["status"] != "passed"
            || !wire::digest(wire::text(original, "manifest_sha256"))
            || original["manifest_sha256"] != reports[index]["original_manifest_sha256"] {
            return Err(bad());
        }
        let tables = &reports[index]["output_tables"];
        let mut evidence = Vec::new();
        for table in scope.tables() {
            let name = format!("{table}.parquet");
            let relative = format!("account-{index:02}/{name}");
            if files[relative.as_str()] != tables[&name] { return Err(Error::bad("verified_evidence_changed")); }
            evidence.push(Value::String(relative));
        }
        let identity = json!({"schema":"qr-rust-trend62-account-v1", "plan_sha256":wire::hash(new_plan)?,
            "execution_sha256":wire::hash(&new_plan["execution"])?, "sources":new_plan["execution"]["source_refs"],
            "computation_files":{"rust_executable_sha256":new_plan["build_sha256"]},
            "engine":"rust_trend62", "physical_role":physical.role, "cohort":scope.cohort(),
            "scenario":physical.scenario, "fire":false, "cost":if physical.slippage_bps == 10 {2.0} else {1.0},
            "delay":physical.delay, "withdrawal":false, "initial_cash":100_000.0,
            "formed_output_format":"parquet_sha256_bytes", "targets_ref":tables["targets.parquet"],
            "decisions_ref":tables["decisions.parquet"], "execution_contract_ref":tables["execution_contract.parquet"]});
        identities.push((wire::hash(&identity)?, identity, evidence));
    }
    let mut accounts = Vec::new();
    for logical in scope.logical_accounts() {
        let (id, identity, evidence) = identities.get(logical.physical).ok_or_else(bad)?;
        let physical = &scope.physical_accounts()[logical.physical];
        if physical.role != logical.role {
            let base = bases.get(&format!("{}:{}", logical.role, logical.scenario)).ok_or_else(bad)?;
            let native = originals.get(&format!("{}:{}", physical.role, physical.scenario)).ok_or_else(bad)?;
            if ["account_id", "manifest_sha256", "identity", "audit"].iter().any(|key| base[*key] != native[*key]) {
                return Err(bad());
            }
        }
        accounts.push(json!({"role":logical.role, "cohort":scope.cohort(), "scenario":logical.scenario,
            "computation_id":id, "identity":identity, "evidence":evidence}));
    }
    let evaluation = &verified["evaluation"];
    Ok(AuditedReplay(json!({"audit_version":"trend62_historical_diagnostic_v1", "accounts":accounts,
        "replay_receipt_sha256":wire::hash(receipt)?, "required_tables":scope.tables(),
        "physical_slots":scope.physical_accounts().iter().map(|job| json!([job.role, job.scenario])).collect::<Vec<_>>(),
        "historical_comparison":verified, "historical_result":input.original_result,
        "original_attestation":origin["envelope"],
        "original_installation_ref":new_plan["execution"]["original_installation_ref"],
        "evaluation":{"cohorts":evaluation["cohorts"],"comparisons":evaluation["comparisons"],
            "original_review_sha256":evaluation["original_review_sha256"],
            "qualification":verified["historical_qualification"], "stress_reference":evaluation["stress_reference"],
            "limitations":["strategy signals and decision records match the signed historical replay; independent strategy implementation was not audited",
                "historical opening execution used full-session bars", "point-in-time first-release and live opening tradability remain uncertified"],
            "delivery_compatibility":{"status":"unavailable", "reason":"audited tables await delivery packaging"}}})))
}
