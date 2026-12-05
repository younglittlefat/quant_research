//! Normal historical engineering jobs for the original FIRE daily bank-risk mechanism.
use crate::{
    attestation,
    error::{Error, Result},
    plan,
    queue::Store,
    stock_cash_account, stock_cash_ledger_audit,
    stock_cash_market::{self, FireServiceMarket},
    stock_cash_tables, wire, worker,
};
use serde_json::{json, Map, Value};
use std::{
    cell::RefCell,
    collections::{BTreeMap, BTreeSet},
    fs,
    path::{Path, PathBuf},
};

#[path = "worker_fire_delivery.rs"]
mod delivery;
pub(crate) use delivery::{audit, check_delivery};
#[path = "worker_fire_registered.rs"]
mod registered;
pub(crate) use registered::{
    audit_registered, check_registered_delivery, registered_origin, replay_registered,
    supports_registered, validate_registered,
};

pub(crate) const SCHEMA: &str = "qr-fire-rust-historical-v1";
pub(crate) const REGISTERED_SCHEMA: &str = "historical_legacy_campaign_replay_v1";
const RECEIPT: &str = "qr-fire-rust-historical-replay-v1";
const TABLES: [&str; 10] = [
    "accounting",
    "corporate_actions",
    "daily_equity",
    "formation_receipt",
    "frozen_targets",
    "orders",
    "positions",
    "share_exchange_ledger",
    "targets",
    "tax_ledger",
];
const C207_CARRIER: &str = "c1b9ea0a1551c55e42ee41cf1927b0bc9a48a478b73eae109372f2454c422c11";
const C207_STUDY: &str = "45895063239850b45f9133cc39f1208ec0fc1ab2ae097316542a1379f40f4c98";

fn unsupported() -> Error {
    Error::new("unsupported_fire_rust_plan", 503)
}

fn bad(code: &'static str) -> Error {
    Error::bad(code)
}

fn array(value: &Value) -> Result<&[Value]> {
    value.as_array().map(Vec::as_slice).ok_or_else(unsupported)
}

fn checked_bytes(path: &Path, reference: &Value) -> Result<Vec<u8>> {
    let hash = wire::text(reference, "sha256");
    if !path.is_absolute() || !wire::digest(hash) {
        return Err(unsupported());
    }
    let raw = fs::read(path).map_err(|_| bad("fire_frozen_source_unavailable"))?;
    if wire::sha256(&raw) != hash
        || reference
            .get("bytes")
            .is_some_and(|value| value.as_u64() != Some(raw.len() as u64))
    {
        return Err(bad("fire_frozen_source_differs"));
    }
    Ok(raw)
}

fn source_ref(reference: &Value) -> Result<Vec<u8>> {
    if !wire::fields(reference, &["path", "sha256", "bytes"]) {
        return Err(unsupported());
    }
    checked_bytes(Path::new(wire::text(reference, "path")), reference)
}

fn restored(reference: &Value, old: &Value) -> Result<Vec<u8>> {
    let path = Path::new(wire::text(reference, "path"));
    if path.is_file() {
        return source_ref(reference);
    }
    let digest = wire::text(reference, "sha256");
    if !wire::digest(digest) {
        return Err(unsupported());
    }
    let alternative = &old["restored_source_refs"][digest];
    if !alternative.is_null() {
        let alternative_path = Path::new(wire::text(alternative, "path"));
        if reference["sha256"] != alternative["sha256"]
            || reference.get("bytes").is_some_and(|bytes| bytes != &alternative["bytes"])
            || alternative_path.file_name().and_then(|n| n.to_str()) != Some(digest)
        {
            return Err(unsupported());
        }
        return source_ref(alternative);
    }
    let catalog = wire::parse(&source_ref(&old["archive_catalog_ref"])?)?;
    let root = Path::new(wire::text(&catalog, "object_root"));
    let bound = &catalog["objects"][digest];
    if catalog["schema"] != "backtest_historical_read_catalog_v1"
        || !root.is_absolute()
        || !wire::fields(bound, &["path", "bytes"])
        || reference
            .get("bytes")
            .is_some_and(|bytes| bytes != &bound["bytes"])
    {
        return Err(unsupported());
    }
    let expected = root.join(&digest[..2]).join(&digest[2..4]).join(digest);
    let candidate = Path::new(wire::text(bound, "path"));
    if candidate.canonicalize().ok() != Some(expected.canonicalize().map_err(|_| unsupported())?) {
        return Err(unsupported());
    }
    checked_bytes(&expected, &json!({"sha256":digest,"bytes":bound["bytes"]}))
}

