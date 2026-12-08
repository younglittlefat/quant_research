//! Native worker stage control for newly submitted engineering jobs.
use crate::{
    error::{Error, Result},
    plan::{self, Registry},
    queue::Store,
    wire,
    worker_isolation::is_link_or_reparse,
    worker_archive::Archive,
    worker_runners::NativeRunner, worker_signing,
};
use serde_json::{json, Map, Value};
use sha2::{Digest, Sha256};
use std::{collections::BTreeSet, fs::{self, File}, io::{self, Read}, path::{Path, PathBuf}, time::Instant};

/// Routing does not establish that the plan's implementation and sources are
/// supported. The selected adapter checks those in its preflight.
pub fn complete_runner_available(plan: &Value) -> bool { NativeRunner::select(plan).is_ok() }

fn prepare_new_plan(plan: &Value, build: &str, release: &Path) -> Result<Value> {
    let runner = NativeRunner::select(plan)?;
    if wire::text(plan, "build_sha256") != build { return Err(Error::bad("approved_build_differs")); }
    if matches!(runner, NativeRunner::CashOrders) {
        // Registration performs the deep check. Replay and audit verify the objects they consume.
        return crate::worker_orders::origin(plan);
    }
    runner.prepare(plan, release)
}

// Only errors that identify this job's withdrawn plan or frozen source may
// finish that job. Installation, database and ambiguous I/O errors stop the
// worker without consuming other queued submissions.
fn invalid_job(error: &Error) -> bool {
    matches!(error.code, "plan_not_available" | "approved_plan_changed" | "runner_not_migrated"
        | "aer_source_missing" | "aer_source_changed" | "dividend_core_source_missing"
        | "dividend_core_source_differs" | "trend_frozen_source_missing"
        | "trend_frozen_source_differs" | "trend_original_object_not_registered" | "trend_original_object_differs"
        | "aer_original_object_not_registered" | "aer_original_object_differs" | "aer_market_calendar_differs"
        | "cash_orders_source_missing" | "cash_orders_source_differs" | "invalid_research_order_admission"
        | "research_order_session_after_snapshot_cutoff"
        | "fire_frozen_source_differs")
}

enum Claimed {
    Ready(Value, Value, Value),
    Failed(Value),
}

fn claim_prepared(queue: &mut crate::queue::WorkerConnection<'_>, job: &Value, build: &str,
    prepared: Result<(Value, Value)>, started: Instant) -> Result<Option<Claimed>> {
    let prepared = match prepared {
        Err(error) if !invalid_job(&error) => return Err(error),
        other => other,
    };
    let Some(claimed) = queue.claim_new(build,job)? else { return Ok(None); };
    match prepared {
        Ok((plan,origin)) => Ok(Some(Claimed::Ready(claimed,plan,origin))),
        Err(error) => Ok(Some(Claimed::Failed(queue.transition(&claimed,"replay_failed",Some(error.code),
            Some(started.elapsed().as_secs_f64()))?))),
    }
}

/// Shared by HTTP admission and the new-job worker before any queue mutation.
pub(crate) fn validate_new_plan(plan: &Value, build: &str, release: &Path) -> Result<()> {
    prepare_new_plan(plan, build, release).map(|_| ())
}

/// Normal new-submission path. The queue selects only never-started jobs.
pub(crate) struct NormalWorker<'a> {
    pub store: &'a Store,
    pub registry: &'a Registry,
    pub archive: &'a Archive,
    pub work_root: &'a Path,
    pub release: &'a Path,
    pub build: &'a str,
}

fn fresh_directories(work: &Path, run: &str, orders: bool, trend: bool) -> Result<(PathBuf, PathBuf)> {
    if !wire::run_id(run) || !work.is_absolute() || !fs::symlink_metadata(work)
        .is_ok_and(|m| m.is_dir() && !is_link_or_reparse(&m)) { return Err(Error::bad("unsafe_work_directory")); }
    let work = work.canonicalize().map_err(|_| Error::bad("unsafe_work_directory"))?;
    let environment = work.join("engineering");
    match fs::create_dir(&environment) {
        Ok(()) => (),
        Err(error) if error.kind() == io::ErrorKind::AlreadyExists => (),
        Err(_) => return Err(Error::bad("unsafe_work_directory")),
    }
    if !fs::symlink_metadata(&environment).is_ok_and(|m| m.is_dir() && !is_link_or_reparse(&m))
        || environment.canonicalize().ok().as_deref() != Some(environment.as_path()) {
        return Err(Error::bad("unsafe_work_directory"));
    }
    let root = environment.join(run);
    fs::create_dir(&root).map_err(|_| Error::bad("work_directory_already_exists"))?;
    let audited = root.join("audited");
    fs::create_dir(&audited).map_err(|_| Error::bad("unsafe_work_directory"))?;
    let replay = if orders {
        if trend { audited.join("accounts") } else { audited.clone() }
    } else { root.join("replay") };
    if replay != audited {
        fs::create_dir(&replay).map_err(|_| Error::bad("unsafe_work_directory"))?;
    }
    Ok((replay, audited))
}

