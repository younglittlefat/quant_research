//! Normal-path engineering receipt assembly from an independent audit proof.
use crate::{
    attestation,
    error::{Error, Result},
    native_sealing, plan,
    queue::{Owner, Store, WorkerConnection},
    wire,
    worker_archive::Archive, worker_runners::NativeRunner,
};
use ed25519_dalek::{Signature, SigningKey, VerifyingKey};
use serde_json::{json, Value};
use std::{path::Path, time::Instant};

fn submission_identity(job: &Value) -> Result<Value> {
    if !wire::run_id(wire::text(job, "run_id")) || !wire::token(wire::text(job, "principal"))
        || !wire::token(wire::text(job, "trial_id"))
        || !wire::digest(wire::text(job, "definition_sha256"))
        || !wire::digest(wire::text(job, "request_sha256")) || !wire::digest(wire::text(job, "plan_sha256"))
        || !matches!(wire::text(job, "disclosure"), "owner" | "restricted")
        || !job["created_at"].is_string() {
        return Err(Error::bad("invalid_audit_scope"));
    }
    Ok(json!({"run_id":job["run_id"], "principal":job["principal"], "trial_id":job["trial_id"],
        "definition_sha256":job["definition_sha256"], "request_sha256":job["request_sha256"],
        "plan_sha256":job["plan_sha256"], "disclosure":job["disclosure"], "created_at":job["created_at"]}))
}

pub(crate) fn audit_claims(prefix: &str, environment: &str, plan: &Value, job: &Value,
    saved_audit: &Value, owner: &Owner, auditor_id: &str) -> Result<Value> {
    plan::check_plan(plan)?;
    let submission = submission_identity(job)?;
    if !wire::engineering_prefix(prefix) || environment != "engineering"
        || !wire::token(auditor_id) || !wire::run_id(wire::text(job, "run_id"))
        || !matches!(wire::text(job, "state"), "verifying" | "sealing") || job["sequence"].as_u64().is_none()
        || wire::text(job, "plan_sha256") != wire::hash(plan)?
        || job["trial_id"] != plan["trial_id"] || job["definition_sha256"] != plan["definition_sha256"]
        || job["disclosure"] != plan["disclosure"]
        || !plan["principals"].as_array().is_some_and(|p| p.iter().any(|v| v == &job["principal"]))
        || owner.epoch == 0 || !wire::run_id(&owner.token) {
        return Err(Error::bad("invalid_audit_scope"));
    }
    Ok(json!({
        "schema":"qr-backtest-engineering-audit-v1", "environment":environment,
        "store_prefix":prefix, "audit_key_id":auditor_id,
        "run_id":job["run_id"], "submission_sha256":wire::hash(&submission)?,
        "plan_sha256":job["plan_sha256"], "build_sha256":plan["build_sha256"],
        "owner_epoch":owner.epoch, "owner_token":owner.token,
        "audit_sha256":wire::hash(saved_audit)?
    }))
}

pub(crate) fn verify_audit(proof: &Value, claims: &Value, key: &VerifyingKey) -> Result<()> {
    if !wire::fields(proof, &["claims", "signature"]) || &proof["claims"] != claims {
        return Err(Error::bad("audit_scope_differs"));
    }
    let signature = wire::text(proof, "signature");
    if signature.len() != 128 || !signature.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)) {
        return Err(Error::bad("invalid_audit_signature"));
    }
    let mut bytes = [0; 64];
    hex::decode_to_slice(signature, &mut bytes).map_err(|_| Error::bad("invalid_audit_signature"))?;
    key.verify_strict(wire::canonical(claims)?.as_bytes(), &Signature::from_bytes(&bytes))
        .map_err(|_| Error::bad("invalid_audit_signature"))
}

/// Only this module can construct a receipt. Its store reference prevents
/// a same-named namespace on another connection pool from being substituted.
pub(crate) struct VerifiedReceipt<'a> {
    archive: &'a Archive,
    job_sha256: String,
    owner: Owner,
    plan: Value,
    files: Value,
    settings: Value,
    envelope: Value,
    audit_record: Vec<u8>,
    audit_record_ref: Value,
}