pub(crate) fn supports(plan: &Value) -> bool {
    plan["lane"] == "bank_fire_cashflow"
        && plan["runner"] == "historical"
        && plan["execution"]["schema"] == SCHEMA
        && plan::check_plan(plan).is_ok()
}

struct Contract {
    old: Value,
    installation: Value,
    campaign: Value,
    review: Value,
    source_proof: Value,
    sessions: Vec<String>,
    logical: Vec<Slot>,
}

#[derive(Clone)]
struct Slot {
    role: String,
    scenario: String,
    name: String,
    sleeve: &'static str,
    terms: Terms,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
struct Terms {
    cost: u8,
    delay: usize,
    withdrawal: bool,
}

fn scenario(terms: Terms) -> Result<&'static str> {
    match (terms.cost, terms.delay, terms.withdrawal) {
        (1, 1, false) => Ok("normal"),
        (2, 1, false) => Ok("cost"),
        (1, 2, false) => Ok("delay"),
        (1, 1, true) => Ok("withdrawal"),
        (2, 1, true) => Ok("withdrawal_cost"),
        _ => Err(unsupported()),
    }
}

fn native_slots(plan: &Value, campaign: &Value) -> Result<Vec<Slot>> {
    let directions = &campaign["target_directions"];
    if directions != &json!({"candidate":1,"control":0,"parent":2,"reverse":-1})
        || campaign["delivery_contract"]["base_role"] != "deployed"
    {
        return Err(unsupported());
    }
    let mut slots = BTreeMap::new();
    for row in array(&campaign["account_jobs"])? {
        let [name, role, cost, delay, withdrawal] = array(row)? else {
            return Err(unsupported());
        };
        let role = role.as_str().ok_or_else(unsupported)?;
        let sleeve = match role {
            "candidate" => "candidate",
            "control" => "control",
            "parent" => "deployed",
            "reverse" => "reverse",
            _ => return Err(unsupported()),
        };
        let cost = cost.as_f64().ok_or_else(unsupported)?;
        if !matches!(cost, 1.0 | 2.0) {
            return Err(unsupported());
        }
        let terms = Terms {
            cost: cost as u8,
            delay: delay
                .as_u64()
                .filter(|n| matches!(n, 1 | 2))
                .ok_or_else(unsupported)? as usize,
            withdrawal: withdrawal.as_bool().ok_or_else(unsupported)?,
        };
        let scenario = scenario(terms)?;
        let label = if scenario == "normal" {
            role.to_owned()
        } else {
            format!("{role}_{scenario}")
        };
        if name != &Value::String(label.clone()) {
            return Err(unsupported());
        }
        let mut add = |role: &str, name: String, sleeve| {
            slots
                .insert(
                    (role.to_owned(), scenario.to_owned()),
                    Slot {
                        role: role.to_owned(),
                        scenario: scenario.to_owned(),
                        name,
                        sleeve,
                        terms,
                    },
                )
                .is_none()
                .then_some(())
                .ok_or_else(unsupported)
        };
        add(role, label.clone(), sleeve)?;
        if role == "candidate" {
            add("base:candidate", format!("base:{label}"), "deployed")?;
        }
    }
    if directions
        .as_object()
        .unwrap()
        .keys()
        .any(|role| !slots.contains_key(&(role.clone(), "normal".to_owned())))
        || slots.len() != array(&plan["accounts"])?.len()
    {
        return Err(unsupported());
    }
    let cohort = &plan["execution"]["cohort"];
    array(&plan["accounts"])?
        .iter()
        .map(|row| {
            if &row["cohort"] != cohort {
                return Err(unsupported());
            }
            slots
                .remove(&(
                    wire::text(row, "role").to_owned(),
                    wire::text(row, "scenario").to_owned(),
                ))
                .ok_or_else(unsupported)
        })
        .collect()
}

