//! Historical trend engineering replay and audit for an approved native definition.
use crate::{attestation, error::{Error, Result}, plan, queue::Store, trend_replay,
    trend_base_readback, trend_base_tables, trend_base_verify, wire, worker_trend62_package};
use serde_json::{json, Value};
use std::{fs::{self, OpenOptions}, io::Write, path::{Path, PathBuf}};

pub(crate) const SCHEMA: &str = "qr-trend62-rust-historical-v1";
pub(crate) const DELIVERY_SCOPE: &str = "trend_historical_engineering";
pub(crate) const REGISTERED_AUDIT: &str = "historical_exact_registered_trend_v1";

fn bad() -> Error { Error::bad("unsupported_trend62_rust_plan") }

fn checked_frozen_bytes(path: &Path, reference: &Value) -> Result<Vec<u8>> {
    let digest = wire::text(reference, "sha256");
    if !wire::fields(reference, &["path", "sha256", "bytes"]) || !path.is_absolute() || !wire::digest(digest) {
        return Err(bad());
    }
    let raw = fs::read(path).map_err(|error| {
        if error.kind() == std::io::ErrorKind::NotFound && path.parent().is_some_and(|p| p.is_dir()) {
            Error::bad("trend_frozen_source_missing")
        } else { Error::new("trend_frozen_source_unavailable", 503) }
    })?;
    if reference["bytes"].as_u64() != Some(raw.len() as u64) || wire::sha256(&raw) != digest {
        return Err(Error::bad("trend_frozen_source_differs"));
    }
    Ok(raw)
}

