//! Pure derivation of the narrow, operator-approved dividend study plans.
//!
//! Publication and CAS registration must succeed before these plans can be
//! exposed to clients.  This module never changes the market, account matrix,
//! or source bytes inherited from the approved template.
use crate::{dividend_definition::{self, RULES}, error::{Error, Result}, plan, wire};
use serde_json::{json, Map, Value};
use std::{collections::BTreeSet, fs, io::{ErrorKind, Write}, path::{Path, PathBuf}, sync::Arc};

const LANE: &str = "a_share_dividend_income";
const RUNNER: &str = "dividend_core_satellite";
const FIRST_STUDY: &str = "dividend-income-core-satellite-20261201";
const V1: &str = "qr-dividend-core-satellite-v1";
// The same checked-in source contract used by the Python release is embedded
// in the Rust binary.  The old definition is independently bound to its plan.
const SOURCES: &str = include_str!("../../../src/quant_research_backtest_service/dividend_core_satellite_sources.json");
const SOURCE_FILES: [&str; 8] = [
    "input/510880-warmup.parquet", "input/calendar.parquet", "input/etf_master.parquet",
    "input/quotes_verified/510880.SH.parquet", "input/quotes_verified/515180.SH.parquet",
    "input/suspensions.parquet", "prepared/fund-notices.json", "prepared/issues.json",
];

pub struct Prepared {
    pub document: Value,
    pub response: Value,
}

/// The service uses its existing, isolated content-addressed archive.  Keeping
/// this boundary explicit also lets fixture tests exercise publication races
/// without connecting to a live service or weakening archive verification.
pub trait InputArchive: Send + Sync {
    fn read(&self, reference: &Value) -> Result<Vec<u8>>;
    fn put_bytes(&self, bytes: &[u8]) -> Result<Value>;
}

pub struct Service {
    root: PathBuf,
    archive: Arc<dyn InputArchive>,
    allowed: BTreeSet<String>,
    template: Value,
    template_sha: String,
    old_raw: Vec<u8>,
    build: String,
}

fn unsafe_entry(meta: &fs::Metadata) -> bool {
    if meta.file_type().is_symlink() { return true; }
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        if meta.file_attributes() & 0x400 != 0 { return true; }
    }
    false
}

fn checked_directory(path: &Path) -> Result<PathBuf> {
    if !path.is_absolute() || !fs::symlink_metadata(path)
        .is_ok_and(|m| m.is_dir() && !unsafe_entry(&m)) {
        return Err(Error::new("unsafe_plan_directory", 503));
    }
    path.canonicalize().map_err(|_| Error::new("unsafe_plan_directory", 503))
}

fn checked_study(path: &Path, directory: &Path) -> Result<Option<Value>> {
    let metadata = match fs::symlink_metadata(path) {
        Ok(value) => value,
        Err(error) if error.kind() == ErrorKind::NotFound => return Ok(None),
        Err(_) => return Err(Error::new("unsafe_dividend_study_file", 503)),
    };
    if !metadata.is_file() || unsafe_entry(&metadata)
        || path.canonicalize().ok().and_then(|p| p.parent().map(Path::to_path_buf)).as_deref() != Some(directory) {
        return Err(Error::new("unsafe_dividend_study_file", 503));
    }
    let bytes = fs::read(path).map_err(|_| Error::new("unsafe_dividend_study_file", 503))?;
    Ok(Some(wire::parse(&bytes)?))
}

