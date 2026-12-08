//! Assembly of an engineering attestation from an already independently
//! verified snapshot. This module does not establish audit independence,
//! protect a signing key, read CAS objects, or commit a successful job. A
//! service must establish all of those boundaries before using these helpers.
use crate::{error::{Error, Result}, plan, wire};
use serde_json::{json, Map, Value};
use std::collections::{BTreeMap, BTreeSet};

fn invalid_stress() -> Error { Error::bad("invalid_stress_reference") }

fn unavailable(value: &Value) -> bool {
    value["status"] == "unavailable"
        && value["reason"].as_str().is_some_and(|s| !s.trim().is_empty())
}

fn reasons_present(value: &Value) -> bool {
    match value {
        Value::Object(map) => {
            if map.get("status").is_some_and(|v| v == "unavailable") && !unavailable(value) { return false; }
            map.values().all(reasons_present)
        }
        Value::Array(items) => items.iter().all(reasons_present),
        _ => true,
    }
}

fn finite_number(value: &Value) -> bool { value.as_f64().is_some_and(f64::is_finite) }

fn risk(value: &Value) -> bool {
    if unavailable(value) { return true; }
    value.is_object()
        && ["annual_return", "annual_volatility", "max_drawdown", "total_return"]
            .iter().all(|key| finite_number(&value[*key]))
        && value["sessions"].as_u64().is_some_and(|n| n > 0)
}

fn delta(value: &Value) -> bool {
    value.is_object() && ["annual_return", "annual_volatility", "max_drawdown"]
        .iter().all(|key| finite_number(&value[*key]))
}

fn years(value: &str) -> bool {
    let value = value.strip_prefix("cash_start_").unwrap_or(value);
    value.len() == 4 && value.starts_with("20") && value.bytes().all(|b| b.is_ascii_digit())
}

fn diagnostic(value: &Value, kind: &str) -> bool {
    if unavailable(value) { return true; }
    if value["status"] != "available" { return false; }
    if kind == "window" {
        value["sessions"] == 20 && value["start"].is_string() && value["end"].is_string()
            && finite_number(&value["total_return"])
    } else {
        value["years"].as_object().is_some_and(|years| !years.is_empty())
    }
}

fn execution(value: &Value) -> bool {
    if unavailable(value) { return true; }
    let status = wire::text(value, "status");
    let Some(samples) = value["samples"].as_array() else { return false; };
    if !risk(&value["normal"]) || unavailable(&value["normal"]) { return false; }
    if status == "no_fills" { return samples.is_empty(); }
    if !matches!(status, "available" | "partial") || samples.is_empty() { return false; }
    let mut cases = BTreeSet::new();
    let mut all_available = true;
    for sample in samples {
        let case = wire::text(sample, "case");
        if !matches!(case, "miss_rebalances" | "miss_buys" | "omit_instrument") || !cases.insert(case)
            || !sample["selection"].as_array().is_some_and(|a| !a.is_empty()) { return false; }
        match wire::text(sample, "status") {
            "available" if risk(&sample["metrics"]) && !unavailable(&sample["metrics"]) && delta(&sample["delta"])
                && sample["suppressed_intents"].as_u64().is_some()
                && sample["baseline_fills_with_suppressed_intent"].as_u64().is_some() => (),
            "unavailable" if unavailable(sample) => all_available = false,
            _ => return false,
        }
    }
    cases.contains("miss_rebalances") && (cases.contains("miss_buys") == cases.contains("omit_instrument"))
        && (status == if all_available { "available" } else { "partial" })
}

