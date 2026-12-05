//! Original-account references and exact ledger comparison for AER reconstruction.
use crate::{
    aer_formation,
    error::{Error, Result},
    queue::Store,
    wire,
};
use bytes::Bytes;
use mysql::{prelude::Queryable, PooledConn};
use parquet::{
    file::reader::{FileReader, SerializedFileReader},
    record::Field,
};
use serde_json::{json, Map, Value};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    path::{Path, PathBuf},
};

pub(super) const TABLES: [&str; 7] = [
    "daily_equity",
    "order_ledger",
    "holding_ledger",
    "dividend_entitlements",
    "corporate_action_ledger",
    "frozen_targets",
    "formation_receipt",
];
const ROLES: [(&str, &str); 3] = [
    ("candidate", "candidate"),
    ("matched", "control"),
    ("deployed", "base:candidate"),
];
const SCENARIOS: [(&str, f64, u64); 3] = [("normal", 1., 1), ("cost", 4., 1), ("delay", 1., 2)];

fn invalid() -> Error {
    Error::bad("aer_original_contract_differs")
}
fn dict(value: &Value) -> Result<&Map<String, Value>> {
    value.as_object().ok_or_else(invalid)
}
fn list(value: &Value) -> Result<&[Value]> {
    value.as_array().map(Vec::as_slice).ok_or_else(invalid)
}

fn object_path(root: &Path, hash: &str) -> PathBuf {
    root.join(&hash[..2]).join(&hash[2..4]).join(hash)
}

enum Resolution<'a> {
    Central(Option<PooledConn>),
    Bound(&'a Map<String, Value>),
}

struct Reader<'a> {
    resolution: Resolution<'a>,
    workspace: PathBuf,
    object_root: PathBuf,
    catalog: Value,
    relocated: Map<String, Value>,
}

impl Reader<'_> {
    fn data(&mut self, path: &Path, sha: &str, size: Option<u64>) -> Result<Vec<u8>> {
        if !wire::digest(sha) {
            return Err(invalid());
        }
        let direct = self.workspace.join(path);
        let (candidate, expected_size) = if direct.is_file() {
            (direct, size)
        } else {
            let expected = object_path(&self.object_root, sha);
            let reference = if let Some(reference) = self.catalog["objects"].get(sha) {
                reference.clone()
            } else {
                let resolved = match &mut self.resolution {
                    Resolution::Bound(members) => members.get(sha).ok_or_else(invalid)?.clone(),
                    Resolution::Central(connection) => {
                        if connection.is_none() {
                            *connection = Some(Store::new("qr_", "engineering")?.connection()?);
                        }
                        let row: Option<(u64, String)> =
                            connection.as_mut().ok_or_else(invalid)?.exec_first(
                                "SELECT byte_size,uri FROM qr_object WHERE sha256=?",
                                (sha,),
                            )?;
                        let (bytes, uri) =
                            row.ok_or_else(|| Error::bad("aer_original_object_not_registered"))?;
                        if uri
                            != format!(
                                "bt-archive://quant_research/sha256/{}/{}/{sha}",
                                &sha[..2],
                                &sha[2..4]
                            )
                        {
                            return Err(invalid());
                        }
                        json!({"path":expected,"bytes":bytes})
                    }
                };
                self.relocated.insert(sha.to_owned(), resolved.clone());
                resolved
            };
            let bytes = reference["bytes"].as_u64().ok_or_else(invalid)?;
            let actual = Path::new(wire::text(&reference, "path"))
                .canonicalize()
                .map_err(|_| invalid())?;
            if actual != expected || size.is_some_and(|size| size != bytes) {
                return Err(invalid());
            }
            (actual, Some(bytes))
        };
        let raw = fs::read(candidate).map_err(|_| Error::bad("aer_original_object_unavailable"))?;
        if expected_size.is_some_and(|size| size != raw.len() as u64) || wire::sha256(&raw) != sha {
            return Err(Error::bad("aer_original_object_differs"));
        }
        Ok(raw)
    }

    fn document(&mut self, reference: &Value) -> Result<Value> {
        let size = reference["bytes"].as_u64().ok_or_else(invalid)?;
        wire::parse(&self.data(
            Path::new(wire::text(reference, "path")),
            wire::text(reference, "sha256"),
            Some(size),
        )?)
    }
}

struct OriginalAccount {
    id: String,
    manifest_sha256: String,
    frozen_inputs: Value,
    tables: Value,
    folder: PathBuf,
}