impl NormalWorker<'_> {
    pub(crate) fn step(&self) -> Result<Option<Value>> {
        let Some(mut queue) = self.store.worker()? else { return Ok(None); };
        let Some(job) = queue.next_new()? else { return Ok(None); };
        let release = self.release;
        let preflight_started = Instant::now();
        let prepared = (|| -> Result<(Value, Value)> {
            let plan = self.registry.get(wire::text(&job, "trial_id"), wire::text(&job, "definition_sha256"),
                wire::text(&job, "principal"))?;
            if wire::hash(&plan)? != wire::text(&job, "plan_sha256") { return Err(Error::bad("approved_plan_changed")); }
            let origin = prepare_new_plan(&plan, self.build, release)?;
            Ok((plan, origin))
        })();
        let (mut job, plan, origin) = match claim_prepared(&mut queue,&job,self.build,prepared,preflight_started)? {
            None => return Ok(None),
            Some(Claimed::Failed(job)) => return Ok(Some(job)),
            Some(Claimed::Ready(job,plan,origin)) => (job,plan,origin),
        };
        let mut started = Instant::now();
        let outcome = (|| -> Result<Value> {
            let runner = NativeRunner::select(&plan)?;
            let (replay, audited) = fresh_directories(self.work_root, wire::text(&job, "run_id"),
                matches!(runner, NativeRunner::CashOrders), plan["execution"]["formation_contract"] == "trend_round")?;
            started = Instant::now();
            let mut markets = crate::trend_replay::MarketCache::default();
            let receipt = runner.replay(&plan, release, &origin, &replay, &mut markets)?;
            let seconds = started.elapsed().as_secs_f64();
            job = queue.transition(&job, "verifying", None, Some(seconds))?;
            started = Instant::now();
            // The auditor reopens the frozen inputs and the persisted ledgers.
            let files = if matches!(runner, NativeRunner::CashOrders) {
                Value::Null // Each persisted table has its own reference in the order receipt.
            } else {
                evidence_files(&replay)?
            };
            let packet = json!({"plan":plan,"origin":origin,"replay_receipt":receipt,"replay_files":files});
            let (report, files) = runner.audit(&packet, release, &replay, &audited, &mut markets)?;
            let audit = json!({"report":report,"files":files,
                "attested_at":chrono::Utc::now().to_rfc3339_opts(chrono::SecondsFormat::Micros,false)});
            let seconds = started.elapsed().as_secs_f64();
            job = queue.transition(&job, "sealing", None, Some(seconds))?;
            started = Instant::now();
            worker_signing::issue_normal(&mut queue, self.archive, &audited, &plan, &job, &audit, Some(started))
        })();
        match outcome {
            Ok(completed) => Ok(Some(completed)),
            Err(error) if matches!(error.code, "worker_lock_lost" | "worker_fence_lost" | "job_state_changed") => Err(error),
            Err(error) => {
                let state = match wire::text(&job, "state") {
                    "queued" | "replaying" => "replay_failed",
                    "verifying" => "verification_failed",
                    "sealing" => "seal_failed",
                    _ => return Err(Error::new("job_record_integrity_error", 503)),
                };
                queue.transition(&job, state, Some(error.code), Some(started.elapsed().as_secs_f64())).map(Some)
            }
        }
    }
}

pub(crate) fn checked_audit(plan: &Value, audit: &Value) -> Result<()> {
    if !audit.is_object() || !wire::token(wire::text(audit, "audit_version"))
        || !audit["evaluation"].as_object().is_some_and(|v| !v.is_empty())
        || !audit["evaluation"]["stress_reference"].as_object().is_some_and(|v| !v.is_empty()) {
        return Err(Error::bad("invalid_verification_receipt"));
    }
    if plan::account_matrix(&audit["accounts"], false)? != plan::account_matrix(&plan["accounts"], true)? {
        return Err(Error::bad("verification_account_matrix_differs"));
    }
    for account in audit["accounts"].as_array().unwrap() {
        if !wire::digest(wire::text(account, "computation_id")) { return Err(Error::bad("invalid_computation_identity")); }
        let mut seen = BTreeSet::new();
        if !account["evidence"].as_array().is_some_and(|v| !v.is_empty() && v.iter().all(|name|
            name.as_str().is_some_and(|name| wire::member_name(name) && seen.insert(name)))) {
            return Err(Error::bad("invalid_account_evidence"));
        }
    }
    Ok(())
}