impl Service {
    pub fn new(settings: &Value, registry: &plan::Registry, archive: Arc<dyn InputArchive>, build: &str) -> Result<Self> {
        let bad = || Error::bad("invalid_dividend_prepare_settings");
        let config = &settings["dividend_prepare"];
        if !wire::fields(config, &["trial_id", "definition_sha256", "plan_sha256", "principals"])
            || settings["environment"] != "engineering"
            || !wire::engineering_prefix(wire::text(settings, "store_prefix"))
            || !wire::token(wire::text(config, "trial_id"))
            || !wire::digest(wire::text(config, "definition_sha256"))
            || !wire::digest(wire::text(config, "plan_sha256")) {
            return Err(bad());
        }
        let tokens = settings["tokens"].as_object().ok_or_else(bad)?;
        let principals = config["principals"].as_array().filter(|v| !v.is_empty()).ok_or_else(bad)?;
        let mut allowed = BTreeSet::new();
        for value in principals {
            let name = value.as_str().filter(|s| wire::token(s) && tokens.contains_key(*s)).ok_or_else(bad)?;
            if !allowed.insert(name.to_owned()) { return Err(bad()); }
        }
        let first = principals[0].as_str().unwrap();
        let template = registry.get(wire::text(config, "trial_id"), wire::text(config, "definition_sha256"), first)?;
        if !allowed.iter().all(|p| template["principals"].as_array().unwrap().iter().any(|v| v == p)) {
            return Err(Error::new("dividend_prepare_template_differs", 503));
        }
        let old_raw = archive.read(&template["execution"]["definition_ref"])?;
        let template_sha = wire::text(config, "plan_sha256").to_owned();
        check_template(&template, &template_sha, &old_raw, build)?;
        let root = checked_directory(Path::new(wire::text(settings, "plan_dir")))?;
        Ok(Self { root, archive, allowed, template, template_sha, old_raw, build:build.to_owned() })
    }

    pub fn prepare(&self, raw: &[u8], principal: &str) -> Result<Value> {
        if !self.allowed.contains(principal) { return Err(Error::new("run_not_available", 404)); }
        let prepared = prepare(&self.template, &self.template_sha, &self.old_raw, raw, &self.build)?;
        let study = wire::text(&prepared.document, "study_id");
        let directory = self.root.join("prepared-dividend");
        match fs::create_dir(&directory) {
            Ok(()) => (),
            Err(error) if error.kind() == ErrorKind::AlreadyExists => (),
            Err(_) => return Err(Error::new("unsafe_dividend_study_file", 503)),
        }
        let resolved = checked_directory(&directory).map_err(|_| Error::new("unsafe_dividend_study_file", 503))?;
        if resolved.parent() != Some(self.root.as_path()) { return Err(Error::new("unsafe_dividend_study_file", 503)); }
        let path = resolved.join(format!("{}.json", wire::sha256(study.as_bytes())));
        let data = wire::canonical(&prepared.document)?.into_bytes();
        if let Some(existing) = checked_study(&path, &resolved)? {
            if wire::canonical(&existing)?.as_bytes() != data {
                return Err(Error::new("dividend_study_conflict", 409));
            }
            if self.archive.read(&existing["definition_ref"])? != raw {
                return Err(Error::new("dividend_definition_readback_differs", 503));
            }
            return Ok(prepared.response);
        }
        for entry in fs::read_dir(&self.root).map_err(|_| Error::unavailable())? {
            let entry = entry.map_err(|_| Error::unavailable())?;
            let path = entry.path();
            if path.extension().and_then(|x| x.to_str()) != Some("json") { continue; }
            let metadata = fs::symlink_metadata(&path).map_err(|_| Error::unavailable())?;
            if !metadata.is_file() || unsafe_entry(&metadata)
                || path.canonicalize().ok().and_then(|p| p.parent().map(Path::to_path_buf)).as_deref() != Some(self.root.as_path()) {
                return Err(Error::new("unsafe_plan_file", 503));
            }
            let static_plan = wire::parse(&fs::read(path).map_err(|_| Error::unavailable())?)?;
            if wire::text(&static_plan, "task_id") == study {
                return Err(Error::new("dividend_study_conflict", 409));
            }
        }
        if self.archive.put_bytes(raw)? != prepared.document["definition_ref"] {
            return Err(Error::new("dividend_definition_readback_differs", 503));
        }
        let temporary = resolved.join(format!(".{}.tmp", uuid::Uuid::new_v4().simple()));
        let result = (|| -> Result<()> {
            let mut file = fs::OpenOptions::new().write(true).create_new(true).open(&temporary)
                .map_err(|_| Error::unavailable())?;
            file.write_all(&data).map_err(|_| Error::unavailable())?;
            file.sync_all().map_err(|_| Error::unavailable())?;
            drop(file);
            match fs::hard_link(&temporary, &path) {
                Ok(()) => Ok(()),
                Err(error) if error.kind() == ErrorKind::AlreadyExists => {
                    let observed = checked_study(&path, &resolved)?.ok_or_else(Error::unavailable)?;
                    if wire::canonical(&observed)?.as_bytes() == data { Ok(()) }
                    else { Err(Error::new("dividend_study_conflict", 409)) }
                }
                Err(_) => Err(Error::unavailable()),
            }
        })();
        let cleanup = fs::remove_file(&temporary);
        result?;
        cleanup.map_err(|_| Error::unavailable())?;
        if checked_study(&path, &resolved)?.as_ref() != Some(&prepared.document)
            || self.archive.read(&prepared.document["definition_ref"])? != raw {
            return Err(Error::new("dividend_study_readback_differs", 503));
        }
        Ok(prepared.response)
    }
}