struct Original<'a> {
    reader: Reader<'a>,
    campaign: Value,
    accounts: BTreeMap<String, OriginalAccount>,
}

fn old_name(role: &str, scenario: &str) -> Option<String> {
    let old = ROLES
        .iter()
        .find_map(|&(new, old)| (new == role).then_some(old))?;
    Some(if scenario == "normal" {
        old.to_owned()
    } else {
        format!("{old}_{scenario}")
    })
}

fn names(names: &Value) -> Result<BTreeSet<&str>> {
    Ok(dict(names)?.keys().map(String::as_str).collect())
}

fn market_reader<'a>(value: &Value, resolution: Resolution<'a>) -> Result<(Reader<'a>, Value)> {
    let registered = &value["execution"];
    let market = wire::parse(&aer_formation::pinned(&registered["market_plan_ref"]).map_err(Error::bad)?)?;
    let execution = &market["execution"];
    if market["runner"] != "historical" || market["lane"] != value["lane"]
        || execution["cohort"] != registered["cohort"] { return Err(invalid()); }
    let catalog = wire::parse(&aer_formation::pinned(&execution["archive_catalog_ref"]).map_err(Error::bad)?)?;
    let object_root = Path::new(wire::text(&catalog,"object_root"));
    let workspace = PathBuf::from(wire::text(execution,"workspace"));
    if catalog["schema"] != "backtest_historical_read_catalog_v1" || !object_root.is_absolute()
        || !workspace.is_absolute() || !catalog["objects"].is_object() { return Err(invalid()); }
    let object_root = object_root.canonicalize().map_err(|_| invalid())?;
    Ok((Reader { resolution,workspace,object_root,catalog,relocated:Map::new() },market))
}

fn check_session_dates(campaign: &Value, dates: &[i64]) -> Result<()> {
    let sessions = list(&campaign["delivery_contract"]["sessions"])?;
    if sessions.len() != dates.len() { return Err(Error::bad("aer_market_calendar_differs")); }
    for (session,stamp) in sessions.iter().zip(dates) {
        let date = chrono::DateTime::<chrono::Utc>::from_timestamp(*stamp / 1_000_000_000,0)
            .ok_or_else(invalid)?.date_naive().to_string();
        if session.as_str() != Some(date.as_str()) { return Err(Error::bad("aer_market_calendar_differs")); }
    }
    Ok(())
}

fn check_definition(value: &Value, formation: &Value, campaign: &Value, item: &str) -> Result<()> {
    let experiments = list(&campaign["experiments"])?.iter().filter(|experiment| experiment["item_id"] == item)
        .collect::<Vec<_>>();
    if formation["original_item"] != item || experiments.len() != 1
        || value["definition_sha256"] != wire::candidate_identity(experiments[0])? { return Err(invalid()); }
    Ok(())
}

fn check_base_aliases(campaign: &Value, workload: &Value) -> Result<()> {
    for (name,reference) in dict(&workload["base_accounts"])? {
        let alias = &workload["base_equivalences"][name];
        if alias.is_null() { continue; }
        let native = &workload["native_accounts"][wire::text(alias,"native_role")];
        let prepared = &alias["prepared_identity"];
        let mut prepared_fields = dict(prepared)?.clone();
        let mut native_fields = dict(&native["identity"])?.clone();
        prepared_fields.remove("computation_files");
        native_fields.remove("computation_files");
        if *reference != *native || prepared_fields != native_fields
            || prepared["computation_files"]["provider"] != wire::hash(&campaign["delivery_contract"]["base_provider"])? {
            return Err(invalid());
        }
    }
    Ok(())
}

#[cfg(test)]
mod binding_tests {
    use super::*;

    #[test]
    fn authoritative_calendar_checks_every_session() {
        let campaign = json!({"delivery_contract":{"sessions":["2024-01-02","2024-01-03","2024-01-04"]}});
        let dates = [1_704_153_600_000_000_000,1_704_240_000_000_000_000,1_704_326_400_000_000_000];
        assert!(check_session_dates(&campaign,&dates).is_ok());
        assert!(check_session_dates(&campaign,&[dates[0],dates[2]]).is_err());
        assert!(check_session_dates(&campaign,&[dates[0],dates[2],dates[1]]).is_err());
    }