impl VerifiedReceipt<'_> {
    /// Re-read the full bundle and each distinct CAS member immediately before
    /// the queue transaction. Actual storage ACLs and stable directory handles
    /// must be enforced independently before enabling service execution.
    pub(crate) fn revalidate(&self, store: &Store, job: &Value, owner: &Owner) -> Result<(Value, Value)> {
        if !self.archive.shares_store(store) || wire::hash(job)? != self.job_sha256 || owner != &self.owner {
            return Err(Error::bad("receipt_scope_differs"));
        }
        let manifest = attestation::verify_manifest(&self.envelope, &self.settings, &self.plan, wire::text(job, "run_id"))?;
        self.archive.read_verified_bundle(&self.files, &manifest["artifact_ref"])?;
        if self.archive.read(&self.audit_record_ref)? != self.audit_record {
            return Err(Error::bad("audit_record_changed"));
        }
        Ok((self.envelope.clone(), self.audit_record_ref.clone()))
    }
}

/// Bind a protected auditor's signed statement to the exact job, owner and
/// audited inventory, archive its complete tree, read back all CAS objects,
/// and sign the legacy-compatible envelope. The caller must obtain `auditor`
/// and `signer` from independently protected authorities; merely passing two
/// keys in one process does not establish that protection.
pub(crate) fn prepare<'a>(archive: &'a Archive, output: &Path, plan: &Value, job: &Value,
    saved_audit: &Value, owner: &Owner, auditor_id: &str, auditor: &VerifyingKey,
    audit_proof: &Value, signer_id: &str, signer: &SigningKey) -> Result<VerifiedReceipt<'a>> {
    if !wire::token(signer_id) || auditor_id == signer_id || auditor.as_bytes() == signer.verifying_key().as_bytes() {
        return Err(Error::bad("audit_signing_identity_shared"));
    }
    let (prefix, environment) = archive.namespace();
    let claims = audit_claims(prefix, environment, plan, job, saved_audit, owner, auditor_id)?;
    verify_audit(audit_proof, &claims, auditor)?;
    if !cfg!(test) || saved_audit["report"]["evaluation"]["delivery_compatibility"]["scope"] != "engineering_fixture" {
        NativeRunner::select(plan)?.check_delivery(plan, &saved_audit["report"], &saved_audit["files"])?;
    }
    let audit_record = wire::canonical(&json!({"schema":"qr-backtest-engineering-audit-record-v1",
        "job":job, "plan":plan, "audit":saved_audit, "proof":audit_proof,
        "audit_public_key_hex":hex::encode(auditor.as_bytes())}))?.into_bytes();
    let audit_record_ref = archive.put_bytes(&audit_record)?;
    if archive.read(&audit_record_ref)? != audit_record { return Err(Error::bad("audit_record_changed")); }
    let (bundle_ref, bundle) = archive.put_verified_tree(output, &saved_audit["files"])?;
    let envelope = native_sealing::sign(plan, job, saved_audit, &bundle, &bundle_ref, signer_id, signer)?;
    let settings = json!({"environment":environment, "build_sha256":plan["build_sha256"],
        "key_id":signer_id, "public_key_hex":hex::encode(signer.verifying_key().as_bytes())});
    attestation::verify_manifest(&envelope, &settings, plan, wire::text(job, "run_id"))?;
    Ok(VerifiedReceipt { archive, job_sha256:wire::hash(job)?, owner:owner.clone(),
        plan:plan.clone(), files:saved_audit["files"].clone(), settings, envelope, audit_record, audit_record_ref })
}

/// Connect the checked normal path to the fenced success transaction.
pub(crate) fn issue_normal(queue: &mut WorkerConnection<'_>, archive: &Archive, output: &Path,
    plan: &Value, job: &Value, saved_audit: &Value, auditor_id: &str, auditor: &VerifyingKey,
    audit_proof: &Value, signer_id: &str, signer: &SigningKey, stage_started: Option<Instant>) -> Result<Value> {
    let owner = queue.new_job_owner(job)?;
    let receipt = prepare(archive, output, plan, job, saved_audit, &owner,
        auditor_id, auditor, audit_proof, signer_id, signer)?;
    queue.complete_normal(job, &receipt, stage_started)
}

#[cfg(test)]
mod tests {
    use super::*;
    use ed25519_dalek::Signer;
    use mysql::prelude::Queryable;
    use std::{env, fs, io::Write, path::PathBuf, sync::Arc};

