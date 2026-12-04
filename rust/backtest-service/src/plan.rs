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
];

pub type Roles = BTreeSet<(String, String, String)>;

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
                    || !fs::symlink_metadata(p).is_ok_and(|m| m.file_type().is_dir())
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
    if !metadata.file_type().is_file()
        || !fs::symlink_metadata(dir).is_ok_and(|m| m.file_type().is_dir())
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