fn fixed_profile() -> Value {
    let mut cohorts = Map::new();
    cohorts.insert("continuous".into(), json!(["2020-01-01", "2026-11-30"]));
    for year in 2020..=2026 {
        let end = if year == 2026 { "2026-11-30".to_owned() } else { format!("{year}-12-31") };
        cohorts.insert(format!("cash_start_{year}"), json!([format!("{year}-01-01"), end]));
    }
    json!({"lane":LANE,"market_history_start":"2019-11-01","core_etf":"510880.SH",
           "alternate_etf":"515180.SH","cohorts":cohorts,
           "scenarios":{"normal":[1000000,1,1],"high_cost":[1000000,2,1],
                        "delayed":[1000000,1,2],"capital_500k":[500000,1,1]}})
}

fn fixed_matrix(profile: &Value) -> Value {
    let mut accounts = Vec::new();
    for cohort in profile["cohorts"].as_object().unwrap().keys() {
        for scenario in profile["scenarios"].as_object().unwrap().keys() {
            for role in ["candidate", "base", "control"] {
                accounts.push(json!({"role":role,"cohort":cohort,"scenario":scenario}));
            }
        }
    }
    Value::Array(accounts)
}

fn variant(raw: &[u8]) -> Result<Value> {
    if raw.is_empty() || raw.len() > 8192 {
        return Err(Error::bad("invalid_dividend_definition_size"));
    }
    let value = wire::parse(raw)?;
    dividend_definition::validate_variant(&value).map_err(Error::bad)?;
    Ok(value)
}

fn valid_sources(sources: &Value) -> bool {
    sources.as_object().is_some_and(|map| map.len() == SOURCE_FILES.len()
        && SOURCE_FILES.iter().all(|name| map.get(*name).and_then(Value::as_str).is_some_and(wire::digest)))
}

// Python compares the frozen profile as dicts, where equal integer and float
// values (and bools) compare equal. Preserve that rule without changing the
// definition's original bytes or their SHA.
fn python_equal(a: &Value, b: &Value) -> bool {
    fn number(value: &Value) -> Option<f64> {
        match value {
            Value::Number(n) => n.as_f64(),
            Value::Bool(v) => Some(if *v { 1.0 } else { 0.0 }),
            _ => None,
        }
    }
    match (a, b) {
        (Value::Array(a), Value::Array(b)) => a.len() == b.len()
            && a.iter().zip(b).all(|(a, b)| python_equal(a, b)),
        (Value::Object(a), Value::Object(b)) => a.len() == b.len()
            && a.iter().all(|(key, a)| b.get(key).is_some_and(|b| python_equal(a, b))),
        _ => match (number(a), number(b)) {
            (Some(a), Some(b)) => a == b,
            _ => a == b,
        },
    }
}