fn bytes(reference: &Value) -> Result<Vec<u8>> {
    checked_frozen_bytes(Path::new(wire::text(reference, "path")), reference)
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

/// Inputs for an operator-registered historical campaign. These are bound to
/// the campaign itself, not to a previous service execution or signature.
pub(crate) struct RegisteredInputs {
    pub(crate) scope: trend_replay::matrix::MatrixPlan,
    pub(crate) review: Vec<u8>,
    pub(crate) result: Value,
    sources: Value,
}

pub(crate) fn supports_registered(plan: &Value) -> bool {
    plan["runner"] == "historical" && plan["lane"] == "trend_following"
        && plan["execution"]["schema"] == "historical_campaign_replay_v1"
        && plan::check_plan(plan).is_ok()
}

fn registered_identity(plan: &Value) -> Result<()> {
    let execution = &plan["execution"];
    if plan["trial_id"] != execution["comparison_id"] || plan["task_id"] != execution["run_id"]
        || plan["plan_revision"] != execution["plan_ref"]["sha256"] || execution.get("cost_policy").is_some() {
        return Err(bad());
    }
    Ok(())
}

fn check_requested_base(request: &Value, providers: &serde_json::Map<String,Value>) -> Result<()> {
    let target = wire::text(&request["mandate"],"target");
    let requested = request["mandate"]["benchmarks"].get(target).ok_or_else(bad)?;
    let registered = providers.get(target).ok_or_else(bad)?;
    if requested != registered { return Err(bad()); }
    Ok(())
}

struct RegisteredArchive {
    workspace: PathBuf,
    account_root: PathBuf,
    catalog: Value,
}

impl RegisteredArchive {
    fn read(execution: &Value) -> Result<Self> {
        let workspace = PathBuf::from(wire::text(execution, "workspace"));
        let account_root = PathBuf::from(wire::text(execution, "original_account_root"));
        if !workspace.is_absolute() || !account_root.is_absolute() { return Err(bad()); }
        let reference = &execution["archive_catalog_ref"];
        let catalog = if reference.is_null() {
            Value::Null
        } else {
            let path = workspace.join(wire::text(reference, "path"));
            let catalog = wire::parse(&checked_frozen_bytes(&path, reference)?)?;
            if catalog["schema"] != "backtest_historical_read_catalog_v1"
                || !Path::new(wire::text(&catalog, "object_root")).is_absolute()
                || !catalog["objects"].is_object() {
                return Err(bad());
            }
            catalog
        };
        Ok(Self { workspace, account_root, catalog })
    }

    fn bytes(&self, path: &Path, digest: &str, bytes: Option<u64>) -> Result<Vec<u8>> {
        if !wire::digest(digest) || !path.is_absolute() { return Err(bad()); }
        let (raw, expected_bytes) = match fs::read(path) {
            Ok(raw) => (raw, bytes),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                let member = &self.catalog["objects"][digest];
                let size = member["bytes"].as_u64().ok_or_else(|| Error::bad("trend_original_object_not_registered"))?;
                let expected = Path::new(wire::text(&self.catalog, "object_root"));
                let expected = expected.join(&digest[..2]).join(&digest[2..4]).join(digest);
                let indicated = fs::canonicalize(wire::text(member, "path")).map_err(|_| bad())?;
                if !wire::fields(member, &["path", "bytes"]) || bytes.is_some_and(|bytes| bytes != size)
                    || indicated != fs::canonicalize(expected).map_err(|_| bad())? {
                    return Err(bad());
                }
                (fs::read(indicated).map_err(|_| Error::new("trend_original_object_unavailable", 503))?, Some(size))
            },
            Err(_) => return Err(Error::new("trend_original_object_unavailable", 503)),
        };
        if expected_bytes.is_some_and(|size| size != raw.len() as u64) || wire::sha256(&raw) != digest {
            return Err(Error::bad("trend_original_object_differs"));
        }
        Ok(raw)
    }

    fn frozen(&self, reference: &Value) -> Result<Vec<u8>> {
        if !wire::fields(reference, &["path", "sha256", "bytes"]) || wire::text(reference, "path").is_empty() {
            return Err(bad());
        }
        let size = reference["bytes"].as_u64().ok_or_else(bad)?;
        self.bytes(&self.workspace.join(wire::text(reference, "path")), wire::text(reference, "sha256"), Some(size))
    }

    fn source_location(&self, reference: &Value) -> Result<Value> {
        let digest = wire::text(reference,"sha256");
        let original = self.workspace.join(wire::text(reference,"path"));
        if !wire::digest(digest) || !original.is_absolute() || !reference["bytes"].is_u64() { return Err(bad()); }
        match fs::metadata(&original) {
            Ok(metadata) if metadata.is_file() => return Ok(reference.clone()),
            Ok(_) => return Err(Error::bad("trend_frozen_source_differs")),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {},
            Err(_) => return Err(Error::new("trend_frozen_source_unavailable",503)),
        }
        let member = &self.catalog["objects"][digest];
        if member.is_null() {
            return Err(if original.parent().is_some_and(|parent| parent.is_dir()) {
                Error::bad("trend_frozen_source_missing")
            } else { Error::new("trend_frozen_source_unavailable",503) });
        }
        let root = Path::new(wire::text(&self.catalog,"object_root"));
        let expected = root.join(&digest[..2]).join(&digest[2..4]).join(digest);
        if !wire::fields(member,&["path","bytes"]) || member["bytes"] != reference["bytes"] { return Err(bad()); }
        let indicated = fs::canonicalize(wire::text(member,"path"))
            .map_err(|_| Error::new("trend_frozen_source_unavailable",503))?;
        if indicated != fs::canonicalize(expected).map_err(|_| Error::new("trend_frozen_source_unavailable",503))? {
            return Err(bad());
        }
        let mut located = reference.clone();
        located["path"] = json!(indicated);
        Ok(located)
    }

    fn book(&self, scope: &trend_replay::matrix::MatrixPlan, row: &Value) -> Result<(Value, String)> {
        let id = wire::text(row, "account_id");
        if !wire::digest(id) { return Err(bad()); }
        let folder = self.account_root.join("accounts").join(id);
        let digest = wire::text(row, "manifest_sha256");
        let manifest = wire::parse(&self.bytes(&folder.join("manifest.json"), digest, None)?)?;
        if manifest["identity"] != row["identity"] || manifest["audit"] != row["audit"]
            || manifest["tables"].as_object().is_none_or(|m| m.len() != scope.tables().len()) {
            return Err(bad());
        }
        let book = trend_base_readback::decode_book(|name| {
            let table = name.strip_suffix(".parquet").ok_or_else(bad)?;
            let reference = &manifest["tables"][table];
            if reference["file"] != name { return Err(bad()); }
            let raw = self.bytes(&folder.join(name), wire::text(reference, "sha256"), None)?;
            let (rows, columns) = worker_trend62_package::table_shape(&raw)?;
            if reference["rows"].as_u64() != Some(rows) || reference["columns"] != json!(columns) {
                return Err(bad());
            }
            Ok(raw)
        })?;
        Ok((book, digest.to_owned()))
    }
}

