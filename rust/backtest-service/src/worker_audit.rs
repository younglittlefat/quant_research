//! Fixed Rust engineering replay and audit children. Both use the coordinator's
//! Windows identity in this installation. The signed handoff binds what the
//! coordinator claimed, and the auditor independently checks the registered plan
//! and persisted accounts. Separate OS identities and ACLs are needed to protect
//! those authorities from each other and from researchers in production.
use crate::{
    error::{Error, Result},
    native_sealing,
    plan::Registry,
    queue::Owner,
    wire, worker, worker_isolation::is_link_or_reparse,
    worker_runners::NativeRunner, worker_signing,
};
use chrono::{SecondsFormat, Utc};
use ed25519_dalek::{Signer, SigningKey, VerifyingKey};
use serde_json::{json, Value};
use std::{env, fs, io::{Read, Write}, path::{Path, PathBuf}, process::{Command, Stdio}};

const LIMIT: usize = 128 * 1024 * 1024;

struct Installation {
    prefix: String,
    work: PathBuf,
    release: PathBuf,
    build: String,
    coordinator_public: VerifyingKey,
    auditor_id: String,
    auditor_public: VerifyingKey,
    auditor_key_path: PathBuf,
}

/// Read the audit public authority from the same operator-controlled install.
/// The auditor private key is opened only by the separate audit child.
pub(crate) fn authority(path: &Path) -> Result<(String, VerifyingKey)> {
    let install = installation(path)?;
    Ok((install.auditor_id, install.auditor_public))
}

/// Only fixed host variables survive; particularly no database credentials,
/// bearer, HOME, profile, dynamic loader settings or user-supplied PATH.
fn host_environment(entries: impl IntoIterator<Item = (std::ffi::OsString, std::ffi::OsString)>)
    -> Vec<(std::ffi::OsString, std::ffi::OsString)> {
    entries.into_iter().filter(|(key, _)| ["SYSTEMROOT", "WINDIR"].iter()
        .any(|allowed| key.to_string_lossy().eq_ignore_ascii_case(allowed))).collect()
}

fn installation(path: &Path) -> Result<Installation> {
    let path = crate::checked_file(path)?;
    if path.file_name().and_then(|n| n.to_str()) != Some("installation.json") {
        return Err(Error::bad("invalid_auditor_installation"));
    }
    let release = path.parent().ok_or_else(|| Error::bad("invalid_auditor_installation"))?.to_path_buf();
    let exe = env::current_exe().and_then(fs::canonicalize).map_err(|_| Error::bad("build_identity_unavailable"))?;
    if exe.parent() != Some(release.as_path()) { return Err(Error::bad("invalid_auditor_installation")); }
    let config = wire::parse(&fs::read(path).map_err(|_| Error::bad("invalid_auditor_installation"))?)?;
    let build = crate::build_id()?;
    let prefix = wire::text(&config, "store_prefix");
    let id = wire::text(&config, "audit_key_id");
    if config["schema"] != 1 || config["environment"] != "engineering"
        || !wire::engineering_prefix(prefix) || config["build_sha256"] != build
        || !wire::token(id) {
        return Err(Error::bad("invalid_auditor_installation"));
    }
    let work = PathBuf::from(wire::text(&config, "work_root"));
    let auditor_key_path = PathBuf::from(wire::text(&config, "audit_key_file"));
    if !work.is_absolute() || !auditor_key_path.is_absolute() {
        return Err(Error::bad("invalid_auditor_installation"));
    }
    let public_key = |field| -> Result<VerifyingKey> {
        let key = wire::text(&config, field);
        if !wire::digest(key) { return Err(Error::bad("invalid_auditor_installation")); }
        let mut bytes = [0; 32];
        hex::decode_to_slice(key, &mut bytes).map_err(|_| Error::bad("invalid_auditor_installation"))?;
        VerifyingKey::from_bytes(&bytes).map_err(|_| Error::bad("invalid_auditor_installation"))
    };
    Ok(Installation { prefix:prefix.into(), work, release, build, auditor_id:id.into(),
        coordinator_public:public_key("public_key_hex")?, auditor_public:public_key("audit_public_key_hex")?, auditor_key_path })
}