/// Validate default advisory stress disclosure against the approved logical
/// account matrix. This checks shape and coverage, not independent financial
/// calculations, source provenance, or any live/adoption qualification.
pub fn validate_stress_reference(accounts: &Value, stress: &Value) -> Result<()> {
    plan::account_matrix(accounts, true)?;
    if stress["schema"] != "qr-advisory-stress-v1" || stress["purpose"] != "research_reference_only"
        || !reasons_present(stress) { return Err(invalid_stress()); }
    // Python's report() explicitly discloses a global diagnostic failure in
    // this form. It is advisory unavailable, not successful stress coverage.
    if stress.get("status").is_some() {
        if wire::fields(stress, &["schema", "purpose", "status", "reason"]) && unavailable(stress) { return Ok(()); }
        return Err(invalid_stress());
    }
    let rows = accounts.as_array().unwrap();
    if stress["approved_accounts"].as_u64() != Some(rows.len() as u64)
        || stress["attribution_unit"] != "traded_instrument_no_fund_lookthrough"
        || !["risk_basis", "sample_basis", "concentration_basis"].iter()
            .all(|key| stress[*key].as_str().is_some_and(|s| !s.trim().is_empty())) {
        return Err(invalid_stress());
    }
    let mut roles: BTreeMap<&str, Vec<&Value>> = BTreeMap::new();
    for row in rows { roles.entry(wire::text(row, "role")).or_default().push(row); }
    let actual = stress["roles"].as_object().filter(|r| r.len() == roles.len()).ok_or_else(invalid_stress)?;
    for (role, rows) in roles {
        let item = actual.get(role).ok_or_else(invalid_stress)?;
        let normals: BTreeSet<_> = rows.iter().filter(|row| row["scenario"] == "normal")
            .map(|row| wire::text(row, "cohort")).collect();
        if normals.is_empty() {
            if !unavailable(item) { return Err(invalid_stress()); }
            continue;
        }
        let annual: Vec<_> = normals.iter().copied().filter(|name| years(name)).collect();
        let main = normals.iter().copied().find(|name| name.to_ascii_lowercase().contains("continuous"))
            .or_else(|| annual.last().copied()).unwrap_or(*normals.first().unwrap());
        let sample = annual.last().copied().unwrap_or(main);
        if item["cohort"] != main || item["execution_cohort"] != sample || !risk(&item["normal"])
            || !diagnostic(&item["worst_realized_20_sessions"], "window")
            || !diagnostic(&item["sector_concentration"], "concentration")
            || !diagnostic(&item["concentration"], "concentration") || !execution(&item["execution"]) {
            return Err(invalid_stress());
        }
        let expected: BTreeSet<_> = rows.iter().filter(|row| row["cohort"] == main && row["scenario"] != "normal")
            .map(|row| wire::text(row, "scenario")).collect();
        let actual_scenarios = item["verified_scenarios"].as_object().filter(|s| s.len() == expected.len())
            .ok_or_else(invalid_stress)?;
        for scenario in expected {
            let observed = actual_scenarios.get(scenario).ok_or_else(invalid_stress)?;
            if !unavailable(observed) && !(risk(&observed["metrics"]) && !unavailable(&observed["metrics"]) && delta(&observed["delta"])) {
                return Err(invalid_stress());
            }
        }
    }
    Ok(())
}

/// Construct the portable bundle index from a complete audited inventory.
/// The caller must separately archive and read back every listed object.
pub fn bundle(files: &Value) -> Result<Vec<u8>> {
    let files = files.as_object().filter(|m| !m.is_empty())
        .ok_or_else(|| Error::bad("invalid_verified_inventory"))?;
    let mut members = Map::new();
    let mut sizes = BTreeMap::new();
    for (name, reference) in files {
        let sha = wire::text(reference, "sha256");
        if !wire::member_name(name) || name.split('/').any(|p| p == "__pycache__" || p == "artifact_bundle.json")
            || !wire::fields(reference, &["sha256", "bytes"]) || !wire::digest(sha) {
            return Err(Error::bad("invalid_verified_inventory"));
        }
        let size = reference["bytes"].as_u64().filter(|n| *n <= i64::MAX as u64)
            .ok_or_else(|| Error::bad("invalid_verified_inventory"))?;
        if sizes.insert(sha, size).is_some_and(|previous| previous != size) {
            return Err(Error::bad("inconsistent_artifact_size"));
        }
        let uri = format!("bt-archive://quant_research/sha256/{}/{}/{}", &sha[..2], &sha[2..4], sha);
        members.insert(name.clone(), json!({"sha256":sha,"byte_size":size,"uri":uri}));
    }
    Ok(wire::canonical(&json!({"schema":1,"files":members}))?.into_bytes())
}

/// Assemble and sign only the explicitly supplied engineering claims. The
/// caller is responsible for ensuring `bundle_ref` and every member have
/// already been registered and read back and for verifying the final envelope.
/// Validate disclosure over both funded and independently referenced accounts.
/// The signed account evidence matrix below still covers only the submitted job.
pub(crate) fn validate_plan_stress(plan: &Value, evaluation: &Value) -> Result<()> {
    let execution = &plan["execution"]["source_execution"];
    let stress = &evaluation["stress_reference"];
    let Some(reference) = execution.get("passive_reference") else {
        return validate_stress_reference(&plan["accounts"], stress);
    };
    if plan["execution"]["formation_contract"]=="trend_stock_round_v1" {
        if evaluation["passive_reference"]!=*reference || !evaluation["referenced_stock_accounts"].is_array() {
            return Err(invalid_stress());
        }
        return validate_stress_reference(&plan["accounts"],stress);
    }
    if plan["execution"]["formation_contract"] != "trend_round" || evaluation["passive_reference"] != *reference
        || stress.get("status").is_some() { return Err(invalid_stress()); }
    let mut accounts = plan["accounts"].as_array().ok_or_else(invalid_stress)?.clone();
    for role in reference["roles"].as_array().ok_or_else(invalid_stress)? {
        for scenario in ["normal", "cost", "delay"] {
            accounts.push(json!({"role":role, "cohort":execution["cohort"], "scenario":scenario}));
        }
    }
    validate_stress_reference(&Value::Array(accounts), stress)
}