/// Derive plans only after the original definition bytes and operator template
/// have been read and authenticated against the selected installation.
fn check_template(template: &Value, template_sha: &str, old_raw: &[u8], build: &str) -> Result<()> {
    plan::check_plan(template)?;
    let invalid_template = || Error::new("dividend_prepare_template_differs", 503);
    let execution = &template["execution"];
    if !wire::digest(template_sha) || wire::hash(template)? != template_sha
        || template["runner"] != RUNNER || template["lane"] != LANE
        || template["task_id"] != FIRST_STUDY || template["build_sha256"] != build
        || !wire::fields(execution, &["definition_ref", "candidate", "sources"]) {
        return Err(invalid_template());
    }
    let reference = &execution["definition_ref"];
    if old_raw.is_empty() || !wire::fields(reference, &["sha256", "bytes"])
        || reference["sha256"] != wire::sha256(old_raw)
        || reference["bytes"].as_u64() != Some(old_raw.len() as u64) {
        return Err(invalid_template());
    }
    let old = wire::parse(old_raw)?;
    let profile = fixed_profile();
    let sources = wire::parse(SOURCES.as_bytes())?;
    let candidates: Map<String, Value> = RULES.iter().enumerate().map(|(i, (rule, control))|
        (format!("DCS{:02}", i + 1), json!([rule, control]))).collect();
    let mut expected = profile.as_object().unwrap().clone();
    expected.extend([(String::from("schema"), json!(V1)), (String::from("study_id"), json!(FIRST_STUDY)),
        (String::from("core_weight"), json!("0.70")), (String::from("source_sha256"), sources.clone()),
        (String::from("candidates"), Value::Object(candidates))]);
    let candidate = wire::text(execution, "candidate");
    let expected_identity = wire::hash(&json!({"definition_sha256":reference["sha256"],"candidate":candidate}))?;
    let source_refs = execution["sources"].as_object().ok_or_else(invalid_template)?;
    if !valid_sources(&sources) || !python_equal(&old, &Value::Object(expected))
        || !old["candidates"].as_object().is_some_and(|c| c.contains_key(candidate))
        || template["trial_id"] != format!("{FIRST_STUDY}:{candidate}")
        || template["definition_sha256"] != expected_identity || template["plan_revision"] != wire::hash(execution)?
        || template["accounts"] != fixed_matrix(&profile)
        || source_refs.len() != sources.as_object().unwrap().len()
        || source_refs.iter().any(|(name, reference)| !wire::fields(reference, &["sha256", "bytes"])
            || !wire::digest(wire::text(reference, "sha256")) || sources.get(name).is_none()
            || reference["sha256"] != sources[name] || !reference["bytes"].as_u64().is_some_and(|n| n > 0)) {
        return Err(invalid_template());
    }
    Ok(())
}

#[cfg(test)]
mod contract_tests {
    use super::*;

    #[test]
    fn source_manifest_requires_the_full_independent_file_set() {
        let mut sources = wire::parse(SOURCES.as_bytes()).unwrap();
        assert!(valid_sources(&sources));
        sources.as_object_mut().unwrap().remove("input/calendar.parquet");
        assert!(!valid_sources(&sources));
        sources["input/other.parquet"] = json!("a".repeat(64));
        assert!(!valid_sources(&sources));
    }
}

pub fn prepare(template: &Value, template_sha: &str, old_raw: &[u8], raw: &[u8], build: &str) -> Result<Prepared> {
    check_template(template, template_sha, old_raw, build)?;
    let execution = &template["execution"];
    let definition = variant(raw)?;
    let study = wire::text(&definition, "study_id");
    let reference = json!({"sha256":wire::sha256(raw),"bytes":raw.len()});
    let mut plans = Vec::new();
    let mut summaries = Vec::new();
    for candidate in definition["candidates"].as_object().unwrap().keys() {
        let execution = json!({"definition_ref":reference,"candidate":candidate,
            "sources":execution["sources"],"template_plan_sha256":template_sha});
        let item = json!({"schema":"qr-backtest-plan-v1","trial_id":format!("{study}:{candidate}"),
            "task_id":study,"lane":LANE,"definition_sha256":wire::hash(&json!({
                "definition_sha256":reference["sha256"],"candidate":candidate}))?,
            "plan_revision":wire::hash(&execution)?,"build_sha256":build,"principals":template["principals"],
            "runner":RUNNER,"execution":execution,"accounts":template["accounts"],"disclosure":template["disclosure"]});
        plan::check_plan(&item)?;
        summaries.push(json!({"trial_id":item["trial_id"],"definition_sha256":item["definition_sha256"],
            "plan_revision":item["plan_revision"],"plan_sha256":wire::hash(&item)?,
            "accounts":item["accounts"].as_array().unwrap().len()}));
        plans.push(item);
    }
    Ok(Prepared { document:json!({"study_id":study,"definition_ref":reference,"plans":plans}),
        response:json!({"study_id":study,"definition_ref":reference,"template_plan_sha256":template_sha,"plans":summaries}) })
}