fn output_directory(work: &Path, run: &str, stage: &str) -> Result<PathBuf> {
    let invalid = || Error::bad("unsafe_stage_directory");
    let safe = |path: &Path| fs::symlink_metadata(path).is_ok_and(|m| m.is_dir() && !is_link_or_reparse(&m));
    if !wire::run_id(run) || !work.is_absolute() || !safe(work) { return Err(invalid()); }
    let mut path = work.canonicalize().map_err(|_| invalid())?;
    for name in ["engineering", run, stage] {
        path.push(name);
        if !safe(&path) || path.canonicalize().ok().as_deref() != Some(path.as_path()) { return Err(invalid()); }
    }
    Ok(path)
}

fn require_empty(path: &Path) -> Result<()> {
    if fs::read_dir(path).map_err(|_| Error::bad("unsafe_stage_directory"))?.next().is_some() {
        return Err(Error::bad("stage_directory_not_empty"));
    }
    Ok(())
}

#[derive(Clone, Copy)]
enum Stage { Replay, Audit }

impl Stage {
    fn command(self) -> &'static str {
        match self { Self::Replay => "internal-engineering-replay", Self::Audit => "internal-engineering-audit" }
    }

    fn state(self) -> &'static str {
        match self { Self::Replay => "replaying", Self::Audit => "verifying" }
    }
}

fn checked_claims<'a>(packet: &'a Value, install: &Installation, stage: Stage) -> Result<(&'a Value, Owner)> {
    let claims = &packet["claims"];
    worker_signing::verify_audit(packet, claims, &install.coordinator_public)?;
    let job = &claims["job"];
    let owner = &job["normal_owner"];
    if !wire::fields(claims, &["schema", "stage", "store_prefix", "build_sha256", "job", "inputs"])
        || claims["schema"] != "qr-backtest-engineering-handoff-v1" || claims["stage"] != stage.state()
        || claims["store_prefix"] != install.prefix || claims["build_sha256"] != install.build
        || job["state"] != stage.state() || !wire::run_id(wire::text(job, "run_id"))
        || owner["environment"] != "engineering" || owner["run_id"] != job["run_id"]
        || owner["build_sha256"] != install.build || owner["owner_epoch"] != 1
        || !wire::run_id(wire::text(owner, "owner_token")) {
        return Err(Error::bad("invalid_stage_handoff"));
    }
    Ok((claims, Owner { epoch:1, token:wire::text(owner, "owner_token").to_owned() }))
}

fn exchange(installation_path: &Path, install: &Installation, stage: Stage, job: &Value,
    inputs: Value, signer: &SigningKey) -> Result<(Value, String)> {
    let claims = json!({"schema":"qr-backtest-engineering-handoff-v1", "stage":stage.state(),
        "store_prefix":install.prefix,"build_sha256":install.build,"job":job,"inputs":inputs});
    let canonical = wire::canonical(&claims)?;
    let signature = signer.sign(canonical.as_bytes());
    let request_sha256 = wire::sha256(canonical.as_bytes());
    let envelope = json!({"claims":claims,"signature":hex::encode(signature.to_bytes())});
    let raw = wire::canonical(&envelope)?;
    if raw.len() > LIMIT { return Err(Error::bad("stage_request_too_large")); }
    let exe = env::current_exe().and_then(fs::canonicalize).map_err(|_| Error::bad("build_identity_unavailable"))?;
    let mut command = Command::new(exe);
    command.arg(stage.command()).arg(installation_path).current_dir(&install.release)
        .env_clear().envs(host_environment(env::vars_os())).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped());
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
    }
    let failed = || Error::new(match stage {
        Stage::Replay => "native_replay_process_failed",
        Stage::Audit => "independent_audit_process_failed",
    }, 503);
    let mut child = command.spawn().map_err(|_| failed())?;
    let sent = child.stdin.take().ok_or_else(failed).and_then(|mut stdin| stdin.write_all(raw.as_bytes()).map_err(|_| failed()));
    let child_output = child.wait_with_output().map_err(|_| failed())?;
    if !child_output.status.success() {
        if let Ok(code) = std::str::from_utf8(&child_output.stderr) {
            let code = code.trim();
            if wire::token(code) { eprintln!("{}: {code}", stage.command()); }
        }
        return Err(failed());
    }
    sent?;
    if child_output.stdout.len() > LIMIT { return Err(Error::bad("stage_response_too_large")); }
    Ok((wire::parse(&child_output.stdout)?, request_sha256))
}