fn check_base_equivalences(research: &Value, workload: &Value) -> Result<()> {
    let base_provider = wire::hash(&research["delivery_contract"]["base_provider"])?;
    let aliases = workload["base_equivalences"].as_object().ok_or_else(bad)?;
    for (name, alias) in aliases {
        if alias.is_null() { continue; }
        let native = &workload["native_accounts"][wire::text(alias, "native_role")];
        let original = &native["identity"];
        let prepared = &alias["prepared_identity"];
        let mut original_fields = original.as_object().ok_or_else(bad)?.clone();
        let mut prepared_fields = prepared.as_object().ok_or_else(bad)?.clone();
        original_fields.remove("computation_files");
        prepared_fields.remove("computation_files");
        if workload["base_accounts"][name] != *native || prepared_fields != original_fields
            || prepared["computation_files"]["provider"] != base_provider {
            return Err(bad());
        }
    }
    Ok(())
}

/// Resolve a normal registered trend campaign using only its frozen contract.
/// Financial execution and independent delivery checks remain separate.
pub(crate) fn prepare_registered(plan: &Value) -> Result<RegisteredInputs> {
    if !supports_registered(plan) { return Err(bad()); }
    registered_identity(plan)?;
    let execution = &plan["execution"];
    let archive = RegisteredArchive::read(execution)?;
    let research_raw = archive.frozen(&execution["plan_ref"])?;
    let workload_raw = archive.frozen(&execution["workload_ref"])?;
    let result_raw = archive.frozen(&execution["result_ref"])?;
    let request_raw = archive.frozen(&execution["request_ref"])?;
    let review = archive.frozen(&execution["economic_review_ref"])?;
    let research = wire::parse(&research_raw)?;
    let workload = wire::parse(&workload_raw)?;
    let result = wire::parse(&result_raw)?;
    let request_bundle = wire::parse(&request_raw)?;
    let request = &request_bundle["request"];
    let providers = request_bundle["providers"].as_object().filter(|p| !p.is_empty()).ok_or_else(bad)?;
    let inputs = &research["evaluation_inputs"];
    let roles = inputs["roles"].as_array().ok_or_else(bad)?;
    let role_set = roles.iter().map(|v| v.as_str().ok_or_else(bad)).collect::<Result<std::collections::BTreeSet<_>>>()?;
    let provider_set = providers.keys().map(String::as_str).collect::<std::collections::BTreeSet<_>>();
    check_requested_base(request,providers)?;
    let sessions = research["delivery_contract"]["sessions"].as_array().filter(|s| s.len() >= 2).ok_or_else(bad)?;
    let window = json!({"start":sessions.first().unwrap(), "end":sessions.last().unwrap()});
    if role_set.len() != roles.len() || role_set != provider_set
        || inputs["providers"].as_object().is_none_or(|p| p.len() != providers.len())
        || providers.iter().any(|(role, provider)| wire::hash(provider).ok().as_deref()
            != inputs["providers"][role].as_str())
        || wire::hash(&request["mandate"])? != wire::text(inputs, "mandate_sha256")
        || request["mandate"]["target"] != research["delivery_contract"]["base_role"]
        || request["lane"] != research["lane"] || request["window"] != window
        || request["execution"]["initial_cash"].as_f64() != research["initial_cash"].as_f64() { return Err(bad()); }
    let packet_ref = &providers.get("candidate").ok_or_else(bad)?["config"]["packet_ref"];
    if providers.iter().any(|(role, provider)| {
        let config = &provider["config"];
        let native_role = if role == "deployed" { "base" } else { role.as_str() };
        config["cohort"] != execution["cohort"] || config["role"] != native_role
            || config["packet_ref"]["sha256"] != packet_ref["sha256"]
            || config["packet_ref"]["bytes"] != packet_ref["bytes"]
    }) { return Err(bad()); }
    let packet = archive.frozen(packet_ref)?;
    let packet_value = wire::parse(&packet)?;
    let cohort = wire::text(execution, "cohort");
    let references = &packet_value["cohorts"][cohort]["references"];
    let sources = json!({"packet":packet_ref,"quotes":references["quotes"],
        "events":references["events"],"runtime":references["runtime"]});
    let mut scope = trend_replay::matrix::from_contract(plan, &packet, &workload_raw, &research_raw)?;
    let mut located = serde_json::Map::new();
    for name in ["quotes","events","runtime"] { located.insert(name.to_owned(),archive.source_location(&references[name])?); }
    scope.source_locations(&Value::Object(located))?;
    let campaign = wire::hash(&research)?;
    let item = wire::text(&workload, "item_id");
    let comparison = format!("campaign:{campaign}:{item}");
    if item.is_empty() || workload["plan_id"] != campaign || result["plan_id"] != campaign
        || result["status"] != "completed" || result["item_id"] != item
        || result["delivery_comparison_id"] != comparison || execution["comparison_id"] != comparison
        || workload["base_equivalences"] != result["base_equivalences"] { return Err(bad()); }
    check_base_equivalences(&research, &workload)?;
    for (planned, actual) in [("native_accounts", "accounts"), ("base_accounts", "base_accounts")] {
        let planned = workload[planned].as_object().ok_or_else(bad)?;
        let actual = result[actual].as_object().filter(|a| a.len() == planned.len()).ok_or_else(bad)?;
        for (name, expected) in planned {
            let account = actual.get(name).ok_or_else(bad)?;
            let id = wire::text(expected, "account_id");
            if !wire::digest(id) || wire::hash(&expected["identity"])? != id
                || account["account_id"] != id || account["identity"] != expected["identity"]
                || account["audit"]["status"] != "passed" || !wire::digest(wire::text(account, "manifest_sha256")) {
                return Err(bad());
            }
        }
    }
    scope.original_review(&review)?;
    trend_base_verify::qualification(scope.physical_accounts())?;
    scope.verified_source()?;
    Ok(RegisteredInputs { scope, review, result, sources })
}

