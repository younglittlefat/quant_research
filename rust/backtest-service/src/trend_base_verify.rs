//! Complete read-only historical TREND62 comparison against a signed receipt.
//!
//! The caller supplies a trusted original release configuration, original
//! receipt, archive reader and independently persisted new bytes. This module
//! neither schedules a replay nor issues an auditor declaration or signature.
use crate::{attestation, error::{Error, Result}, trend_base_evaluation, trend_base_readback,
            trend_replay, wire};
use serde_json::{json, Map, Value};
use std::collections::{BTreeMap, BTreeSet};

pub(crate) const ORIGINAL_ENGINE: &str = "d5a5961ccb365d54d5bed71e719c03db3dbdf4d810260f7c0306752597e8394f";
fn bad() -> Error { Error::bad("trend_signed_historical_verification_failed") }

fn checked(reference: &Value, load: &mut impl FnMut(&Value) -> Result<Vec<u8>>) -> Result<Vec<u8>> {
    let sha = wire::text(reference,"sha256");
    if !wire::digest(sha) { return Err(bad()); }
    let bytes = load(reference)?;
    if reference["bytes"].as_u64() != Some(bytes.len() as u64) || wire::sha256(&bytes) != sha {
        return Err(bad());
    }
    Ok(bytes)
}

pub(crate) fn qualification(jobs: &[trend_replay::matrix::AccountJob]) -> Result<Value> {
    if jobs.is_empty() { return Err(bad()); }
    for job in jobs {
        let identity = &job.original_identity;
        let cost = if job.slippage_bps == 10 {2.0} else {1.0};
        if wire::hash(identity)? != job.original_account_id || identity["engine"] != "SignalTrend"
            || identity["cost"].as_f64() != Some(cost) || identity["delay"].as_u64() != Some(job.delay as u64)
            || identity["withdrawal"] != false || identity["initial_cash"].as_f64() != Some(100_000.0)
            || identity["computation_files"]["markets/trend_account.py"] != ORIGINAL_ENGINE { return Err(bad()); }
    }
    Ok(json!({"schema":"qr-backtest-qualification-v1","basis":"historical_exact_reproduction",
        "live_opening_tradability_certified":false,"production_adoption_certified":false,
        "reproduced":["original_account_tables","original_economic_evaluation"],"original_accounts_checked":jobs.len(),
        "limitations":{"opening_full_session_bar_lookahead":{"status":"confirmed",
            "original_accounts_proven":jobs.len(),"original_accounts_unproven":0,"proof_sha256":[ORIGINAL_ENGINE]}}}))
}

fn audit_book(
    scope: &trend_replay::matrix::MatrixPlan, job: &trend_replay::matrix::AccountJob,
    source: &crate::trend_signal_source::SourceProjection, expected: &Value,
    mut load_output: impl FnMut(&str) -> Result<Vec<u8>>,
) -> Result<(Value, Value)> {
    let mut output_refs = Map::new();
    let actual = trend_base_readback::decode_book(|name| {
        let bytes = load_output(name)?;
        output_refs.insert(name.to_owned(),json!({"sha256":wire::sha256(&bytes),"bytes":bytes.len()}));
        Ok(bytes)
    })?;
    let (counts,differences) = trend_base_readback::compare_original_differences(&actual, expected)?;
    let audit = trend_replay::audit::audit_verified_source(&actual,source,scope.cohort(),&job.scenario);
    let (audit_result,audit_failure) = match audit {
        Ok(value) => (value,Value::Null),
        Err(error) => (Value::Null,json!({"code":error.code})),
    };
    let passed = differences.is_empty() && audit_failure.is_null();
    let report = json!({"role":job.role,"scenario":job.scenario,
        "original_account_id":job.original_account_id,"output_tables":output_refs,
        "compared_cells":counts,"differences":differences,"independent_account_audit":audit_result,
        "audit_failure":audit_failure,"status":if passed {"passed"} else {"failed"}});
    Ok((actual,report))
}

/// Compare fresh, persisted books with the registered campaign's original books.
/// The original loader checks the manifest and every table against that registration.
pub(crate) fn audit_registered(
    scope: &trend_replay::matrix::MatrixPlan, review: &[u8],
    mut load_original: impl FnMut(&trend_replay::matrix::AccountJob) -> Result<(Value, String)>,
    mut load_output: impl FnMut(usize, &str) -> Result<Vec<u8>>,
) -> Result<Value> {
    let source = scope.verified_source()?;
    let mut books = Vec::new();
    let mut accounts = Vec::new();
    for (index, job) in scope.physical_accounts().iter().enumerate() {
        let (expected, manifest) = load_original(job)?;
        let (actual, mut report) = audit_book(scope, job, &source, &expected, |name| load_output(index, name))?;
        if report["status"] != "passed" { return Err(Error::bad("trend62_independent_audit_failed")); }
        report["original_manifest_sha256"] = json!(manifest);
        accounts.push(report);
        books.push(actual);
    }
    let evaluation = trend_base_evaluation::evaluate(scope, &books, review)?;
    if evaluation["status"] != "matched" { return Err(Error::bad("trend62_original_evaluation_differs")); }
    Ok(json!({"schema":"qr-trend62-registered-verification-v1","status":"passed","cohort":scope.cohort(),
        "physical_accounts":scope.physical_accounts().len(),"logical_accounts":scope.logical_accounts().len(),
        "accounts":accounts,"evaluation":evaluation,"evaluation_differences":evaluation["differences"],
        "historical_qualification":qualification(scope.physical_accounts())?}))
}