pub(crate) fn replay(installation_path: &Path, plan: &Value, job: &Value, origin: &Value,
    signer: &SigningKey) -> Result<Value> {
    let install = installation(installation_path)?;
    let (response, request_sha256) = exchange(installation_path, &install, Stage::Replay, job,
        json!({"plan":plan,"origin":origin}), signer)?;
    if !wire::fields(&response, &["request_sha256", "receipt", "files"])
        || response["request_sha256"] != request_sha256
        || !response["receipt"].as_object().is_some_and(|r| !r.is_empty())
        || !response["files"].as_object().is_some_and(|r| !r.is_empty()) {
        return Err(Error::bad("invalid_replay_receipt"));
    }
    Ok(response)
}

/// The caller supplies the claimed job, and the audit child verifies its
/// signed handoff and independently resolves the plan from the installation.
pub(crate) fn run(installation_path: &Path, plan: &Value, job: &Value, owner: &Owner,
    output: &Path, audit_output: &Path, replay: &Value, origin: &Value, signer: &SigningKey) -> Result<Value> {
    let install = installation(installation_path)?;
    let (response, _) = exchange(installation_path, &install, Stage::Audit, job,
        json!({"replay_receipt":replay["receipt"],"replay_files":replay["files"],"origin":origin}), signer)?;
    if !wire::fields(&response, &["schema", "audit", "proof"])
        || response["schema"] != "qr-backtest-engineering-audit-response-v1"
        || (!matches!(NativeRunner::select(plan)?, NativeRunner::CashOrders) &&
            (worker::evidence_files(output)? != replay["files"] ||
             worker::evidence_files(audit_output)? != response["audit"]["files"])) {
        return Err(Error::bad("invalid_verification_receipt"));
    }
    let claims = worker_signing::audit_claims(&install.prefix, "engineering", plan, job,
        &response["audit"], owner, &install.auditor_id)?;
    worker_signing::verify_audit(&response["proof"], &claims, &install.auditor_public)?;
    if matches!(NativeRunner::select(plan)?, NativeRunner::CashOrders) {
        // The order auditor checked delivery and the issuer repeats it against this signed inventory.
        return Ok(response);
    }
    worker::checked_audit(plan, &response["audit"]["report"])?;
    worker::checked_audit_files(&response["audit"]["report"], &response["audit"]["files"])?;
    NativeRunner::select(plan)?.check_delivery(plan, &response["audit"]["report"], &response["audit"]["files"])?;
    native_sealing::validate_stress_reference(&plan["accounts"], &response["audit"]["report"]["evaluation"]["stress_reference"])?;
    Ok(response)
}

fn read_request() -> Result<Value> {
    if host_environment(env::vars_os()).len() != env::vars_os().count() {
        return Err(Error::bad("unsafe_stage_environment"));
    }
    let mut raw = Vec::new();
    std::io::stdin().take((LIMIT + 1) as u64).read_to_end(&mut raw).map_err(|_| Error::bad("invalid_stage_request"))?;
    if raw.len() > LIMIT { return Err(Error::bad("stage_request_too_large")); }
    wire::parse(&raw)
}

fn write_response(response: &Value) -> Result<()> {
    let raw = wire::canonical(response)?;
    if raw.len() > LIMIT { return Err(Error::bad("stage_response_too_large")); }
    std::io::stdout().write_all(raw.as_bytes()).map_err(|_| Error::unavailable())
}

pub(crate) fn replay_child(installation_path: &Path) -> Result<()> {
    let packet = read_request()?;
    let install = installation(installation_path)?;
    let (claims, _) = checked_claims(&packet, &install, Stage::Replay)?;
    let inputs = &claims["inputs"];
    let plan = &inputs["plan"];
    let job = &claims["job"];
    if !wire::fields(inputs, &["plan", "origin"]) || plan["build_sha256"] != install.build
        || plan["trial_id"] != job["trial_id"] || plan["definition_sha256"] != job["definition_sha256"]
        || plan["disclosure"] != job["disclosure"] || wire::hash(plan)? != job["plan_sha256"]
        || !plan["principals"].as_array().is_some_and(|principals| principals.contains(&job["principal"])) {
        return Err(Error::bad("invalid_replay_scope"));
    }
    let output = output_directory(&install.work, wire::text(job, "run_id"), "replay")?;
    require_empty(&output)?;
    let receipt = NativeRunner::select(plan)?.replay(plan, &install.release, &inputs["origin"], &output)?;
    let files = worker::evidence_files(&output)?;
    write_response(&json!({"request_sha256":wire::hash(claims)?,"receipt":receipt,"files":files}))
}