    #[test]
    fn original_candidate_and_true_base_are_bound() {
        let candidate = json!({"item_id":"AER-original","lane":"adaptive_etf_rotation","formula":" x   + y "});
        let plan = json!({"definition_sha256":wire::candidate_identity(&candidate).unwrap()});
        let formation = json!({"original_item":"AER-original"});
        let provider = json!({"role":"base"});
        let campaign = json!({"experiments":[candidate],"delivery_contract":{"base_provider":provider}});
        assert!(check_definition(&plan,&formation,&campaign,"AER-original").is_ok());
        assert!(check_definition(&plan,&json!({"original_item":"other"}),&campaign,"AER-original").is_err());
        let mut changed = campaign.clone();
        changed["experiments"][0]["formula"] = json!("different");
        assert!(check_definition(&plan,&formation,&changed,"AER-original").is_err());

        let native = json!({"account_id":"old", "identity":{"cost":1,"computation_files":{"provider":"old"}}});
        let prepared = json!({"cost":1,"computation_files":{"provider":wire::hash(&provider).unwrap()}});
        let workload = json!({"native_accounts":{"reverse":native},"base_accounts":{"base:candidate":native},
            "base_equivalences":{"base:candidate":{"native_role":"reverse","prepared_identity":prepared}}});
        assert!(check_base_aliases(&campaign,&workload).is_ok());
        let mut changed = workload.clone();
        changed["base_accounts"]["base:candidate"]["account_id"] = json!("different");
        assert!(check_base_aliases(&campaign,&changed).is_err());
        changed = workload.clone();
        changed["base_equivalences"]["base:candidate"]["prepared_identity"]["computation_files"]["provider"] = json!("different");
        assert!(check_base_aliases(&campaign,&changed).is_err());
    }
}

/// The coordinator resolves the frozen market calendar; children re-read the
/// exact bytes through the digest-bound handoff without central credentials.
pub(super) fn calendar_preflight(plan: &Value, dates: &[i64]) -> Result<Value> {
    let (mut reader, market) = market_reader(plan,Resolution::Central(None))?;
    let campaign = reader.document(&market["execution"]["plan_ref"])?;
    if campaign["lane"] != plan["lane"] { return Err(invalid()); }
    check_session_dates(&campaign,dates)?;
    Ok(json!({"schema":"qr-aer-market-calendar-v1","campaign_sha256":market["execution"]["plan_ref"]["sha256"],
        "relocated":reader.relocated}))
}

pub(super) fn check_calendar(plan: &Value, reference: &Value, dates: &[i64]) -> Result<()> {
    if !wire::fields(reference,&["schema","campaign_sha256","relocated"])
        || reference["schema"] != "qr-aer-market-calendar-v1" { return Err(invalid()); }
    let relocated = dict(&reference["relocated"])?;
    let (mut reader, market) = market_reader(plan,Resolution::Bound(relocated))?;
    if reference["campaign_sha256"] != market["execution"]["plan_ref"]["sha256"] { return Err(invalid()); }
    let campaign = reader.document(&market["execution"]["plan_ref"])?;
    if campaign["lane"] != plan["lane"] { return Err(invalid()); }
    check_session_dates(&campaign,dates)
}