pub(crate) fn registered_binding(plan: &Value) -> Result<Value> {
    let execution = &plan["execution"];
    Ok(json!({"schema":"qr-trend62-registered-campaign-v1","plan_sha256":wire::hash(plan)?,
        "comparison_id":execution["comparison_id"],"cohort":execution["cohort"],
        "campaign_sha256":execution["plan_ref"]["sha256"],"workload_sha256":execution["workload_ref"]["sha256"],
        "result_sha256":execution["result_ref"]["sha256"],"request_sha256":execution["request_ref"]["sha256"],
        "review_sha256":execution["economic_review_ref"]["sha256"]}))
}

pub(crate) fn registered_origin(plan: &Value) -> Result<Value> {
    let _ = prepare_registered(plan)?;
    registered_binding(plan)
}

pub(crate) fn replay_registered(plan: &Value, origin: &Value, output: &Path) -> Result<Value> {
    if *origin != registered_binding(plan)? { return Err(bad()); }
    let inputs = prepare_registered(plan)?;
    replay(&inputs.scope, plan, output)
}

pub(crate) fn audit_registered(packet: &Value, source: &Path, destination: &Path) -> Result<(Value, Value)> {
    let plan = &packet["plan"];
    let origin = registered_binding(plan)?;
    if packet["origin"] != origin { return Err(bad()); }
    let input = prepare_registered(plan)?;
    let scope = &input.scope;
    let receipt = &packet["replay_receipt"];
    let files = &packet["replay_files"];
    checked_receipt(plan, scope, receipt, files)?;
    let archive = RegisteredArchive::read(&plan["execution"])?;
    let verified = trend_base_verify::audit_registered(scope, &input.review, |job| {
        let name = format!("{}:{}", job.role, job.scenario);
        archive.book(scope, &input.result["accounts"][name.as_str()])
    }, |index, name| load_output(scope, source, files, index, name))?;
    let mut audited = audited_report(plan, scope, receipt, files, &input.sources, verified, input.result)?;
    audited.0["registered_campaign"] = origin;
    worker_trend62_package::package(plan, &audited, source, files, destination)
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

fn load_output(
    scope: &trend_replay::matrix::MatrixPlan, output: &Path, files: &Value, index: usize, name: &str,
) -> Result<Vec<u8>> {
    if index >= scope.physical_accounts().len() || !table_member(scope, name) { return Err(bad()); }
    let relative = format!("account-{index:02}/{name}");
    let reference = &files[relative.as_str()];
    let raw = fs::read(output.join(&relative)).map_err(|_| bad())?;
    if reference["sha256"] != wire::sha256(&raw) || reference["bytes"].as_u64() != Some(raw.len() as u64) {
        return Err(Error::bad("verified_evidence_changed"));
    }
    Ok(raw)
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
    let x = &new_plan["execution"];
    let verified = trend_base_verify::audit_contract(scope, &input.original_plan, &input.review,
        &origin["envelope"], &input.original_install, wire::text(x, "original_run_id"),
        wire::text(x, "original_artifact_sha256"), read_original,
        |index, name| load_output(scope, output, files, index, name))?;
    let mut report = audited_report(new_plan, scope, receipt, files, &x["source_refs"], verified, input.original_result)?;
    report.0["original_attestation"] = origin["envelope"].clone();
    report.0["original_installation_ref"] = x["original_installation_ref"].clone();
    Ok(report)
}

fn audited_report(
    new_plan: &Value, scope: &trend_replay::matrix::MatrixPlan, receipt: &Value, files: &Value,
    sources: &Value, verified: Value, historical_result: Value,
) -> Result<AuditedReplay> {
    if verified["status"] != "passed" { return Err(Error::bad("trend62_independent_audit_failed")); }
    let reports = verified["accounts"].as_array().filter(|a| a.len() == scope.physical_accounts().len()).ok_or_else(bad)?;
    let originals = historical_result["accounts"].as_object().filter(|a| a.len() == scope.physical_accounts().len()).ok_or_else(bad)?;
    let bases = historical_result["base_accounts"].as_object().filter(|a| a.len() == scope.logical_accounts().len() - scope.physical_accounts().len()).ok_or_else(bad)?;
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
            "execution_sha256":wire::hash(&new_plan["execution"])?, "sources":sources,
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
    let signal_limitation = if supports_registered(new_plan) {
        "Strategy targets and decisions match the registered historical accounts."
    } else {
        "strategy signals and decision records match the signed historical replay; independent strategy implementation was not audited"
    };
    Ok(AuditedReplay(json!({"audit_version":"trend62_historical_diagnostic_v1", "accounts":accounts,
        "replay_receipt_sha256":wire::hash(receipt)?, "required_tables":scope.tables(),
        "physical_slots":scope.physical_accounts().iter().map(|job| json!([job.role, job.scenario])).collect::<Vec<_>>(),
        "historical_comparison":verified, "historical_result":historical_result,
        "evaluation":{"cohorts":evaluation["cohorts"],"comparisons":evaluation["comparisons"],
            "original_review_sha256":evaluation["original_review_sha256"],
            "qualification":verified["historical_qualification"], "stress_reference":evaluation["stress_reference"],
            "limitations":[signal_limitation,
                "historical opening execution used full-session bars", "point-in-time first-release and live opening tradability remain uncertified"],
            "delivery_compatibility":{"status":"unavailable", "reason":"audited tables await delivery packaging"}}})))
}

#[cfg(test)]
mod registered_tests {
    use super::*;

    #[test]
    fn verifies_base_alias_and_accepts_missing_equivalence() {
        let provider = json!({"function":"prepare_frozen_base"});
        let research = json!({"delivery_contract":{"base_provider":provider}});
        let native = json!({"account_id":"deployed","identity":{"cost":1,"computation_files":{"provider":"native"}}});
        let mut workload = json!({"native_accounts":{"deployed:normal":native},
            "base_accounts":{"base:candidate:normal":native,"base:candidate:delay":{"account_id":"independent"}},
            "base_equivalences":{"base:candidate:normal":{"native_role":"deployed:normal",
                "prepared_identity":{"cost":1,"computation_files":{"provider":wire::hash(&provider).unwrap()}}},
                "base:candidate:delay":null}});
        assert!(check_base_equivalences(&research, &workload).is_ok());
        workload["base_accounts"]["base:candidate:normal"]["account_id"] = json!("different");
        assert!(check_base_equivalences(&research, &workload).is_err());
        workload["base_accounts"]["base:candidate:normal"] = native;
        workload["base_equivalences"]["base:candidate:normal"]["prepared_identity"]["computation_files"]["provider"] = json!("different");
        assert!(check_base_equivalences(&research, &workload).is_err());
    }

    #[test]
    fn registered_identity_binds_trial_revision_and_cost_policy() {
        let plan = json!({"trial_id":"trial","task_id":"task","plan_revision":"a".repeat(64),
            "execution":{"comparison_id":"trial","run_id":"task","plan_ref":{"sha256":"a".repeat(64)}}});
        assert!(registered_identity(&plan).is_ok());
        let mut wrong = plan.clone(); wrong["trial_id"] = json!("other");
        assert!(registered_identity(&wrong).is_err());
        wrong = plan.clone(); wrong["task_id"] = json!("other");
        assert!(registered_identity(&wrong).is_err());
        wrong = plan.clone(); wrong["plan_revision"] = json!("b".repeat(64));
        assert!(registered_identity(&wrong).is_err());
        wrong = plan.clone(); wrong["execution"]["cost_policy"] = json!({"slippage_bps":50});
        assert!(registered_identity(&wrong).is_err());
    }

    #[test]
    fn registered_base_provider_requires_a_matching_requested_role() {
        let request = json!({"mandate":{"target":"deployed","benchmarks":{"deployed":{"provider":"frozen"}}}});
        let mut providers = json!({"deployed":{"provider":"frozen"}}).as_object().unwrap().clone();
        assert!(check_requested_base(&request,&providers).is_ok());
        providers.remove("deployed");
        assert!(check_requested_base(&request,&providers).is_err());
        providers.insert("deployed".into(),json!({"provider":"other"}));
        assert!(check_requested_base(&request,&providers).is_err());
    }

    #[test]
    fn registered_source_reads_its_digest_bound_catalog_location() {
        let root = crate::worker_fixture::create("trend-source-location");
        let digest = wire::sha256(b"source");
        let object = root.join(&digest[..2]).join(&digest[2..4]).join(&digest);
        fs::create_dir_all(object.parent().unwrap()).unwrap();
        fs::write(&object,b"source").unwrap();
        let archive = RegisteredArchive { workspace:root.clone(),account_root:root.clone(),
            catalog:json!({"object_root":root,"objects":{(digest.clone()):{"path":object,"bytes":6}}}) };
        let reference = json!({"path":root.join("missing"),"sha256":digest,"bytes":6});
        let located = archive.source_location(&reference).unwrap();
        assert_eq!(Path::new(wire::text(&located,"path")),object.canonicalize().unwrap());
        let mut changed = reference.clone(); changed["bytes"] = json!(7);
        assert!(archive.source_location(&changed).is_err());
        changed = reference.clone(); changed["sha256"] = json!("f".repeat(64));
        assert_eq!(archive.source_location(&changed).unwrap_err().code,"trend_frozen_source_missing");
        changed["path"] = json!(root.join("unavailable").join("source"));
        assert_eq!(archive.source_location(&changed).unwrap_err().code,"trend_frozen_source_unavailable");
        crate::worker_fixture::cleanup(&root,"trend-source-location");
    }

    #[test]
    #[ignore = "requires a registered historical plan and its frozen inputs; no account is funded"]
    fn prepares_registered_campaign_without_a_prior_service_run() {
        let path = std::env::var_os("QR_TREND_REGISTERED_PLAN").expect("registered plan required");
        let mut plan = wire::parse(&fs::read(path).unwrap()).unwrap();
        // The new service binds its own build while retaining the frozen contract.
        plan["build_sha256"] = json!("a".repeat(64));
        let input = prepare_registered(&plan).unwrap();
        assert_eq!(input.scope.logical_accounts().len(), plan["accounts"].as_array().unwrap().len());
        assert!(!input.scope.physical_accounts().is_empty());
        assert_eq!(input.result["delivery_comparison_id"], plan["execution"]["comparison_id"]);
        assert!(input.scope.original_review(&input.review).is_ok());
        plan["definition_sha256"] = json!("b".repeat(64));
        assert!(prepare_registered(&plan).is_err());
    }

    #[test]
    #[ignore = "copies retained Rust Parquet into an isolated stage; no account is funded"]
    fn audits_and_packages_registered_books_without_a_prior_service_signature() {
        use std::collections::BTreeMap;
        let path = |name| PathBuf::from(std::env::var_os(name).expect(name));
        let plan = wire::parse(&fs::read(path("QR_TREND_REGISTERED_PLAN")).unwrap()).unwrap();
        let retained = path("QR_TREND_REGISTERED_BOOKS");
        let root = path("QR_TREND_REGISTERED_TEST_ROOT");
        fs::create_dir(&root).unwrap();
        let source = root.join("input");
        let destination = root.join("delivery");
        fs::create_dir(&source).unwrap();
        fs::create_dir(&destination).unwrap();
        let input = prepare_registered(&plan).unwrap();
        let mut original_ids = BTreeMap::new();
        for entry in fs::read_dir(retained.join("accounts")).unwrap() {
            let dir = entry.unwrap().path();
            for member in fs::read_dir(&dir).unwrap() {
                let name = member.unwrap().file_name();
                let name = name.to_str().unwrap();
                if let Some(id) = name.strip_prefix("verification-").and_then(|n| n.strip_suffix(".json")) {
                    assert!(original_ids.insert(id.to_owned(), dir.clone()).is_none());
                }
            }
        }
        let scope = &input.scope;
        let mut accounts = Vec::new();
        for (index, job) in scope.physical_accounts().iter().enumerate() {
            let dir = source.join(format!("account-{index:02}"));
            fs::create_dir(&dir).unwrap();
            let old = &original_ids[&job.original_account_id];
            let mut tables = serde_json::Map::new();
            for table in scope.tables() {
                let name = format!("{table}.parquet");
                let raw = fs::read(old.join(&name)).unwrap();
                tables.insert(name.clone(), create(&dir.join(name), &raw).unwrap());
            }
            accounts.push(json!({"index":index,"role":job.role,"scenario":job.scenario,"tables":tables}));
        }
        let logical: Vec<_> = scope.logical_accounts().iter().map(|a|
            json!({"role":a.role,"scenario":a.scenario,"physical":a.physical})).collect();
        let receipt = json!({"schema":"qr-trend62-rust-replay-v1","plan_sha256":wire::hash(&plan).unwrap(),
            "execution_sha256":wire::hash(&plan["execution"]).unwrap(),"cohort":scope.cohort(),
            "accounts":accounts,"logical_accounts":logical,"work":{}});
        create(&source.join("receipt.json"), wire::canonical(&receipt).unwrap().as_bytes()).unwrap();
        let files = crate::worker::evidence_files(&source).unwrap();
        let packet = json!({"plan":plan,"origin":registered_binding(&plan).unwrap(),
            "replay_receipt":receipt,"replay_files":files});
        let mut foreign = packet.clone();
        foreign["origin"]["result_sha256"] = json!("0".repeat(64));
        assert!(audit_registered(&foreign, &source, &destination).is_err());
        let mut mismatched = input.result["accounts"].as_object().unwrap().values();
        let mut row = mismatched.next().unwrap().clone();
        row["manifest_sha256"] = mismatched.next().unwrap()["manifest_sha256"].clone();
        assert!(RegisteredArchive::read(&plan["execution"]).unwrap().book(scope, &row).is_err());
        let (report, inventory) = audit_registered(&packet, &source, &destination).unwrap();
        worker_trend62_package::check_delivery(&plan, &report, &inventory).unwrap();
        create(&root.join("report.json"), wire::canonical(&report).unwrap().as_bytes()).unwrap();
        create(&root.join("inventory.json"), wire::canonical(&inventory).unwrap().as_bytes()).unwrap();
        assert_eq!(inventory.as_object().unwrap().len(), scope.physical_accounts().len() * (scope.tables().len() + 2));
        let mut altered = report.clone();
        altered["registered_campaign"]["workload_sha256"] = json!("0".repeat(64));
        assert!(worker_trend62_package::check_delivery(&plan, &altered, &inventory).is_err());
        println!("{}", report["evaluation"]["delivery_compatibility"]);
    }
}
