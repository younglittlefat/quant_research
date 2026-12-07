//! Normal-path engineering receipt assembly from an independent audit proof.
use crate::{
    attestation,
    error::{Error, Result},
    native_sealing,
    queue::{Owner, Store, WorkerConnection},
    wire,
    worker_archive::Archive, worker_runners::NativeRunner,
};
use serde_json::{json, Value};
use std::{path::Path, time::Instant};

fn check_plan_job(plan: &Value, job: &Value) -> Result<()> {
    if wire::hash(plan)? != job["plan_sha256"] || job["disclosure"] != plan["disclosure"]
        || job["trial_id"] != plan["trial_id"] || job["definition_sha256"] != plan["definition_sha256"]
        || !plan["principals"].as_array().is_some_and(|principals| principals.contains(&job["principal"])) {
        return Err(Error::bad("invalid_audit_scope"));
    }
    Ok(())
}

/// Only this module can construct a receipt. Its store reference prevents
/// a same-named namespace on another connection pool from being substituted.
pub(crate) struct VerifiedReceipt<'a> {
    archive: &'a Archive,
    job_sha256: String,
    owner: Owner,
    files: Value,
    pub(crate) archive_spans: Vec<Value>,
    envelope: Value,
}

impl VerifiedReceipt<'_> {
    /// Re-read the full bundle and each distinct CAS member immediately before
    /// the queue transaction.
    pub(crate) fn revalidate(&self, store: &Store, job: &Value, owner: &Owner) -> Result<Value> {
        if !self.archive.shares_store(store) || wire::hash(job)? != self.job_sha256 || owner != &self.owner {
            return Err(Error::bad("receipt_scope_differs"));
        }
        self.archive.read_verified_bundle(&self.files, &self.envelope["manifest"]["artifact_ref"])?;
        Ok(self.envelope.clone())
    }
}

/// Publish the audited inventory for this run and queue owner.
pub(crate) fn prepare<'a>(archive: &'a Archive, output: &Path, plan: &Value, job: &Value,
    saved_audit: &Value, owner: &Owner) -> Result<VerifiedReceipt<'a>> {
    let (_, environment) = archive.namespace();
    check_plan_job(plan, job)?;
    if !cfg!(test) || saved_audit["report"]["evaluation"]["delivery_compatibility"]["scope"] != "engineering_fixture" {
        NativeRunner::select(plan)?.check_delivery(plan, &saved_audit["report"], &saved_audit["files"])?;
    }
    let mut archive_spans = Vec::new();
    let (bundle_ref, bundle) = archive.put_audited_tree(output, &saved_audit["files"],
        |name| plan["execution"]["schema"] == "qr-cash-orders-v1" && crate::worker_orders::archived_member(name, plan),
        &mut archive_spans)?;
    let envelope = native_sealing::receipt(plan, job, saved_audit, &bundle, &bundle_ref)?;
    let settings = json!({"environment":environment, "build_sha256":plan["build_sha256"]});
    attestation::verify_manifest(&envelope, &settings, plan, wire::text(job, "run_id"))?;
    Ok(VerifiedReceipt { archive, job_sha256:wire::hash(job)?, owner:owner.clone(),
        files:saved_audit["files"].clone(), envelope, archive_spans })
}

/// Connect the checked normal path to the fenced success transaction.
pub(crate) fn issue_normal(queue: &mut WorkerConnection<'_>, archive: &Archive, output: &Path,
    plan: &Value, job: &Value, saved_audit: &Value, stage_started: Option<Instant>) -> Result<Value> {
    let owner = queue.new_job_owner(job)?;
    let receipt = prepare(archive, output, plan, job, saved_audit, &owner)?;
    queue.complete_normal(job, &receipt, stage_started)
}

#[cfg(test)]
mod tests {
    use super::*;
    use mysql::prelude::Queryable;
    use std::{env, fs, io::Write, path::PathBuf, sync::Arc};