pub(crate) fn checked_audit_files(audit: &Value, files: &Value) -> Result<()> {
    let files = files.as_object().ok_or_else(|| Error::bad("invalid_verification_receipt"))?;
    for account in audit["accounts"].as_array().ok_or_else(|| Error::bad("invalid_verification_receipt"))? {
        for name in account["evidence"].as_array().ok_or_else(|| Error::bad("invalid_account_evidence"))? {
            if !name.as_str().is_some_and(|name| files.contains_key(name)) {
                return Err(Error::bad("account_evidence_not_found"));
            }
        }
    }
    Ok(())
}

pub(crate) fn evidence_files(root: &Path) -> Result<Value> {
    let mut files = Map::new();
    let mut todo = vec![(root.to_path_buf(), String::new())];
    while let Some((directory, prefix)) = todo.pop() {
        for entry in fs::read_dir(directory).map_err(|_| Error::bad("unsafe_artifact_path"))? {
            let entry = entry.map_err(|_| Error::bad("unsafe_artifact_path"))?;
            let metadata = fs::symlink_metadata(entry.path()).map_err(|_| Error::bad("unsafe_artifact_path"))?;
            if is_link_or_reparse(&metadata) { return Err(Error::bad("unsafe_artifact_path")); }
            let name = entry.file_name().into_string().map_err(|_| Error::bad("unsafe_artifact_path"))?;
            let relative = if prefix.is_empty() { name.clone() } else { format!("{prefix}/{name}") };
            if !wire::member_name(&relative) { return Err(Error::bad("unsafe_artifact_path")); }
            if metadata.is_dir() {
                if name != "__pycache__" { todo.push((entry.path(), relative)); }
            } else if metadata.is_file() && name != "artifact_bundle.json" {
                let (sha, bytes) = hash_file(&entry.path())?;
                files.insert(relative, json!({"sha256":sha,"bytes":bytes}));
            }
        }
    }
    Ok(Value::Object(files))
}