impl<'a> Original<'a> {
    fn load(value: &Value, resolution: Resolution<'a>) -> Result<Self> {
        let registered = &value["execution"];
        let (mut reader, market) = market_reader(value,resolution)?;
        let execution = &market["execution"];
        if market["definition_sha256"] != value["definition_sha256"] { return Err(invalid()); }
        let campaign = reader.document(&execution["plan_ref"])?;
        let workload = reader.document(&execution["workload_ref"])?;
        let result = reader.document(&execution["result_ref"])?;
        let campaign_id = wire::hash(&campaign)?;
        let item = wire::text(&workload, "item_id");
        let comparison_id = format!("campaign:{campaign_id}:{item}");
        let formation = wire::parse(&aer_formation::pinned(&registered["formation_ref"]).map_err(Error::bad)?)?;
        check_definition(value,&formation,&campaign,item)?;
        if workload["plan_id"] != campaign_id
            || result["plan_id"] != campaign_id
            || result["status"] != "completed"
            || result["item_id"] != item
            || campaign["lane"] != value["lane"]
            || result["delivery_comparison_id"] != comparison_id
            || execution["comparison_id"] != comparison_id
            || campaign["initial_cash"].as_f64() != Some(50_000.)
            || workload["base_equivalences"] != result["base_equivalences"]
        {
            return Err(invalid());
        }
        let calendar = list(&campaign["delivery_contract"]["sessions"])?;
        let window = json!({"start":calendar.first().ok_or_else(invalid)?,"end":calendar.last().ok_or_else(invalid)?});
        let original_root = Path::new(wire::text(execution, "original_account_root"));
        if !original_root.is_absolute() {
            return Err(invalid());
        }
        let mut jobs = BTreeMap::new();
        let mut bases = BTreeSet::new();
        for row in list(&campaign["account_jobs"])? {
            let [name, role, cost, delay, withdrawal] = list(row)? else {
                return Err(invalid());
            };
            let name = name.as_str().ok_or_else(invalid)?;
            if jobs.insert(name, (role, cost, delay, withdrawal)).is_some() {
                return Err(invalid());
            }
            if role == "candidate" {
                bases.insert(format!("base:{name}"));
            }
        }
        if names(&workload["native_accounts"])? != jobs.keys().copied().collect()
            || names(&result["accounts"])? != jobs.keys().copied().collect()
            || names(&workload["base_accounts"])? != bases.iter().map(String::as_str).collect()
            || names(&result["base_accounts"])? != bases.iter().map(String::as_str).collect()
        {
            return Err(invalid());
        }
        check_base_aliases(&campaign,&workload)?;
        for (native, gold) in [
            ("native_accounts", "accounts"),
            ("base_accounts", "base_accounts"),
        ] {
            for (name, bound) in dict(&workload[native])? {
                let original = &result[gold][name];
                let (_, cost, delay, withdrawal) = jobs
                    .get(name.strip_prefix("base:").unwrap_or(name))
                    .ok_or_else(invalid)?;
                let identity = &bound["identity"];
                let id = wire::hash(identity)?;
                if bound["account_id"] != id
                    || original["account_id"] != id
                    || original["identity"] != *identity
                    || identity["initial_cash"].as_f64() != Some(50_000.)
                    || identity["account_window"] != window
                    || identity["cost"].as_f64() != cost.as_f64()
                    || identity["delay"] != **delay
                    || identity["withdrawal"] != **withdrawal
                    || original["audit"]["status"] != "passed"
                {
                    return Err(invalid());
                }
            }
        }
        let mut accounts = BTreeMap::new();
        for (role, _) in ROLES {
            for (scenario, cost, delay) in SCENARIOS {
                let name = old_name(role, scenario).ok_or_else(invalid)?;
                let expected_role = if role == "matched" { "control" } else { "candidate" };
                let job_name = name.strip_prefix("base:").unwrap_or(&name);
                if jobs.get(job_name).is_none_or(|job| job.0 != expected_role) { return Err(invalid()); }
                let gold = if role == "deployed" {
                    "base_accounts"
                } else {
                    "accounts"
                };
                let original = &result[gold][name.as_str()];
                let id = wire::text(original, "account_id");
                let manifest_sha256 = wire::text(original, "manifest_sha256");
                if !wire::digest(id)
                    || original["identity"]["cost"].as_f64() != Some(cost)
                    || original["identity"]["delay"].as_u64() != Some(delay)
                    || original["identity"]["withdrawal"] != false
                {
                    return Err(invalid());
                }
                let folder = original_root.join("accounts").join(id);
                let manifest = wire::parse(&reader.data(
                    &folder.join("manifest.json"),
                    manifest_sha256,
                    None,
                )?)?;
                if manifest["identity"] != original["identity"]
                    || manifest["audit"] != original["audit"]
                    || names(&manifest["tables"])? != TABLES.into_iter().collect()
                {
                    return Err(invalid());
                }
                let identity = &manifest["identity"];
                let frozen_inputs = json!({"frozen_targets":identity["targets"],"formation_receipt":identity["formation_receipt"]});
                if ["frozen_targets", "formation_receipt"]
                    .iter()
                    .any(|key| !wire::digest(wire::text(&frozen_inputs, key)))
                {
                    return Err(invalid());
                }
                accounts.insert(
                    format!("{role}/{scenario}"),
                    OriginalAccount {
                        id: id.to_owned(),
                        manifest_sha256: manifest_sha256.to_owned(),
                        frozen_inputs,
                        tables: manifest["tables"].clone(),
                        folder,
                    },
                );
            }
        }
        let campaign = json!({"comparison_id":comparison_id,"market_plan_sha256":registered["market_plan_ref"]["sha256"],
            "archive_catalog_sha256":execution["archive_catalog_ref"]["sha256"],"plan_sha256":execution["plan_ref"]["sha256"],
            "workload_sha256":execution["workload_ref"]["sha256"],"result_sha256":execution["result_ref"]["sha256"]});
        Ok(Self {
            reader,
            campaign,
            accounts,
        })
    }