fn contract(new: &Value, release: &Path) -> Result<Contract> {
    let x = &new["execution"];
    if !supports(new)
        || !wire::fields(
            x,
            &[
                "schema",
                "cohort",
                "original_plan_ref",
                "original_installation_ref",
                "original_run_id",
                "original_artifact_sha256",
                "market_manifest_ref",
            ],
        )
        || !wire::run_id(wire::text(x, "original_run_id"))
        || !wire::digest(wire::text(x, "original_artifact_sha256"))
    {
        return Err(unsupported());
    }
    let install_ref = &x["original_installation_ref"];
    let install_path = crate::checked_file(Path::new(wire::text(install_ref, "path")))?;
    let original_release = install_path.parent().ok_or_else(unsupported)?;
    let own = release.canonicalize().map_err(|_| unsupported())?;
    if install_path.file_name().and_then(|name| name.to_str()) != Some("installation.json")
        || original_release == own
        || original_release.parent() != own.parent()
    {
        return Err(unsupported());
    }
    let installation = wire::parse(&source_ref(install_ref)?)?;
    let old = wire::parse(&source_ref(&x["original_plan_ref"])?)?;
    plan::check_plan(&old)?;
    let original_execution = &old["execution"];
    let plans = original_release.join("plans");
    if !fs::symlink_metadata(&plans)
        .is_ok_and(|m| m.is_dir() && !crate::worker_isolation::is_link_or_reparse(&m))
    {
        return Err(unsupported());
    }
    let principal = old["principals"][0].as_str().ok_or_else(unsupported)?;
    let registered = plan::Registry::new(&json!([]), Some(&plans))?.get(
        wire::text(&old, "trial_id"),
        wire::text(&old, "definition_sha256"),
        principal,
    )?;
    if old != registered
        || installation["environment"] != "engineering"
        || installation["build_sha256"] != old["build_sha256"]
        || original_execution["schema"] != REGISTERED_SCHEMA
        || x["cohort"] != original_execution["cohort"]
        || ![
            "runner",
            "lane",
            "trial_id",
            "task_id",
            "definition_sha256",
            "plan_revision",
            "disclosure",
            "principals",
        ]
        .iter()
        .all(|k| new[*k] == old[*k])
        || plan::account_matrix(&new["accounts"], true)?
            != plan::account_matrix(&old["accounts"], true)?
    {
        return Err(unsupported());
    }
    contract_terms(new, old, installation)
}

fn selected_experiment<'a>(campaign: &'a Value, item: &str) -> Result<&'a Value> {
    let experiments = array(&campaign["experiments"])?.iter()
        .filter(|experiment| experiment["item_id"] == item).collect::<Vec<_>>();
    if item.is_empty() || experiments.len() != 1 { return Err(unsupported()); }
    Ok(experiments[0])
}

fn matches_calendar(calendar: &[&str], sessions: &[String], last: &Value) -> bool {
    sessions.len() >= 2 && sessions.windows(2).all(|s| s[0] < s[1])
        && calendar.windows(2).all(|s| s[0] < s[1]) && last.as_str() == calendar.last().copied()
        && calendar.iter().copied().filter(|day| *day >= sessions[0].as_str() && *day <= sessions.last().unwrap().as_str())
            .eq(sessions.iter().map(String::as_str))
}