pub fn receipt(plan: &Value, job: &Value, saved_audit: &Value, bundle_raw: &[u8], bundle_ref: &Value) -> Result<Value> {
    plan::check_plan(plan)?;
    if !wire::run_id(wire::text(job, "run_id"))
        || job["state"] != "sealing" || job["trial_id"] != plan["trial_id"]
        || job["definition_sha256"] != plan["definition_sha256"]
        || job["disclosure"] != plan["disclosure"]
        || !plan["principals"].as_array().is_some_and(|principals| principals.iter()
            .any(|principal| principal.as_str() == Some(wire::text(job, "principal"))))
        || wire::text(job, "plan_sha256") != wire::hash(plan)? {
        return Err(Error::bad("sealing_scope_differs"));
    }
    let expected_bundle = bundle(&saved_audit["files"])?;
    if bundle_raw != expected_bundle || !wire::fields(bundle_ref, &["sha256", "bytes"])
        || wire::text(bundle_ref, "sha256") != wire::sha256(bundle_raw)
        || bundle_ref["bytes"].as_u64() != Some(bundle_raw.len() as u64) {
        return Err(Error::bad("verified_evidence_changed"));
    }
    let report = &saved_audit["report"];
    let evaluation = &report["evaluation"];
    if evaluation.get("delivery_compatibility").is_some_and(|delivery| delivery["status"] != "verified") {
        return Err(Error::bad("audit_not_publishable"));
    }
    let schema = wire::text(&plan["execution"], "schema");
    let exact_historical = matches!(schema, "qr-trend62-rust-historical-v1" | "qr-fire-rust-historical-v1")
        || report["audit_version"] == "historical_exact_native_v1";
    if exact_historical {
        let delivery = &evaluation["delivery_compatibility"];
        // FIRE's review is bound by its separately verified original plan and
        // attestation; trend also carries the review reference in the new plan.
        let review = if schema == "qr-fire-rust-historical-v1" {
            &report["original_attestation"]["manifest"]["evaluation"]["original_review_sha256"]
        } else {
            &plan["execution"]["economic_review_ref"]["sha256"]
        };
        if report["audit_version"] != "historical_exact_native_v1"
            || delivery["status"] != "verified" || !wire::token(wire::text(delivery, "scope"))
            || delivery["plan_sha256"] != job["plan_sha256"]
            || delivery["evidence_sha256"] != wire::hash(&saved_audit["files"])?
            || !wire::digest(wire::text(delivery, "original_attestation_sha256"))
            || !wire::digest(wire::text(delivery, "original_review_sha256"))
            || delivery["original_review_sha256"] != evaluation["original_review_sha256"]
            || delivery["original_review_sha256"] != *review {
            return Err(Error::bad("audit_not_publishable"));
        }
    }
    if !wire::token(wire::text(report, "audit_version")) || !saved_audit["attested_at"].is_string()
        || !evaluation.as_object().is_some_and(|m| !m.is_empty())
        || plan::account_matrix(&report["accounts"], false)? != plan::account_matrix(&plan["accounts"], true)? {
        return Err(Error::bad("invalid_verification_receipt"));
    }
    validate_plan_stress(plan, &evaluation)?;
    let files = saved_audit["files"].as_object().unwrap();
    let mut accounts = Vec::new();
    for account in report["accounts"].as_array().unwrap() {
        if !wire::digest(wire::text(account, "computation_id")) {
            return Err(Error::bad("invalid_computation_identity"));
        }
        let evidence = account["evidence"].as_array().filter(|a| !a.is_empty())
            .ok_or_else(|| Error::bad("missing_account_evidence"))?;
        let mut seen = BTreeSet::new();
        let mut references = Vec::new();
        for item in evidence {
            let name = item.as_str().filter(|name| wire::member_name(name) && seen.insert(*name))
                .ok_or_else(|| Error::bad("invalid_account_evidence"))?;
            let member = files.get(name).ok_or_else(|| Error::bad("account_evidence_not_archived"))?;
            references.push(json!({"path":name,"sha256":member["sha256"],"bytes":member["bytes"]}));
        }
        let mut signed_account = account.as_object().ok_or_else(|| Error::bad("invalid_account_evidence"))?.clone();
        signed_account.insert("evidence".into(), Value::Array(references));
        accounts.push(Value::Object(signed_account));
    }
    let manifest = json!({"schema":"qr-backtest-result-v2","environment":"engineering",
        "run_id":job["run_id"],"trial_id":plan["trial_id"],"task_id":plan["task_id"],
        "lane":plan["lane"],"definition_sha256":plan["definition_sha256"],"plan_revision":plan["plan_revision"],
        "plan_sha256":job["plan_sha256"],"build_sha256":plan["build_sha256"],"audit_version":report["audit_version"],
        "attested_at":saved_audit["attested_at"],"accounts":accounts,"evaluation":evaluation,"artifact_ref":bundle_ref});
    Ok(json!({"manifest":manifest}))
}