    fn table(&mut self, name: &str, table: &str) -> Result<Vec<u8>> {
        let account = self.accounts.get(name).ok_or_else(invalid)?;
        let reference = &account.tables[table];
        let file = format!("{table}.parquet");
        if reference["file"] != file {
            return Err(invalid());
        }
        self.reader.data(
            &account.folder.join(file),
            wire::text(reference, "sha256"),
            None,
        )
    }
}

/// Only the coordinator calls the central catalog. The two fixed stage
/// subprocesses independently verify any handed-off member by its digest.
pub(super) fn preflight(plan: &Value) -> Result<Value> {
    let mut old = Original::load(plan, Resolution::Central(None))?;
    for name in old.accounts.keys().cloned().collect::<Vec<_>>() {
        for table in TABLES {
            old.table(&name, table)?;
        }
    }
    Ok(
        json!({"schema":"qr-aer-original-reference-v1","campaign":old.campaign,"relocated":old.reader.relocated}),
    )
}

fn reader(raw: Vec<u8>) -> Result<SerializedFileReader<Bytes>> {
    SerializedFileReader::new(Bytes::from(raw))
        .map_err(|_| Error::bad("aer_original_table_unreadable"))
}

fn pandas(reader: &SerializedFileReader<Bytes>) -> Result<Value> {
    let raw = reader
        .metadata()
        .file_metadata()
        .key_value_metadata()
        .and_then(|entries| entries.iter().find(|entry| entry.key == "pandas"))
        .and_then(|entry| entry.value.as_ref())
        .ok_or_else(invalid)?;
    let mut metadata = wire::parse(raw.as_bytes())?;
    let map = metadata.as_object_mut().ok_or_else(invalid)?;
    map.remove("creator");
    map.remove("pandas_version");
    Ok(metadata)
}

fn compare_table(
    old: Vec<u8>,
    actual: Vec<u8>,
    reference: &Value,
    old_id: &str,
    id: &str,
    name: &str,
) -> Result<bool> {
    let left = reader(old)?;
    let right = reader(actual)?;
    let a = left.metadata().file_metadata();
    let b = right.metadata().file_metadata();
    let columns = |schema: &parquet::schema::types::SchemaDescriptor| {
        schema
            .columns()
            .iter()
            .map(|column| {
                (
                    column.name().to_owned(),
                    column.physical_type(),
                    column.logical_type(),
                    column.max_def_level(),
                    column.max_rep_level(),
                )
            })
            .collect::<Vec<_>>()
    };
    let a_columns = columns(a.schema_descr());
    if reference["rows"].as_i64() != Some(a.num_rows())
        || reference["columns"] != json!(a_columns.iter().map(|c| &c.0).collect::<Vec<_>>())
    {
        return Err(invalid());
    }
    if a.num_rows() != b.num_rows()
        || a_columns != columns(b.schema_descr())
        || pandas(&left)? != pandas(&right)?
    {
        return Ok(false);
    }
    if a.num_rows() == 0 {
        return Ok(true);
    }
    let old_rows = left.get_row_iter(None).map_err(|_| invalid())?;
    let new_rows = right.get_row_iter(None).map_err(|_| invalid())?;
    let map_id = !matches!(name, "frozen_targets" | "formation_receipt");
    let mut exact = true;
    for (a, b) in old_rows.zip(new_rows) {
        let a = a.map_err(|_| invalid())?;
        let b = b.map_err(|_| invalid())?;
        if a.len() != b.len() {
            return Err(invalid());
        }
        for ((a, x), (b, y)) in a.get_column_iter().zip(b.get_column_iter()) {
            if a != b {
                return Err(invalid());
            }
            if a == "item_id" && map_id {
                if !matches!(x,Field::Str(x) if x==old_id) || !matches!(y,Field::Str(y) if y==id) {
                    return Err(invalid());
                }
                continue;
            }
            exact &= match (x, y) {
                (Field::Double(x), Field::Double(y)) => x == y || x.is_nan() && y.is_nan(),
                (Field::Float(x), Field::Float(y)) => x == y || x.is_nan() && y.is_nan(),
                (Field::Null, Field::Double(x)) | (Field::Double(x), Field::Null) => x.is_nan(),
                (Field::Null, Field::Float(x)) | (Field::Float(x), Field::Null) => x.is_nan(),
                _ => x == y,
            };
        }
    }
    Ok(exact)
}