fn contract_terms(new: &Value, old: Value, installation: Value) -> Result<Contract> {
    let original_execution = &old["execution"];
    if original_execution["schema"] != REGISTERED_SCHEMA
        || original_execution.get("cost_policy").is_some()
        || original_execution.get("share_exchange_amendment").is_some()
    {
        return Err(unsupported());
    }
    let campaign = wire::parse(&restored(
        &original_execution["plan_ref"],
        original_execution,
    )?)?;
    let source_proof = wire::parse(&restored(
        &original_execution["independent_signal_source_ref"], original_execution,
    )?)?;
    let item = wire::text(&source_proof,"item");
    let experiment = selected_experiment(&campaign,item)?;
    let comparison = format!(
        "campaign:{}:{}",
        wire::hash(&campaign)?,
        wire::text(experiment, "item_id")
    );
    let binding = &campaign["delivery_contract"];
    let provider = &binding["base_provider"];
    let config = &provider["config"];
    if original_execution["comparison_id"] != comparison
        || campaign["lane"] != new["lane"]
        || campaign["initial_cash"].as_f64() != Some(1_000_000.0)
        || experiment["formula_key"] != "bank_fire_cashflow:fire44:bank_inverse_risk:v1"
        || provider["entrypoint"]["sha256"] != C207_CARRIER
        || provider["function"] != "prepare"
        || binding["required_tables"]
            .as_array()
            .map(|a| a.iter().filter_map(Value::as_str).collect::<BTreeSet<_>>())
            != Some(TABLES.into_iter().collect())
        || binding["implementation_checks"] != true
    {
        return Err(unsupported());
    }
    if source_proof["schema"] != "fire_reserve_source_reconstruction_v1"
        || source_proof["coherent_target_full_exact"] != true
        || source_proof["funded_accounts"].as_u64() != Some(0)
        || source_proof["definition_sha256"] != new["definition_sha256"]
        || &source_proof["experiment"] != experiment
        || source_proof["account_jobs"] != campaign["account_jobs"]
        || source_proof["roles_directions"] != campaign["target_directions"]
        || source_proof["catalog_sha256"] != config["target_catalog_ref"]["sha256"]
        || source_proof["base"] != config["strategy_id"]
        || !array(&source_proof["source_evidence"]["readbacks"])?
            .iter()
            .any(|v| v["source_ref"]["sha256"] == C207_STUDY)
    {
        return Err(unsupported());
    }
    let prefix = wire::parse(&restored(&config["daily_prefix_ref"], original_execution)?)?;
    if prefix["item"] != experiment["item_id"]
        || prefix["status"] != "source_only_parent_admission_pending"
        || wire::text(&prefix, "date").is_empty()
    {
        return Err(unsupported());
    }
    let sessions = array(&binding["sessions"])?
        .iter()
        .map(|v| v.as_str().map(str::to_owned).ok_or_else(unsupported))
        .collect::<Result<Vec<_>>>()?;
    let calendar = wire::parse(&restored(&source_proof["calendar_ref"],original_execution)?)?;
    let calendar = array(&calendar)?.iter().map(|v| v.as_str().ok_or_else(unsupported)).collect::<Result<Vec<_>>>()?;
    if !matches_calendar(&calendar,&sessions,&source_proof["last_session"]) {
        return Err(unsupported());
    }
    let review = wire::parse(&restored(
        &original_execution["economic_review_ref"],
        original_execution,
    )?)?;
    if review["complete"] != true
        || review["comparison_id"] != comparison
        || new["plan_revision"] != original_execution["plan_ref"]["sha256"]
    {
        return Err(unsupported());
    }
    let logical = native_slots(new, &campaign)?;
    Ok(Contract {
        old,
        installation,
        campaign,
        review,
        source_proof,
        sessions,
        logical,
    })
}

#[cfg(test)]
mod registration_scope_tests {
    use super::*;

    #[test]
    fn accepts_a_window_and_one_candidate_from_a_larger_campaign() {
        let campaign = json!({"experiments":[{"item_id":"other"},{"item_id":"chosen"}]});
        assert_eq!(selected_experiment(&campaign,"chosen").unwrap()["item_id"],"chosen");
        let duplicate = json!({"experiments":[{"item_id":"chosen"},{"item_id":"chosen"}]});
        assert!(selected_experiment(&duplicate,"chosen").is_err());
        let calendar = ["2020-12-31","2021-01-04","2021-01-05","2022-01-04"];
        let sessions = vec!["2021-01-04".to_owned(),"2021-01-05".to_owned()];
        assert!(matches_calendar(&calendar,&sessions,&json!("2022-01-04")));
        assert!(!matches_calendar(&calendar,&["2021-01-04".to_owned(),"2022-01-04".to_owned()],&json!("2022-01-04")));
    }
}