fn hash_file(path: &Path) -> Result<(String, u64)> {
    let mut file = File::open(path).map_err(|_| Error::bad("unsafe_artifact_path"))?;
    let mut digest = Sha256::new();
    let mut bytes = 0_u64;
    let mut block = [0; 65536];
    loop {
        let count = file.read(&mut block).map_err(|_| Error::bad("unsafe_artifact_path"))?;
        if count == 0 { break; }
        digest.update(&block[..count]);
        bytes = bytes.checked_add(count as u64).ok_or_else(|| Error::bad("unsafe_artifact_path"))?;
    }
    Ok((hex::encode(digest.finalize()), bytes))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_job_specific_source_failures_are_consumed() {
        assert!(invalid_job(&Error::bad("invalid_research_order_admission")));
        assert!(invalid_job(&Error::bad("research_order_session_after_snapshot_cutoff")));
        assert!(!invalid_job(&Error::bad("research_order_admission_unavailable")));
        assert!(invalid_job(&Error::bad("aer_source_missing")));
        assert!(invalid_job(&Error::bad("approved_plan_changed")));
        assert!(!invalid_job(&Error::new("unsafe_plan_directory",503)));
        assert!(!invalid_job(&Error::new("aer_source_unavailable",503)));
        assert!(!invalid_job(&Error::bad("missing_mysql_settings")));
    }

    #[test]
    #[ignore = "uses a disposable engineering MySQL namespace; no financial account is run"]
    fn a_bad_new_job_does_not_block_the_next_submission() {
        use mysql::prelude::Queryable;
        let prefix = format!("qr_bt_eng_test{}_",&uuid::Uuid::new_v4().simple().to_string()[..12]);
        let store = Store::new(&prefix,"engineering").unwrap();
        store.initialize().unwrap();
        let request = |id: &str| json!({"trial_id":id,"definition_sha256":"a".repeat(64),"idempotency_key":id});
        let plan = json!({"disclosure":"owner"});
        let first = request("first");
        let submissions = std::thread::scope(|scope| {
            let handles: Vec<_> = (0..4).map(|_| scope.spawn(|| store.submit("research",&first,&plan, None).unwrap())).collect();
            handles.into_iter().map(|handle|handle.join().unwrap()).collect::<Vec<_>>()
        });
        assert_eq!(submissions.iter().filter(|(_,created)| *created).count(),1);
        assert!(submissions.iter().all(|(job,_)| job == &submissions[0].0));
        let mut conflict = first.clone();
        conflict["trial_id"] = json!("different");
        assert_eq!(store.submit("research",&conflict,&plan, None).unwrap_err().code, "idempotency_conflict");
        store.submit("research",&request("second"),&plan, None).unwrap();
        {
            let mut queue = store.worker().unwrap().unwrap();
            assert!(store.worker().unwrap().is_none());
            let job = queue.next_new().unwrap().unwrap();
            let failure = claim_prepared(&mut queue,&job,&"b".repeat(64),Err(Error::bad("aer_source_missing")),Instant::now()).unwrap();
            let Some(Claimed::Failed(failed)) = failure else { panic!("invalid new job must fail"); };
            assert_eq!(failed["state"],"replay_failed");
            assert_eq!(failed["failure"],"aer_source_missing");
            let next = queue.next_new().unwrap().unwrap();
            assert_ne!(next["run_id"],failed["run_id"]);
            assert_eq!(next["state"],"queued");
            let unavailable = claim_prepared(&mut queue,&next,&"b".repeat(64),
                Err(Error::new("aer_source_unavailable",503)),Instant::now()).err().unwrap();
            assert_eq!(unavailable.code,"aer_source_unavailable");
            assert_eq!(queue.next_new().unwrap().unwrap(),next);
            let claimed = queue.claim_new(&"b".repeat(64), &next).unwrap().unwrap();
            let verifying = queue.transition(&claimed,"verifying",None,None).unwrap();
            let stale = queue.transition(&claimed,"replay_failed",Some("late_failure"),None).unwrap_err();
            assert_eq!(stale.code,"job_state_changed");
            let failed = queue.transition(&verifying,"verification_failed",Some("audit_differs"),Some(1.)).unwrap();
            assert!(failed["attestation"].is_null() && failed["exposed_at"].is_null());
            assert_eq!(failed["sequence"].as_u64(),Some(3));
            assert!(store.result(wire::text(&failed,"run_id"),"research").is_err());
            let (third,_) = store.submit("research",&request("third"),&plan, None).unwrap();
            let claimed = queue.claim_new(&"b".repeat(64),&third).unwrap().unwrap();
            let verifying = queue.transition(&claimed,"verifying",None,None).unwrap();
            let sealing = queue.transition(&verifying,"sealing",None,None).unwrap();
            let failed = queue.transition(&sealing,"seal_failed",Some("archive_readback_failed"),None).unwrap();
            assert!(failed["attestation"].is_null() && failed["exposed_at"].is_null());
            assert!(store.result(wire::text(&failed,"run_id"),"research").is_err());
            assert!(queue.next_new().unwrap().is_none());
        }
        // These exact names were created by this test's random namespace.
        let mut conn = store.connection().unwrap();
        for suffix in ["backtest_job_event","backtest_job","object"] {
            conn.query_drop(format!("DROP TABLE {}",store.table(suffix))).unwrap();
        }
    }
    #[test]
    fn audit_refuses_missing_roles_or_unsafe_evidence() {
        let plan = json!({"accounts":[
            {"role":"candidate","cohort":"continuous","scenario":"normal"},
            {"role":"base","cohort":"continuous","scenario":"normal"}]});
        let mut report = json!({"audit_version":"fixture-v1",
            "evaluation":{"stress_reference":{"status":"fixture"}}, "accounts":[
                {"role":"candidate","cohort":"continuous","scenario":"normal",
                    "computation_id":"a".repeat(64),"evidence":["ledger"]}]});
        assert_eq!(checked_audit(&plan, &report).unwrap_err().code, "verification_account_matrix_differs");
        report["accounts"].as_array_mut().unwrap().push(json!({"role":"base","cohort":"continuous",
            "scenario":"normal","computation_id":"b".repeat(64),"evidence":["../outside"]}));
        assert_eq!(checked_audit(&plan, &report).unwrap_err().code, "invalid_account_evidence");
        report["accounts"][1]["evidence"] = json!(["ledger", "ledger"]);
        assert_eq!(checked_audit(&plan, &report).unwrap_err().code, "invalid_account_evidence");
        report["accounts"][1]["evidence"] = json!(["base/ledger"]);
        assert!(checked_audit(&plan, &report).is_ok());
        assert_eq!(checked_audit_files(&report, &json!({"ledger":{}})).unwrap_err().code, "account_evidence_not_found");
        report["evaluation"]["stress_reference"] = json!({});
        assert_eq!(checked_audit(&plan, &report).unwrap_err().code, "invalid_verification_receipt");
    }
}