pub(super) fn compare(
    plan: &Value,
    origin: &Value,
    accounts: &Value,
    source: &Path,
) -> Result<Value> {
    if !wire::fields(origin, &["schema", "campaign", "relocated"])
        || origin["schema"] != "qr-aer-original-reference-v1"
    {
        return Err(invalid());
    }
    let mut old = Original::load(plan, Resolution::Bound(dict(&origin["relocated"])?))?;
    if old.campaign != origin["campaign"] {
        return Err(invalid());
    }
    let mut reports = Map::new();
    for row in list(accounts)? {
        let role = wire::text(row, "role");
        let scenario = wire::text(row, "scenario");
        if old_name(role, scenario).is_none() {
            continue;
        }
        let name = format!("{role}/{scenario}");
        let id = wire::text(row, "computation_id");
        if !wire::digest(id) || wire::hash(&row["identity"])? != id {
            return Err(invalid());
        }
        let mut exact = Map::new();
        let mut digests = Map::new();
        for table in TABLES {
            let raw = old.table(&name, table)?;
            let original = &old.accounts[&name];
            let reference = &row["tables"][table];
            let actual = fs::read(source.join(id).join(format!("{table}.parquet")))
                .map_err(|_| invalid())?;
            if reference["bytes"].as_u64() != Some(actual.len() as u64)
                || reference["sha256"] != wire::sha256(&actual)
            {
                return Err(invalid());
            }
            let bound = &original.tables[table];
            exact.insert(
                table.to_owned(),
                json!(compare_table(raw, actual, bound, &original.id, id, table)?),
            );
            digests.insert(table.to_owned(), bound["sha256"].clone());
        }
        let original = &old.accounts[&name];
        if reports.insert(name,json!({"account_id":id,"original_account_id":original.id,"original_frozen_input_identities":original.frozen_inputs,
            "original_manifest_sha256":original.manifest_sha256,"original_table_sha256":digests,"exact":exact})).is_some() {
            return Err(invalid());
        }
    }
    if reports.len() != old.accounts.len() || old.reader.relocated != *dict(&origin["relocated"])? {
        return Err(invalid());
    }
    Ok(
        json!({"schema":"qr-aer-original-comparison-v1","campaign":old.campaign,"accounts":reports,
        "frozen_input_binding":"original campaign identity and manifest table digests; new tables checked against registered formation",
        "limitations":["original pandas frame_identity digests are bound by the campaign and authenticated table inventory; Rust does not recompute them"]}),
    )
}

pub(super) fn exact(report: &Value) -> Result<Value> {
    let rows = dict(&report["accounts"])?;
    Ok(Value::Object(
        rows.iter()
            .map(|(name, row)| (name.clone(), row["exact"].clone()))
            .collect(),
    ))
}

pub(super) fn check_delivery(plan: &Value, report: &Value, accounts: &[Value]) -> Result<()> {
    if report["schema"] != "qr-aer-original-comparison-v1"
        || report["campaign"]["market_plan_sha256"]
            != plan["execution"]["market_plan_ref"]["sha256"]
        || [
            "plan_sha256",
            "workload_sha256",
            "result_sha256",
            "archive_catalog_sha256",
        ]
        .iter()
        .any(|key| !wire::digest(wire::text(&report["campaign"], key)))
    {
        return Err(invalid());
    }
    let rows = dict(&report["accounts"])?;
    if rows.len() != ROLES.len() * SCENARIOS.len() {
        return Err(invalid());
    }
    for account in accounts {
        let role = wire::text(account, "role");
        let scenario = wire::text(account, "scenario");
        if old_name(role, scenario).is_none() {
            continue;
        }
        let row = rows
            .get(&format!("{role}/{scenario}"))
            .ok_or_else(invalid)?;
        if row["account_id"] != account["computation_id"]
            || !wire::digest(wire::text(row, "original_account_id"))
            || !wire::digest(wire::text(row, "original_manifest_sha256"))
            || dict(&row["exact"])?.len() != TABLES.len()
            || ["frozen_targets", "formation_receipt"]
                .iter()
                .any(|key| !wire::digest(wire::text(&row["original_frozen_input_identities"], key)))
            || dict(&row["original_table_sha256"])?.len() != TABLES.len()
            || TABLES.iter().any(|table| {
                !row["exact"][*table].is_boolean()
                    || !wire::digest(wire::text(&row["original_table_sha256"], table))
            })
        {
            return Err(invalid());
        }
    }
    Ok(())
}