    #[test]
    fn completed_receipt_binds_registered_plan_and_principal() {
        let plan = json!({"trial_id":"x","definition_sha256":"abc","principals":["research"],"disclosure":"owner"});
        let mut job = json!({"trial_id":"x","definition_sha256":"abc","principal":"research","disclosure":"owner",
            "plan_sha256":wire::hash(&plan).unwrap()});
        assert!(check_plan_job(&plan, &job).is_ok());
        job["principal"] = json!("other");
        assert!(check_plan_job(&plan, &job).is_err());
    }

    #[test]
    #[ignore = "requires a new operator-verified engineering MySQL/NAS fixture"]
    fn normal_signed_archive_and_fenced_success() {
        assert_eq!(env::var("QR_RUST_TEST_MYSQL").as_deref(), Ok("1"));
        assert_eq!(env::var("QR_RUST_TEST_NORMAL_SIGNING").as_deref(), Ok("1"));
        let root = PathBuf::from(env::var("QR_RUST_TEST_ARCHIVE_ROOT").expect("independent archive root required"));
        assert!(root.is_absolute() && root.components().any(|c| c.as_os_str().to_string_lossy().eq_ignore_ascii_case("tests")));
        let random = uuid::Uuid::new_v4().simple().to_string();
        let existing = env::var("QR_RUST_TEST_EXISTING_JOB").ok();
        let prefix = if existing.is_some() {
            let prefix = env::var("QR_RUST_TEST_EXISTING_PREFIX").unwrap();
            assert!(prefix.starts_with("qr_bt_eng_legacy_fixture_") && wire::engineering_prefix(&prefix));
            prefix
        } else {
            format!("qr_bt_eng_rust_s_{}_", &random[..12])
        };
        println!("normal_signing_fixture_prefix={prefix}");
        println!("normal_signing_fixture_root={}", root.display());
        let store = Arc::new(Store::new(&prefix, "engineering").unwrap());
        if existing.is_none() { store.initialize().unwrap(); }
        // This bypass exists in the test binary only. The operator must supply
        // a separately verified, newly created engineering root.
        let archive = Archive::for_fixture(&root, store.clone()).unwrap();
        let source = crate::worker_fixture::create("qr-signing-normal");
        let data = format!("engineering account evidence {random}");
        let source_file = source.join("account.txt");
        fs::write(&source_file, data.as_bytes()).unwrap();
        let plan = json!({"schema":"qr-backtest-plan-v1","trial_id":"fixture","task_id":"fixture-task",
            "lane":"trend_following","definition_sha256":"a".repeat(64),"plan_revision":"c".repeat(64),
            "build_sha256":"b".repeat(64),"principals":["research"],"runner":"historical","execution":{},
            "accounts":[{"role":"candidate","cohort":"continuous","scenario":"normal"},
                        {"role":"base","cohort":"continuous","scenario":"normal"}],"disclosure":"owner"});
        let request = json!({"trial_id":"fixture", "definition_sha256":"a".repeat(64), "idempotency_key":"normal"});
        let job = if let Some(run) = existing.as_deref() {
            assert!(wire::run_id(run));
            let job = store.get(run).unwrap().unwrap();
            assert_eq!(job["request_sha256"], wire::hash(&request).unwrap());
            assert_eq!(job["plan_sha256"], wire::hash(&plan).unwrap());
            job
        } else {
            let (job, created) = store.submit("research", &request, &plan, None).unwrap();
            assert!(created);
            job
        };
        let mut queue = store.worker().unwrap().unwrap();
        let job = queue.claim_new(wire::text(&plan, "build_sha256"), &job).unwrap().unwrap();
        // These are synthetic stage transitions only, not a financial replay
        // or a declaration that an independent auditor exists.
        assert_eq!(job["state"], "replaying");
        assert_eq!(job["sequence"], 1);
        assert_eq!(job["normal_owner"]["owner_token"], queue.owner().unwrap().token);
        let job = queue.transition(&job, "verifying", None, None).unwrap();
        let owner = queue.owner().unwrap();
        let saved_audit = json!({"attested_at":"2026-12-05T00:00:00.000000+00:00",
            "files":{"account.txt":{"sha256":wire::sha256(data.as_bytes()),"bytes":data.len()}},
            "report":{"audit_version":"fixture-audit", "evaluation":{"delivery_compatibility":{"status":"verified","scope":"engineering_fixture"},"stress_reference":{
                "schema":"qr-advisory-stress-v1","purpose":"research_reference_only",
                "status":"unavailable","reason":"engineering fixture has no stress calculation"}},
                "accounts":[{"role":"candidate","cohort":"continuous","scenario":"normal",
                    "computation_id":"d".repeat(64),"evidence":["account.txt"]},
                    {"role":"base","cohort":"continuous","scenario":"normal",
                    "computation_id":"e".repeat(64),"evidence":["account.txt"]}]}});
        let job = queue.transition(&job, "sealing", None, None).unwrap();
        fs::write(&source_file, b"changed engineering evidence").unwrap();
        assert_eq!(prepare(&archive, &source, &plan, &job, &saved_audit, &owner).err().unwrap().code,
            "verified_evidence_changed");
        fs::write(&source_file, data.as_bytes()).unwrap();
        let mut altered_job = job.clone();
        altered_job["principal"] = json!("different-owner");
        assert_eq!(prepare(&archive, &source, &plan, &altered_job, &saved_audit, &owner).err().unwrap().code,
            "invalid_audit_scope");
        let mut other_run = job.clone();
        other_run["run_id"] = json!("0".repeat(32));
        assert_eq!(queue.new_job_owner(&other_run).unwrap_err().code, "normal_completion_requires_new_job");
        assert_eq!(store.get(wire::text(&job, "run_id")).unwrap(), Some(job.clone()));
        let ready = prepare(&archive, &source, &plan, &job, &saved_audit, &owner).unwrap();
        // The randomized member belongs to this isolated fixture alone.
        let digest = wire::sha256(data.as_bytes());
        let member = root.join("quant_research/objects/sha256").join(&digest[..2]).join(&digest[2..4]).join(&digest);
        fs::write(&member, b"damage after signing").unwrap();
        assert_eq!(queue.complete_normal(&job, &ready, None).unwrap_err().code, "archive_readback_failed");
        assert_eq!(store.get(wire::text(&job, "run_id")).unwrap(), Some(job.clone()));
        fs::write(member, data.as_bytes()).unwrap();
        let completed = issue_normal(&mut queue, &archive, &source, &plan, &job, &saved_audit, Some(Instant::now())).unwrap();
        assert_eq!(completed["state"], "succeeded");
        assert_eq!(completed["sequence"].as_u64(), Some(job["sequence"].as_u64().unwrap()+1));
        assert_eq!(store.get(wire::text(&job, "run_id")).unwrap(), Some(completed.clone()));
        assert!(completed.get("audit_record_ref").is_none());
        let rows: Vec<(u64, String, String)> = store.connection().unwrap().exec(
            format!("SELECT event_no,sha256,body FROM {} WHERE environment=? AND run_id=? ORDER BY event_no", store.table("backtest_job_event")),
            ("engineering", wire::text(&job, "run_id"))).unwrap();
        assert_eq!(rows.len(), completed["sequence"].as_u64().unwrap() as usize + 1);
        for (index, (sequence, digest, body)) in rows.into_iter().enumerate() {
            let event = wire::parse(body.as_bytes()).unwrap();
            assert_eq!(sequence, index as u64);
            assert_eq!(wire::hash(&event).unwrap(), digest);
            if index as u64 == completed["sequence"].as_u64().unwrap() { assert_eq!(event["state"], "succeeded"); }
        }
        let envelope = store.result(wire::text(&job, "run_id"), "research").unwrap();
        assert_eq!(envelope, completed["attestation"]);
        if let Some(path) = env::var_os("QR_SIGNING_FIXTURE_OUT") {
            let data = json!({"plan":plan, "envelope":envelope, "prefix":prefix,
                "archive_root":root.to_string_lossy()});
            let mut file = fs::OpenOptions::new().write(true).create_new(true).open(path).unwrap();
            file.write_all(wire::canonical(&data).unwrap().as_bytes()).unwrap();
        }
        println!("normal_signing_fixture_run={}", wire::text(&job, "run_id"));
        println!("normal_signing_fixture_bundle={}", wire::canonical(&envelope["manifest"]["artifact_ref"]).unwrap());
        crate::worker_fixture::cleanup(&source, "qr-signing-normal");
    }
}
