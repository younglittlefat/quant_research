//! Approved plans are supplied by the operator, never by the HTTP caller.
use crate::{
    error::{Error, Result},
    wire,
};
use serde_json::Value;
use std::{
    collections::{BTreeMap, BTreeSet},
    fs, io,
    path::{Path, PathBuf},
};

pub const RUNNERS: &[&str] = &[
    "historical",
    "listed_cash",
    "listed_cash_native",
    "aer_reconstruction",
    "t43_reconstruction",
    "fire53_reconstruction",
    "fire_reserve_reconstruction",
    "fire_historical_cost",
    "trend_historical_cost",
    "trend_historical_native_cost",
    "trend_recent_reconstruction",
    "dividend_core_satellite",
    "dividend_first_round",
    "dividend_search",
    "trend_round",
    "trend_stock_round_v1",
];

pub type Roles = BTreeSet<(String, String, String)>;

// Windows junctions may report themselves as directories rather than
// symlinks. Never follow them when reading operator-controlled plans.
fn is_link_or_reparse(metadata: &fs::Metadata) -> bool {
    if metadata.file_type().is_symlink() { return true; }
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        if metadata.file_attributes() & 0x400 != 0 { return true; }
    }
    false
}

pub fn account_matrix(value: &Value, bare: bool) -> Result<Roles> {
    let keys = ["role", "cohort", "scenario"];
    let items = value
        .as_array()
        .filter(|a| !a.is_empty())
        .ok_or_else(|| Error::bad("missing_account_matrix"))?;
    let mut roles = BTreeSet::new();
    for item in items {
        if bare && !wire::fields(item, &keys) {
            return Err(Error::bad("invalid_plan_account_fields"));
        }
        let [r, c, s] = keys.map(|k| wire::text(item, k));
        if ![r, c, s].into_iter().all(wire::token) {
            return Err(Error::bad("invalid_account_identity"));
        }
        if !roles.insert((r.into(), c.into(), s.into())) {
            return Err(Error::bad("duplicate_account_identity"));
        }
    }
    Ok(roles)
}

pub fn check_plan(plan: &Value) -> Result<()> {
    if !wire::fields(
        plan,
        &[
            "schema",
            "trial_id",
            "task_id",
            "lane",
            "definition_sha256",
            "plan_revision",
            "build_sha256",
            "principals",
            "runner",
            "execution",
            "accounts",
            "disclosure",
        ],
    ) {
        return Err(Error::bad("invalid_plan_fields"));
    }
    if wire::text(plan, "schema") != "qr-backtest-plan-v1"
        || !["trial_id", "task_id", "lane", "runner"]
            .iter()
            .all(|k| wire::token(wire::text(plan, k)))
        || !["definition_sha256", "plan_revision", "build_sha256"]
            .iter()
            .all(|k| wire::digest(wire::text(plan, k)))
    {
        return Err(Error::bad("invalid_plan_identity"));
    }
    let mut subjects = BTreeSet::new();
    if !plan["principals"].as_array().is_some_and(|a| {
        !a.is_empty()
            && a.iter().all(|s| {
                s.as_str()
                    .is_some_and(|s| wire::token(s) && subjects.insert(s))
            })
    }) {
        return Err(Error::bad("invalid_plan_principals"));
    }
    if !RUNNERS.contains(&wire::text(plan, "runner"))
        || !plan["execution"].is_object()
        || !matches!(wire::text(plan, "disclosure"), "owner" | "restricted")
    {
        return Err(Error::bad("invalid_plan_policy"));
    }
    account_matrix(&plan["accounts"], true)?;
    Ok(())
}

pub fn plan_filename(trial: &str, definition: &str) -> Result<String> {
    if !wire::token(trial) || !wire::digest(definition) {
        return Err(Error::bad("invalid_plan_identity"));
    }
    Ok(format!(
        "{}.json",
        wire::hash(&serde_json::json!([trial, definition]))?
    ))
}

#[derive(Clone)]
pub struct Registry {
    inline: BTreeMap<String, Value>,
    root: Option<PathBuf>,
}

impl Registry {
    pub(crate) fn plan_directory(&self) -> Option<&Path> { self.root.as_deref() }