/// Verify the original receipt using the supplied *trusted* release settings;
/// verify its artifact bundle and every signed account evidence member; read
/// and reconcile each distinct output book; compare the required tables to the
/// signed Python originals; then check historical evaluation and stress.
///
/// `plan` is the authenticated **original Python** plan and its original
/// build identity, not a new Rust service job plan. The worker must separately
/// authenticate the Rust plan/build and match its full role/cohort/scenario,
/// source and output contract to this verified historical scope. Never assign
/// the old build or original computation identities to the new job.
///
/// `load_original` must resolve from the original release's authenticated CAS
/// and catalog, not the new engineering archive. The module re-hashes every
/// returned byte sequence. `load_output(index, filename)` reads the actual
/// persisted new files. The returned hashes must be rebound to the worker's
/// protected audit snapshot before any auditor signs. No self-reported hash
/// is treated as a source proof.
///
/// An exact historical match proves only parity to the authenticated historical
/// Python result. It is not an independent implementation of the strategy
/// signal, proof of point-in-time first release, or a live-opening/adoption gate.
pub fn audit_historical(
    plan: &Value, packet: &[u8], workload: &[u8], review: &[u8],
    envelope: &Value, trusted_original_settings: &Value, original_run_id: &str,
    load_original: impl FnMut(&Value) -> Result<Vec<u8>>,
    load_output: impl FnMut(usize, &str) -> Result<Vec<u8>>,
) -> Result<Value> {
    let scope = trend_replay::matrix::from_original(plan, packet, workload)?;
    let artifact = wire::text(&envelope["manifest"]["artifact_ref"], "sha256");
    audit_contract(&scope, plan, review, envelope, trusted_original_settings, original_run_id,
        artifact, load_original, load_output)
}