fn registered_plan(install: &Installation, job: &Value) -> Result<Value> {
    let path = crate::checked_file(&install.release.join("config.json"))?;
    if path.parent() != Some(install.release.as_path()) { return Err(Error::bad("invalid_auditor_installation")); }
    let config = crate::settings(path.to_str().ok_or_else(|| Error::bad("invalid_auditor_installation"))?)?;
    if config["environment"] != "engineering" || config["store_prefix"] != install.prefix {
        return Err(Error::bad("invalid_auditor_installation"));
    }
    let root = config["plan_dir"].as_str().map(Path::new);
    if root.is_some_and(|root| root.canonicalize().ok().as_deref() != Some(install.release.join("plans").as_path())) {
        return Err(Error::bad("unsafe_plan_directory"));
    }
    Registry::new(&config["plans"], root)?.get(wire::text(job, "trial_id"), wire::text(job, "definition_sha256"),
        wire::text(job, "principal"))
}

pub(crate) fn child(installation_path: &Path) -> Result<()> {
    let packet = read_request()?;
    let install = installation(installation_path)?;
    let (claims, owner) = checked_claims(&packet, &install, Stage::Audit)?;
    let job = &claims["job"];
    let inputs = &claims["inputs"];
    if !wire::fields(inputs, &["replay_receipt", "replay_files", "origin"])
        || !inputs["replay_receipt"].as_object().is_some_and(|m| !m.is_empty()) {
        return Err(Error::bad("invalid_audit_scope"));
    }
    let plan = registered_plan(&install, job)?;
    if plan["build_sha256"] != install.build { return Err(Error::bad("invalid_audit_scope")); }
    worker_signing::audit_claims(&install.prefix, "engineering", &plan, job,
        &json!({}), &owner, &install.auditor_id)?;
    let run = wire::text(job, "run_id");
    let output = output_directory(&install.work, run, "replay")?;
    let audit_output = output_directory(&install.work, run, "audited")?;
    require_empty(&audit_output)?;
    let runner = NativeRunner::select(&plan)?;
    let order_inventory = matches!(runner, NativeRunner::CashOrders);
    let verify_replay = || -> Result<()> {
        if !order_inventory && worker::evidence_files(&output)? != inputs["replay_files"] {
            return Err(Error::bad("verified_evidence_changed"));
        }
        Ok(())
    };
    verify_replay()?;
    let audit_input = json!({"plan":plan,"origin":inputs["origin"],"replay_receipt":inputs["replay_receipt"],"replay_files":inputs["replay_files"]});
    let (report, files) = runner.audit(&audit_input, &install.release, &output, &audit_output)?;
    verify_replay()?;
    let saved = json!({"report":report,"files":files,"attested_at":Utc::now().to_rfc3339_opts(SecondsFormat::Micros, false)});
    let claims = worker_signing::audit_claims(&install.prefix, "engineering", &plan, job,
        &saved, &owner, &install.auditor_id)?;
    let path = crate::checked_file(&install.auditor_key_path)?;
    let mut data = fs::read(path).map_err(|_| Error::bad("invalid_auditor_signing_key"))?;
    let mut seed = [0; 32];
    let decoded = std::str::from_utf8(&data).ok().and_then(|s| hex::decode_to_slice(s.trim(), &mut seed).ok());
    data.fill(0);
    if decoded.is_none() { return Err(Error::bad("invalid_auditor_signing_key")); }
    let key = SigningKey::from_bytes(&seed);
    seed.fill(0);
    if key.verifying_key() != install.auditor_public { return Err(Error::bad("invalid_auditor_signing_key")); }
    let proof = json!({"claims":claims,"signature":hex::encode(key.sign(wire::canonical(&claims)?.as_bytes()).to_bytes())});
    write_response(&json!({"schema":"qr-backtest-engineering-audit-response-v1","audit":saved,"proof":proof}))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn claimed_handoff_binds_stage_owner_and_independent_registration() {
        let root = crate::worker_fixture::create("qr-rust-handoff");
        let signer = SigningKey::from_bytes(&[7; 32]);
        let install = Installation {
            prefix: "qr_bt_eng_rust_handoff_".into(), work: root.clone(), release: root.clone(),
            build: "c".repeat(64), coordinator_public: signer.verifying_key(), auditor_id: "audit".into(),
            auditor_public: SigningKey::from_bytes(&[8; 32]).verifying_key(), auditor_key_path: root.join("unused"),
        };
        let plan = json!({"schema":"qr-backtest-plan-v1", "trial_id":"registered", "task_id":"task",
            "lane":"trend_following", "definition_sha256":"a".repeat(64), "plan_revision":"b".repeat(64),
            "build_sha256":install.build, "principals":["research"], "runner":"historical", "disclosure":"owner",
            "execution":{"schema":"fixture"}, "accounts":[{"role":"candidate","cohort":"continuous","scenario":"normal"}]});
        let config = json!({"schema":"qr-backtest-service-v1", "environment":"engineering",
            "store_prefix":install.prefix, "plans":[plan]});
        let path = root.join("config.json");
        fs::write(&path, wire::canonical(&config).unwrap()).unwrap();
        let run = "1".repeat(32);
        let token = "2".repeat(32);
        let job = json!({"run_id":run,"trial_id":plan["trial_id"],"definition_sha256":plan["definition_sha256"],
            "plan_sha256":wire::hash(&plan).unwrap(),"principal":"research","state":"verifying",
            "disclosure":"owner","request_sha256":"d".repeat(64),"created_at":"2026-12-05T00:00:00+00:00","sequence":2,
            "normal_owner":{"environment":"engineering","run_id":run,"owner_epoch":1,"owner_token":token,
                "build_sha256":install.build}});
        let mut claims = json!({"schema":"qr-backtest-engineering-handoff-v1", "stage":"verifying",
            "store_prefix":install.prefix,"build_sha256":install.build,"job":job,"inputs":{"replay_files":{}}});
        let seal = |claims: &Value| {
            let signature = signer.sign(wire::canonical(claims).unwrap().as_bytes());
            json!({"claims":claims,"signature":hex::encode(signature.to_bytes())})
        };
        let signed = seal(&claims);
        let (checked, owner) = checked_claims(&signed, &install, Stage::Audit).unwrap();
        assert_eq!(owner.token, token);
        let registered = registered_plan(&install, &checked["job"]).unwrap();
        assert_eq!(registered, plan);
        assert!(worker_signing::audit_claims(&install.prefix, "engineering", &registered, &job,
            &json!({}), &owner, &install.auditor_id).is_ok());
        assert!(checked_claims(&signed, &install, Stage::Replay).is_err());
        let mut changed = signed;
        changed["claims"]["inputs"]["replay_files"] = json!({"changed":true});
        assert!(checked_claims(&changed, &install, Stage::Audit).is_err());
        claims["job"]["normal_owner"]["run_id"] = json!("3".repeat(32));
        assert!(checked_claims(&seal(&claims), &install, Stage::Audit).is_err());
        let mut changed_config = config;
        changed_config["plans"][0]["plan_revision"] = json!("e".repeat(64));
        fs::write(&path, wire::canonical(&changed_config).unwrap()).unwrap();
        let changed_plan = registered_plan(&install, &job).unwrap();
        assert!(worker_signing::audit_claims(&install.prefix, "engineering", &changed_plan, &job,
            &json!({}), &owner, &install.auditor_id).is_err());
        let replay = root.join("engineering").join(&run).join("replay");
        fs::create_dir_all(&replay).unwrap();
        assert_eq!(output_directory(&root, &run, "replay").unwrap(), replay);
        assert!(output_directory(&root, &"3".repeat(32), "replay").is_err());
        assert!(output_directory(&root, &run, "audited").is_err());
        fs::write(&path, wire::canonical(&json!({"schema":"qr-backtest-service-v1", "environment":"engineering",
            "store_prefix":install.prefix, "plans":[]})).unwrap()).unwrap();
        assert_eq!(registered_plan(&install, &job).unwrap_err().code, "plan_not_available");
        crate::worker_fixture::cleanup(&root, "qr-rust-handoff");
    }

    #[test]
    fn auditor_drops_credentials_and_rejects_unready_runners() {
        let incoming = [("SYSTEMROOT", "root"), ("MYSQL_PASSWORD", "secret"),
            ("QR_BACKTEST_TOKEN", "token"), ("HOME", "profile"), ("PATH", "path"), ("WINDIR", "windows")]
            .into_iter().map(|(k,v)| (k.into(), v.into()));
        let allowed = host_environment(incoming);
        assert_eq!(allowed.len(), 2);
        assert!(allowed.iter().all(|(k,_)| ["SYSTEMROOT", "WINDIR"].iter()
            .any(|name| k.to_string_lossy().eq_ignore_ascii_case(name))));
        for runner in ["trend_round", "fire53_reconstruction", "aer_reconstruction", "dividend_search"] {
            assert!(!worker::complete_runner_available(&json!({"runner":runner})));
        }
    }
}