    pub fn new(plans: &Value, root: Option<&Path>) -> Result<Self> {
        let mut inline = BTreeMap::new();
        for plan in plans
            .as_array()
            .ok_or_else(|| Error::bad("invalid_plan_registry"))?
        {
            check_plan(plan)?;
            let key = plan_filename(
                wire::text(plan, "trial_id"),
                wire::text(plan, "definition_sha256"),
            )?;
            if inline.insert(key, plan.clone()).is_some() {
                return Err(Error::bad("duplicate_plan"));
            }
        }
        let root = root
            .map(|p| {
                if !p.is_absolute()
                    || !fs::symlink_metadata(p).is_ok_and(|m| m.file_type().is_dir() && !is_link_or_reparse(&m))
                {
                    return Err(Error::bad("unsafe_plan_directory"));
                }
                p.canonicalize()
                    .map_err(|_| Error::bad("unsafe_plan_directory"))
            })
            .transpose()?;
        Ok(Self { inline, root })
    }

    pub fn get(&self, trial: &str, definition: &str, principal: &str) -> Result<Value> {
        let name = plan_filename(trial, definition)?;
        let mut found = self.inline.get(&name).cloned();
        if let Some(root) = &self.root {
            // A vanished registry is an installation failure, not evidence
            // that each individual registered trial has been withdrawn.
            if !fs::symlink_metadata(root).is_ok_and(|m| m.is_dir() && !is_link_or_reparse(&m)) {
                return Err(Error::new("unsafe_plan_directory", 503));
            }
            if let Some(raw) = read_in(root, &name, "unsafe_plan_file")? {
                check_plan(&raw)?;
                if wire::text(&raw, "trial_id") != trial
                    || wire::text(&raw, "definition_sha256") != definition
                {
                    return Err(Error::new("registry_filename_identity_differs", 503));
                }
                add_plan(&mut found, raw)?;
            }
            if let Some((study, _)) = trial
                .rsplit_once(':')
                .filter(|(s, _)| s.starts_with("dividend-income-"))
            {
                let path = root.join("prepared-dividend");
                let filename = format!("{}.json", wire::sha256(study.as_bytes()));
                if let Some(raw) = read_in(&path, &filename, "unsafe_dividend_study_file")? {
                    let plans = study_plans(raw, study)?;
                    if let Some(plan) = plans.inline.get(&name) {
                        add_plan(&mut found, plan.clone())?;
                    }
                }
            }
        }
        match found {
            Some(plan)
                if plan["principals"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .any(|p| p.as_str() == Some(principal)) =>
            {
                Ok(plan)
            }
            _ => Err(Error::new("plan_not_available", 404)),
        }
    }
}

fn add_plan(found: &mut Option<Value>, plan: Value) -> Result<()> {
    if found.is_some() {
        Err(Error::new("shadowed_plan", 503))
    } else {
        *found = Some(plan);
        Ok(())
    }
}

fn read_in(dir: &Path, filename: &str, code: &'static str) -> Result<Option<Value>> {
    let path = dir.join(filename);
    let metadata = match fs::symlink_metadata(&path) {
        Ok(m) => m,
        Err(e) if e.kind() == io::ErrorKind::NotFound => return Ok(None),
        _ => return Err(Error::new(code, 503)),
    };
    if !metadata.file_type().is_file() || is_link_or_reparse(&metadata)
        || !fs::symlink_metadata(dir).is_ok_and(|m| m.file_type().is_dir() && !is_link_or_reparse(&m))
        || !path.canonicalize().ok().is_some_and(|p| {
            dir.canonicalize()
                .ok()
                .is_some_and(|root| p.parent() == Some(root.as_path()))
        })
    {
        return Err(Error::new(code, 503));
    }
    wire::parse(&fs::read(path).map_err(|_| Error::new(code, 503))?).map(Some)
}

fn study_plans(raw: Value, study: &str) -> Result<Registry> {
    if !wire::fields(&raw, &["study_id", "definition_ref", "plans"])
        || wire::text(&raw, "study_id") != study
        || !raw["plans"]
            .as_array()
            .is_some_and(|a| (1..=5).contains(&a.len()))
    {
        return Err(Error::new("invalid_prepared_dividend_study", 503));
    }
    let plans = Registry::new(&raw["plans"], None)?;
    let rf = &raw["definition_ref"];
    if !wire::fields(rf, &["sha256", "bytes"])
        || !wire::digest(wire::text(rf, "sha256"))
        || !rf["bytes"].as_u64().is_some_and(|n| n > 0)
        || !plans.inline.values().all(|p| {
            wire::text(p, "task_id") == study
                && wire::text(p, "runner") == "dividend_core_satellite"
                && wire::text(p, "trial_id").starts_with(&format!("{study}:"))
                && &p["execution"]["definition_ref"] == rf
        })
    {
        return Err(Error::new("prepared_dividend_study_binding_differs", 503));
    }
    Ok(plans)
}

fn documents(directory: &Path) -> Result<Vec<(String, Value)>> {
    match fs::symlink_metadata(directory) {
        Ok(meta) if meta.is_dir() && !is_link_or_reparse(&meta) => (),
        Err(error) if error.kind() == io::ErrorKind::NotFound => return Ok(Vec::new()),
        _ => return Err(Error::new("unsafe_plan_directory", 503)),
    }
    let entries = match fs::read_dir(directory) {
        Ok(entries) => entries,
        Err(error) if error.kind() == io::ErrorKind::NotFound => return Ok(Vec::new()),
        Err(_) => return Err(Error::unavailable()),
    };
    let mut rows = Vec::new();
    for entry in entries {
        let entry = entry.map_err(|_| Error::unavailable())?;
        let name = entry.file_name();
        let Some(name) = name.to_str().filter(|name| name.ends_with(".json")) else {
            continue;
        };
        let plan = read_in(directory, name, "unsafe_plan_file")?.ok_or_else(Error::unavailable)?;
        rows.push((name.to_owned(), plan));
    }
    Ok(rows)
}

pub fn list_release(release: &Path, filters: &[&str], route_available: impl Fn(&Value) -> bool) -> Result<Value> {
    let mut filters = filters.chunks_exact(2);
    if !filters.remainder().is_empty() {
        return Err(Error::bad("invalid_arguments"));
    }
    let mut args = BTreeMap::new();
    for pair in &mut filters {
        if !matches!(pair[0], "--lane" | "--item" | "--cohort")
            || !wire::token(pair[1])
            || args.insert(pair[0], pair[1]).is_some()
        {
            return Err(Error::bad("invalid_arguments"));
        }
    }
    let release = release
        .canonicalize()
        .map_err(|_| Error::bad("installation_unavailable"))?;
    let install = read_in(&release, "installation.json", "unsafe_installation_file")?
        .ok_or_else(|| Error::bad("installation_unavailable"))?;
    let build = wire::text(&install, "build_sha256");
    if !wire::digest(build) || install["environment"] != "engineering" {
        return Err(Error::bad("invalid_engineering_configuration"));
    }
    let directory = release.join("plans");
    let mut approved = BTreeMap::new();
    for (name, plan) in documents(&directory)? {
        check_plan(&plan)?;
        let key = plan_filename(
            wire::text(&plan, "trial_id"),
            wire::text(&plan, "definition_sha256"),
        )?;
        if name != key {
            return Err(Error::new("registry_filename_identity_differs", 503));
        }
        approved.insert(key, plan);
    }
    for (name, study) in documents(&directory.join("prepared-dividend"))? {
        let id = wire::text(&study, "study_id").to_owned();
        if name != format!("{}.json", wire::sha256(id.as_bytes())) {
            return Err(Error::new("prepared_dividend_study_binding_differs", 503));
        }
        for (key, plan) in study_plans(study, &id)?.inline {
            if approved.insert(key, plan).is_some() {
                return Err(Error::new("shadowed_plan", 503));
            }
        }
    }
    let mut result = Vec::new();
    for plan in approved.values() {
        let lane = wire::text(plan, "lane");
        if wire::text(plan, "build_sha256") != build
            || !plan["principals"]
                .as_array()
                .unwrap()
                .iter()
                .any(|p| p == "research")
            || args.get("--lane").is_some_and(|wanted| *wanted != lane)
        {
            continue;
        }
        let trial = wire::text(plan, "trial_id");
        let runner = wire::text(plan, "runner");
        let item = match runner {
            "historical" => trial.rsplit(':').next().unwrap(),
            "dividend_core_satellite" => wire::text(&plan["execution"], "candidate"),
            "aer_reconstruction"
            | "t43_reconstruction"
            | "fire53_reconstruction"
            | "fire_reserve_reconstruction"
            | "trend_recent_reconstruction" => wire::text(&plan["execution"], "item"),
            _ => trial,
        };
        let accounts = plan["accounts"].as_array().unwrap();
        let cohorts: BTreeSet<_> = accounts.iter().map(|a| wire::text(a, "cohort")).collect();
        if args.get("--item").is_some_and(|wanted| *wanted != item)
            || args
                .get("--cohort")
                .is_some_and(|wanted| !cohorts.contains(wanted))
        {
            continue;
        }
        let row = serde_json::json!({
            "trial_id":trial, "definition_sha256":plan["definition_sha256"],
            "lane":lane, "runner":runner, "item":item, "cohorts":cohorts, "accounts":accounts.len(),
            "rust_route":if route_available(plan) { "available_for_preflight" } else { "not_migrated" },
        });
        result.push(((lane, item, cohorts, trial), row));
    }
    result.sort_by(|a, b| a.0.cmp(&b.0));
    Ok(Value::Array(
        result.into_iter().map(|(_, row)| row).collect(),
    ))
}