    #[test]
    fn normal_audit_proof_rejects_swapped_job_owner_build_or_ledger() {
        let plan = json!({"schema":"qr-backtest-plan-v1","trial_id":"fixture","task_id":"task",
            "lane":"trend_following","definition_sha256":"a".repeat(64),"plan_revision":"c".repeat(64),
            "build_sha256":"b".repeat(64),"principals":["research"],"runner":"historical","execution":{},
            "accounts":[{"role":"candidate","cohort":"continuous","scenario":"normal"}],"disclosure":"owner"});
        let job = json!({"run_id":"1".repeat(32),"trial_id":"fixture","principal":"research",
            "definition_sha256":plan["definition_sha256"],"request_sha256":"2".repeat(64),
            "plan_sha256":wire::hash(&plan).unwrap(),"disclosure":"owner","state":"verifying",
            "sequence":2,"created_at":"2026-12-05T00:00:00+00:00"});
        let owner = Owner {epoch:1, token:"3".repeat(32)};
        let saved = json!({"files":{"nav.parquet":{"sha256":"4".repeat(64),"bytes":100}}});
        let key = SigningKey::from_bytes(&[8;32]);
        let claims = |p: &Value, j: &Value, s: &Value, o: &Owner|
            audit_claims("qr_bt_eng_fixture_", "engineering", p,j,s,o,"fixture-auditor").unwrap();
        let original = claims(&plan,&job,&saved,&owner);
        let proof = json!({"claims":original,
            "signature":hex::encode(key.sign(wire::canonical(&original).unwrap().as_bytes()).to_bytes())});
        let verify = |claims: &Value| verify_audit(&proof, claims, &key.verifying_key());
        verify(&original).unwrap();
        for (field, value) in [("run_id","9".repeat(32)), ("request_sha256","9".repeat(64))] {
            let mut changed = job.clone();
            changed[field] = json!(value);
            assert!(verify(&claims(&plan,&changed,&saved,&owner)).is_err());
        }
        let mut changed_plan = plan.clone();
        changed_plan["build_sha256"] = json!("9".repeat(64));
        let mut changed_job = job.clone();
        changed_job["plan_sha256"] = json!(wire::hash(&changed_plan).unwrap());
        assert!(verify(&claims(&changed_plan,&changed_job,&saved,&owner)).is_err());
        let mut changed_files = saved.clone();
        changed_files["files"]["nav.parquet"]["bytes"] = json!(99);
        assert!(verify(&claims(&plan,&job,&changed_files,&owner)).is_err());
        let next_owner = Owner {epoch:2, token:"5".repeat(32)};
        assert!(verify(&claims(&plan,&job,&saved,&next_owner)).is_err());
        let other_key = SigningKey::from_bytes(&[9;32]);
        assert!(verify_audit(&proof,&original,&other_key.verifying_key()).is_err());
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
            let (job, created) = store.submit("research", &request, &plan).unwrap();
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
        let auditor = SigningKey::from_bytes(&[8;32]);
        let signer = SigningKey::from_bytes(&[9;32]);
        let claims = audit_claims(&prefix, "engineering", &plan, &job, &saved_audit, &owner, "fixture-auditor").unwrap();
        let proof = json!({"claims":claims,
            "signature":hex::encode(auditor.sign(wire::canonical(&claims).unwrap().as_bytes()).to_bytes())});
        let job = queue.transition(&job, "sealing", None, None).unwrap();
        assert_eq!(audit_claims(&prefix, "engineering", &plan, &job, &saved_audit, &owner, "fixture-auditor").unwrap(), claims);
        let mut altered = saved_audit.clone();
        altered["report"]["audit_version"] = json!("altered");
        assert_eq!(prepare(&archive, &source, &plan, &job, &altered, &owner,
            "fixture-auditor", &auditor.verifying_key(), &proof, "fixture-signer", &signer).err().unwrap().code,
            "audit_scope_differs");
        assert_eq!(prepare(&archive, &source, &plan, &job, &saved_audit, &owner,
            "fixture-auditor", &auditor.verifying_key(), &proof, "fixture-signer", &auditor).err().unwrap().code,
            "audit_signing_identity_shared");
        let wrong_auditor = SigningKey::from_bytes(&[10;32]).verifying_key();
        assert_eq!(prepare(&archive, &source, &plan, &job, &saved_audit, &owner,
            "fixture-auditor", &wrong_auditor, &proof, "fixture-signer", &signer).err().unwrap().code,
            "invalid_audit_signature");
        let wrong_owner = Owner { epoch:owner.epoch, token:"f".repeat(32) };
        assert_eq!(prepare(&archive, &source, &plan, &job, &saved_audit, &wrong_owner,
            "fixture-auditor", &auditor.verifying_key(), &proof, "fixture-signer", &signer).err().unwrap().code,
            "audit_scope_differs");
        fs::write(&source_file, b"changed engineering evidence").unwrap();
        assert_eq!(prepare(&archive, &source, &plan, &job, &saved_audit, &owner,
            "fixture-auditor", &auditor.verifying_key(), &proof, "fixture-signer", &signer).err().unwrap().code,
            "verified_evidence_changed");
        fs::write(&source_file, data.as_bytes()).unwrap();
        let mut altered_job = job.clone();
        altered_job["principal"] = json!("different-owner");
        assert_eq!(prepare(&archive, &source, &plan, &altered_job, &saved_audit, &owner,
            "fixture-auditor", &auditor.verifying_key(), &proof, "fixture-signer", &signer).err().unwrap().code,
            "invalid_audit_scope");
        let mut other_run = job.clone();
        other_run["run_id"] = json!("0".repeat(32));
        assert_eq!(queue.new_job_owner(&other_run).unwrap_err().code, "normal_completion_requires_new_job");
        assert_eq!(store.get(wire::text(&job, "run_id")).unwrap(), Some(job.clone()));
        let ready = prepare(&archive, &source, &plan, &job, &saved_audit, &owner, "fixture-auditor",
            &auditor.verifying_key(), &proof, "fixture-signer", &signer).unwrap();
        // The randomized member belongs to this isolated fixture alone.
        let digest = wire::sha256(data.as_bytes());
        let member = root.join("quant_research/objects/sha256").join(&digest[..2]).join(&digest[2..4]).join(&digest);
        fs::write(&member, b"damage after signing").unwrap();
        assert_eq!(queue.complete_normal(&job, &ready, None).unwrap_err().code, "archive_readback_failed");
        assert_eq!(store.get(wire::text(&job, "run_id")).unwrap(), Some(job.clone()));
        fs::write(member, data.as_bytes()).unwrap();
        let completed = issue_normal(&mut queue, &archive, &source, &plan, &job, &saved_audit,
            "fixture-auditor", &auditor.verifying_key(), &proof, "fixture-signer", &signer, Some(Instant::now())).unwrap();
        assert_eq!(completed["state"], "succeeded");
        assert_eq!(completed["sequence"].as_u64(), Some(job["sequence"].as_u64().unwrap()+1));
        assert_eq!(store.get(wire::text(&job, "run_id")).unwrap(), Some(completed.clone()));
        let audit_record = wire::parse(&archive.read(&completed["audit_record_ref"]).unwrap()).unwrap();
        assert_eq!(audit_record["job"], job);
        assert_eq!(audit_record["plan"], plan);
        assert_eq!(audit_record["audit"], saved_audit);
        assert_eq!(audit_record["proof"], proof);
        assert_eq!(audit_record["proof"]["claims"]["submission_sha256"], wire::hash(&submission_identity(&audit_record["job"]).unwrap()).unwrap());
        assert_eq!(audit_record["proof"]["claims"]["plan_sha256"], wire::hash(&audit_record["plan"]).unwrap());
        verify_audit(&audit_record["proof"], &claims, &auditor.verifying_key()).unwrap();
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
                "archive_root":root.to_string_lossy(), "public_key_hex":hex::encode(signer.verifying_key().as_bytes())});
            let mut file = fs::OpenOptions::new().write(true).create_new(true).open(path).unwrap();
            file.write_all(wire::canonical(&data).unwrap().as_bytes()).unwrap();
        }
        println!("normal_signing_fixture_run={}", wire::text(&job, "run_id"));
        println!("normal_signing_fixture_bundle={}", wire::canonical(&envelope["manifest"]["artifact_ref"]).unwrap());
        crate::worker_fixture::cleanup(&source, "qr-signing-normal");
    }
}