pub(crate) fn audit_contract(
    scope: &trend_replay::matrix::MatrixPlan, plan: &Value, review: &[u8],
    envelope: &Value, trusted_original_settings: &Value, original_run_id: &str, expected_artifact: &str,
    mut load_original: impl FnMut(&Value) -> Result<Vec<u8>>,
    mut load_output: impl FnMut(usize, &str) -> Result<Vec<u8>>,
) -> Result<Value> {
    let manifest = attestation::verify_manifest(envelope, trusted_original_settings, plan, original_run_id)?;
    if !wire::digest(expected_artifact) || manifest["artifact_ref"]["sha256"] != expected_artifact
        || manifest["audit_version"] != "historical_exact_native_v1" { return Err(bad()); }
    let bundle_bytes = checked(&manifest["artifact_ref"],&mut load_original)?;
    let bundle = wire::parse(&bundle_bytes)?;
    let bundle_files = bundle["files"].as_object().filter(|v| !v.is_empty() && bundle["schema"] == 1)
        .ok_or_else(bad)?;
    let signed_accounts = manifest["accounts"].as_array().ok_or_else(bad)?;
    let mut signed = BTreeMap::new();
    for account in signed_accounts {
        if account["cohort"] != scope.cohort() { return Err(bad()); }
        let key = (wire::text(account,"role"),wire::text(account,"scenario"));
        if signed.insert(key,account).is_some() { return Err(bad()); }
    }
    if signed.len() != scope.logical_accounts().len() { return Err(bad()); }
    for logical in scope.logical_accounts() {
        let physical = &scope.physical_accounts()[logical.physical];
        let native = *signed.get(&(physical.role.as_str(),physical.scenario.as_str())).ok_or_else(bad)?;
        let alias = *signed.get(&(logical.role.as_str(),logical.scenario.as_str())).ok_or_else(bad)?;
        if native["computation_id"] != alias["computation_id"] || native["evidence"] != alias["evidence"] {
            return Err(bad());
        }
    }
    let source = scope.verified_source()?;
    let mut books = Vec::new();
    let mut account_reports = Vec::new();
    let mut failed = false;
    for (index, job) in scope.physical_accounts().iter().enumerate() {
        let original = *signed.get(&(job.role.as_str(),job.scenario.as_str())).ok_or_else(bad)?;
        let computation = wire::text(original,"computation_id");
        if !wire::digest(computation) { return Err(bad()); }
        let mut members = BTreeMap::new();
        let mut seen = BTreeSet::new();
        let folder = format!("accounts/{computation}/");
        for reference in original["evidence"].as_array().filter(|a| a.len() == scope.tables().len() + 2).ok_or_else(bad)? {
            let path = wire::text(reference,"path");
            if !wire::fields(reference,&["path","sha256","bytes"]) || !wire::member_name(path)
                || !seen.insert(path) { return Err(bad()); }
            let bundle_ref = bundle_files.get(path).ok_or_else(bad)?;
            if bundle_ref["sha256"] != reference["sha256"] || bundle_ref["byte_size"] != reference["bytes"] {
                return Err(bad());
            }
            let name = path.strip_prefix(&folder).filter(|name| !name.contains('/')).ok_or_else(bad)?;
            if members.insert(name.to_owned(),checked(reference,&mut load_original)?).is_some() { return Err(bad()); }
        }
        let original_manifest = wire::parse(members.get("manifest.json").ok_or_else(bad)?)?;
        if wire::hash(&original_manifest["identity"])? != computation || original_manifest["audit"]["status"] != "passed" {
            return Err(bad());
        }
        let verification_name = format!("verification-{}.json",job.original_account_id);
        let verification = wire::parse(members.get(&verification_name).ok_or_else(bad)?)?;
        let original_manifest_sha256 = wire::text(&verification, "original_manifest_sha256");
        if verification["original_account_id"] != job.original_account_id
            || !wire::digest(original_manifest_sha256)
            || verification["new_account_id"] != computation
            || verification["exact_table_comparison"]["status"] != "passed"
            || verification["exact_table_comparison"]["tables"] != scope.tables().len()
            || verification["independent_audit"] != original_manifest["audit"] { return Err(bad()); }
        let tables = original_manifest["tables"].as_object().filter(|m| m.len() == scope.tables().len()).ok_or_else(bad)?;
        for name in scope.tables() {
            let filename = format!("{name}.parquet");
            let table = tables.get(name).ok_or_else(bad)?;
            if table["file"] != filename
                || table["sha256"] != wire::sha256(members.get(&filename).ok_or_else(bad)?) {
                return Err(bad());
            }
        }
        let expected = trend_base_readback::decode_book(|name| members.get(name).cloned().ok_or_else(bad))?;
        let (actual, mut report) = audit_book(scope, job, &source, &expected, |name| load_output(index,name))?;
        failed |= report["status"] != "passed";
        report["original_manifest_sha256"] = json!(original_manifest_sha256);
        report["signed_computation_id"] = json!(computation);
        account_reports.push(report);
        books.push(actual);
    }
    let evaluation = trend_base_evaluation::evaluate(scope,&books,review);
    let mut evaluation_differences = Vec::new();
    let mut checked_qualification = Value::Null;
    let evaluation = match evaluation {
        Ok(value) => {
            let signed_evaluation = &manifest["evaluation"];
            for field in ["original_review_sha256","comparisons","cohorts","stress_reference"] {
                for mut difference in trend_base_evaluation::compare_reference(&signed_evaluation[field],&value[field]) {
                    if let Some(path) = difference["path"].as_str() {
                        difference["path"] = json!(format!("/{field}{path}"));
                    }
                    evaluation_differences.push(difference);
                }
            }
            let q = qualification(scope.physical_accounts())?;
            for mut difference in trend_base_evaluation::compare_reference(&signed_evaluation["qualification"],&q) {
                if let Some(path) = difference["path"].as_str() {
                    difference["path"] = json!(format!("/qualification{path}"));
                }
                evaluation_differences.push(difference);
            }
            if value["status"] != "matched" || !evaluation_differences.is_empty() { failed = true; }
            if !failed { checked_qualification = q; }
            value
        },
        Err(error) => { failed = true; json!({"status":"failed","code":error.code}) },
    };
    Ok(json!({"schema":"qr-trend62-historical-independent-verification-v1",
        "status":if failed {"failed"} else {"passed"},"cohort":scope.cohort(),
        "original_run_id":original_run_id,"original_artifact_sha256":expected_artifact,
        "physical_accounts":scope.physical_accounts().len(),"logical_accounts":scope.logical_accounts().len(),"accounts":account_reports,
        "evaluation":evaluation,"evaluation_differences":evaluation_differences,
        "historical_qualification":checked_qualification,
        "limitations":["independent signal implementation not provided; full targets and decisions match signed historical Python accounts",
                       "historical source used full-session bars at simulated open",
                       "point-in-time first-release and live opening tradability remain uncertified",
                       "original Python plan verified; a new Rust plan and build require separate worker binding",
                       "audit report is not a signed auditor statement or service adoption"]}))
}