impl Contract {
    fn market(&self, new: &Value) -> Result<FireServiceMarket> {
        let exec = &self.old["execution"];
        let manifest_ref = &new["execution"]["market_manifest_ref"];
        let direct = new["execution"]["schema"] == REGISTERED_SCHEMA;
        let market_path = Path::new(wire::text(&self.campaign["delivery_contract"]["base_provider"]["config"], "snapshot_root"))
            .join("fire").join("manifest.json");
        let manifest_path = if direct { &market_path } else { Path::new(wire::text(manifest_ref, "path")) };
        let root = manifest_path.parent().ok_or_else(unsupported)?;
        let market_manifest = if direct {
            if !manifest_path.is_absolute() { return Err(unsupported()); }
            fs::read(manifest_path).map_err(|_| bad("fire_frozen_source_unavailable"))?
        } else {
            source_ref(manifest_ref)?
        };
        let base_ref = &self.source_proof["base_source_ref"];
        let base = restored(base_ref, exec)?;
        let mut read = |reference: &Value| {
            let result = if let Some(name) = reference.get("file").and_then(Value::as_str) {
                if matches!(name, "market.json" | "quotes.npz") {
                    checked_bytes(&root.join(name), reference)
                } else {
                    Err(unsupported())
                }
            } else {
                restored(reference, exec)
            };
            result.map_err(|e| stock_cash_market::service_source_error(e.code))
        };
        let fitted = stock_cash_market::form_daily_service_market(
            &self.campaign,
            &market_manifest,
            &base,
            &mut read,
        )
        .map_err(|_| bad("fire_native_market_or_formation_differs"))?;
        let first = fitted.input.sessions.binary_search(&self.sessions[0]).map_err(|_| unsupported())?;
        let prefix = fitted.input.sessions.get(first.checked_sub(2).ok_or_else(unsupported)?).ok_or_else(unsupported)?;
        if fitted.streams["candidate"]
            .receipts
            .first()
            .and_then(|v| v.get("formation_date"))
            .and_then(Value::as_str) != Some(prefix.as_str())
        {
            return Err(bad("fire_native_opening_prefix_differs"));
        }
        Ok(fitted)
    }

    fn old_manifest<'a>(&self, new: &Value, envelope: &'a Value) -> Result<&'a Value> {
        let x = &new["execution"];
        let manifest = attestation::verify_manifest(
            envelope,
            &self.installation,
            &self.old,
            wire::text(x, "original_run_id"),
        )?;
        if manifest["artifact_ref"]["sha256"] != x["original_artifact_sha256"]
            || manifest["audit_version"] != "historical_exact_native_v1"
            || manifest["evaluation"].get("stress_reference").is_some()
            || manifest["evaluation"]["original_review_sha256"]
                != self.old["execution"]["economic_review_ref"]["sha256"]
            || manifest["evaluation"]["independent_signal_source_ref"]
                != self.old["execution"]["independent_signal_source_ref"]
        {
            return Err(unsupported());
        }
        Ok(manifest)
    }
}

pub(crate) struct VerifiedOriginal {
    plan: String,
    envelope: Value,
}

impl VerifiedOriginal {
    pub(crate) fn for_plan(&self, plan: &Value) -> Result<Value> {
        if self.plan != wire::hash(plan)? {
            return Err(unsupported());
        }
        Ok(json!({"schema":"qr-fire-original-evidence-v1","envelope":self.envelope}))
    }
}

pub(crate) struct Prepared {
    plan_sha256: String,
    contract: Contract,
    market: RefCell<FireServiceMarket>,
    physical: Vec<Physical>,
}

#[derive(Clone)]
struct Physical {
    slot: Slot,
    old_id: String,
    original: Value,
    logical: Vec<Slot>,
}

fn physical(contract: &Contract, original: &Value) -> Result<Vec<Physical>> {
    let accounts = array(&original["accounts"])?;
    let mut physical = Vec::<Physical>::new();
    for slot in &contract.logical {
        let account = accounts
            .iter()
            .find(|row| {
                row["role"] == slot.role
                    && row["scenario"] == slot.scenario
                    && row["cohort"] == contract.old["execution"]["cohort"]
            })
            .ok_or_else(unsupported)?;
        let id = wire::text(account, "computation_id");
        if let Some(existing) = physical.iter_mut().find(|row| row.old_id == id) {
            if existing.slot.sleeve != slot.sleeve
                || existing.slot.terms != slot.terms
                || existing.original["evidence"] != account["evidence"]
            {
                return Err(unsupported());
            }
            existing.logical.push(slot.clone());
        } else {
            physical.push(Physical {
                slot: slot.clone(),
                old_id: id.to_owned(),
                original: account.clone(),
                logical: vec![slot.clone()],
            });
        }
    }
    if physical.is_empty()
        || original["evaluation"]["qualification"]["original_accounts_checked"].as_u64()
            != Some(physical.len() as u64)
    {
        return Err(unsupported());
    }
    Ok(physical)
}

pub(crate) fn preflight(plan: &Value, release: &Path) -> Result<VerifiedOriginal> {
    prepare(plan, release).map(|(_, original)| original)
}

fn prepare(plan: &Value, release: &Path) -> Result<(Prepared, VerifiedOriginal)> {
    let contract = contract(plan, release)?;
    let x = &plan["execution"];
    let archive = Path::new(wire::text(&contract.installation, "archive_root"));
    let store = Store::new(
        wire::text(&contract.installation, "store_prefix"),
        "engineering",
    )?;
    let run = wire::text(x, "original_run_id");
    let original = store.get(run)?.ok_or_else(unsupported)?;
    if original["state"] != "succeeded"
        || original["plan_sha256"] != wire::hash(&contract.old)?
        || original["trial_id"] != contract.old["trial_id"]
        || original["definition_sha256"] != contract.old["definition_sha256"]
        || !array(&contract.old["principals"])?.contains(&original["principal"])
    {
        return Err(unsupported());
    }
    let envelope = &original["attestation"];
    let authenticated = contract.old_manifest(plan, envelope)?;
    attestation::verify_members(authenticated, archive, &store)?;
    let plan_sha256 = wire::hash(plan)?;
    Ok((prepared(plan, contract, authenticated, &plan_sha256)?, VerifiedOriginal {
        plan: plan_sha256,
        envelope: envelope.clone(),
    }))
}

pub(crate) fn prepare_replay(plan: &Value, release: &Path, origin: &Value) -> Result<Prepared> {
    if !wire::fields(origin, &["schema", "envelope"]) || origin["schema"] != "qr-fire-original-evidence-v1" {
        return Err(unsupported());
    }
    let contract = contract(plan, release)?;
    let authenticated = contract.old_manifest(plan, &origin["envelope"])?;
    prepared(plan, contract, authenticated, &wire::hash(plan)?)
}

fn prepared(plan: &Value, contract: Contract, authenticated: &Value, plan_sha256: &str) -> Result<Prepared> {
    let physical = physical(&contract, authenticated)?;
    let market = contract.market(plan)?;
    Ok(Prepared {
        plan_sha256: plan_sha256.to_owned(),
        contract,
        market: RefCell::new(market),
        physical,
    })
}

fn create(path: &Path, bytes: &[u8]) -> Result<Value> {
    use std::io::Write;
    let mut file = fs::OpenOptions::new()
        .create_new(true)
        .write(true)
        .open(path)
        .map_err(|_| bad("fire_output_create_failed"))?;
    file.write_all(bytes)
        .and_then(|_| file.sync_all())
        .map_err(|_| bad("fire_output_write_failed"))?;
    Ok(json!({"sha256":wire::sha256(bytes),"bytes":bytes.len()}))
}

fn empty_directory(path: &Path) -> Result<PathBuf> {
    if !path.is_absolute()
        || !fs::symlink_metadata(path)
            .is_ok_and(|m| m.is_dir() && !crate::worker_isolation::is_link_or_reparse(&m))
        || fs::read_dir(path)
            .map_err(|_| bad("fire_output_create_failed"))?
            .next()
            .is_some()
    {
        return Err(bad("fire_output_create_failed"));
    }
    path.canonicalize()
        .map_err(|_| bad("fire_output_create_failed"))
}

fn formation_files(
    market: &FireServiceMarket,
    sleeve: &str,
) -> Result<[(&'static str, Vec<u8>); 2]> {
    use stock_cash_tables::Kind::{Date, Float, Integer, Text};
    let stream = market.streams.get(sleeve).ok_or_else(unsupported)?;
    let mut fields = vec![
        ("formation_date", Date),
        ("ts_code", Text),
        ("target_weight", Float),
    ];
    if !stream.is_base {
        fields.extend([("available_at", Date), ("feature", Float)]);
    }
    let gross = if stream.is_base {
        "target_gross"
    } else {
        "formation_gross"
    };
    let receipts = [
        ("formation_date", Date),
        ("source_qualified", Integer),
        (gross, Float),
        ("economic_policy", Text),
    ];
    let table = |name, rows: &[Value], fields: &[stock_cash_tables::Field<'_>]| {
        stock_cash_tables::encode_table(name, rows, fields)
            .map_err(|_| bad("fire_native_formation_encoding_failed"))
    };
    Ok([
        (
            "frozen_targets",
            table("frozen_targets", &stream.targets, &fields)?,
        ),
        (
            "formation_receipt",
            table("formation_receipt", &stream.receipts, &receipts)?,
        ),
    ])
}

fn slot_json(physical: &[Physical]) -> Vec<Value> {
    physical
        .iter()
        .enumerate()
        .flat_map(|(index, row)| {
            row.logical.iter().map(
                move |slot| json!({"physical":index,"role":slot.role,"scenario":slot.scenario}),
            )
        })
        .collect()
}

fn persist_book(directory: &Path, market: &mut FireServiceMarket, slot: &Slot,
    formation: &[(&str, Vec<u8>); 2]) -> Result<Map<String, Value>> {
    market.configure(slot.sleeve, f64::from(slot.terms.cost), slot.terms.delay, slot.terms.withdrawal)
        .map_err(|_| bad("fire_native_input_differs"))?;
    let book = stock_cash_account::replay(&market.input).map_err(|_| bad("fire_native_replay_failed"))?;
    let tables = stock_cash_tables::encode_book(&book, false)
        .map_err(|_| bad("fire_native_book_encoding_failed"))?;
    fs::create_dir(directory).map_err(|_| bad("fire_output_create_failed"))?;
    let mut members = Map::new();
    for (name, bytes) in tables.iter().chain(formation.iter().map(|(name, bytes)| (name, bytes))) {
        if !TABLES.contains(name) {
            return Err(bad("fire_native_book_inventory_differs"));
        }
        let file = format!("{name}.parquet");
        members.insert(file.clone(), create(&directory.join(file), bytes)?);
    }
    if members.len() != TABLES.len() {
        return Err(bad("fire_native_book_inventory_differs"));
    }
    Ok(members)
}

impl Prepared {
    pub(crate) fn replay(&self, plan: &Value, output: &Path) -> Result<Value> {
        if wire::hash(plan)? != self.plan_sha256 {
            return Err(unsupported());
        }
        let output = empty_directory(output)?;
        let mut market = self.market.borrow_mut();
        let mut accounts = Vec::new();
        let mut formations = BTreeMap::new();
        for (index, row) in self.physical.iter().enumerate() {
            let slot = &row.slot;
            let formation = match formations.entry(slot.sleeve) {
                std::collections::btree_map::Entry::Vacant(entry) => {
                    entry.insert(formation_files(&market, slot.sleeve)?)
                }
                std::collections::btree_map::Entry::Occupied(entry) => entry.into_mut(),
            };
            let directory = output.join(format!("account-{index:02}"));
            let members = persist_book(&directory, &mut market, slot, formation)?;
            accounts.push(
                json!({"index":index,"role":slot.role,"scenario":slot.scenario,"tables":members}),
            );
        }
        let receipt = json!({"schema":RECEIPT,"plan_sha256":wire::hash(plan)?,
            "execution_sha256":wire::hash(&plan["execution"])?,"cohort":self.contract.old["execution"]["cohort"],
            "accounts":accounts,"logical_accounts":slot_json(&self.physical)});
        create(
            &output.join("receipt.json"),
            wire::canonical(&receipt)?.as_bytes(),
        )?;
        Ok(receipt)
    }
}
