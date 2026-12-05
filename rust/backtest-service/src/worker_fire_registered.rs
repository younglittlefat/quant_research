//! Execute the registered C207 FIRE contract and audit against its frozen research archive.
use super::*;
use delivery::{calculated_evaluation, daily, mismatch, participation, same_table, FORMATION_PROOF};
use stock_cash_ledger_audit::TableRef;

const AUDIT: &str = "fire_historical_registered_v1";
const ORIGIN: &str = "qr-fire-registered-origin-v1";
const NATIVE_FORMATION_PROOF: &str = "rust-formation-proof.json";

pub(crate) fn supports_registered(plan: &Value) -> bool {
    plan["lane"] == "bank_fire_cashflow"
        && plan["runner"] == "historical"
        && plan["execution"]["schema"] == REGISTERED_SCHEMA
        && plan["execution"].get("independent_signal_source_ref").is_some()
        && plan["execution"].get("cost_policy").is_none()
        && plan["execution"].get("share_exchange_amendment").is_none()
}

fn registered_contract(plan: &Value) -> Result<Contract> {
    if !supports_registered(plan)
        || plan["trial_id"] != plan["execution"]["comparison_id"]
        || plan["task_id"] != plan["execution"]["run_id"] {
        return Err(unsupported());
    }
    plan::check_plan(plan)?;
    let contract = contract_terms(plan, plan.clone(), Value::Null)?;
    if plan["definition_sha256"] != wire::candidate_identity(&contract.source_proof["experiment"])? {
        return Err(unsupported());
    }
    Ok(contract)
}

pub(crate) fn registered_origin(plan: &Value) -> Result<Value> {
    Ok(json!({"schema":ORIGIN,"plan_sha256":wire::hash(plan)?}))
}

pub(crate) fn validate_registered(plan: &Value) -> Result<()> {
    let contract = registered_contract(plan)?;
    histories(&contract)?;
    Ok(())
}

type Formation = [(&'static str, Vec<u8>); 2];

struct Account {
    identity: Value,
    id: String,
    logical: Vec<Slot>,
}

struct PreparedRegistered {
    contract: Contract,
    market: FireServiceMarket,
    formations: BTreeMap<&'static str, Formation>,
    accounts: Vec<Account>,
}

fn file_ref(raw: &[u8]) -> Value {
    json!({"sha256":wire::sha256(raw),"bytes":raw.len()})
}

fn formation_refs(formation: &Formation) -> Value {
    Value::Object(formation.iter().map(|(name, raw)| ((*name).to_owned(), file_ref(raw))).collect())
}

impl PreparedRegistered {
    fn read(plan: &Value) -> Result<Self> {
        let contract = registered_contract(plan)?;
        let market = contract.market(plan)?;
        let config = &contract.campaign["delivery_contract"]["base_provider"]["config"];
        let input = &market.input;
        let common = json!({
            "engine_sha256":plan["build_sha256"], "market_sha256":config["source_identity"],
            "deployment_source_sha256":contract.source_proof["base_source_ref"]["sha256"],
            "exchange_sha256":config["share_exchange_ref"]["sha256"],
            "calendar_sha256":wire::hash(&json!(contract.sessions))?,
            "window":{"start":input.start,"end":input.end},
            "start_cash":input.initial_cash, "start_positions":{},
            "policy":"DailyCarry", "execution_units":"a_share_board_v1",
            "dividend_income":input.dividend_income, "statutory_fixed":input.statutory_fixed,
            "slippage_bps":input.slippage_bps, "slot_limit":input.slot_limit
        });
        let mut formations = BTreeMap::new();
        let mut index = BTreeMap::new();
        let mut accounts = Vec::<Account>::new();
        for slot in &contract.logical {
            let formation = match formations.entry(slot.sleeve) {
                std::collections::btree_map::Entry::Vacant(entry) =>
                    entry.insert(formation_files(&market, slot.sleeve)?),
                std::collections::btree_map::Entry::Occupied(entry) => entry.into_mut(),
            };
            let identity = json!({"schema":"qr-fire-registered-account-v1","common":common,
                "formation":formation_refs(formation),"cost_multiple":slot.terms.cost,
                "delay":slot.terms.delay,"withdrawal":slot.terms.withdrawal});
            let id = wire::hash(&identity)?;
            let next = accounts.len();
            let position = *index.entry(id.clone()).or_insert(next);
            if position == next {
                accounts.push(Account { identity, id, logical: Vec::new() });
            }
            accounts[position].logical.push(slot.clone());
        }
        Ok(Self { contract, market, accounts, formations })
    }

    fn receipt(&self, plan: &Value, tables: Vec<Value>) -> Result<Value> {
        let accounts = self.accounts.iter().zip(tables).map(|(account, tables)|
            json!({"computation_id":account.id,"tables":tables})).collect::<Vec<_>>();
        let logical = self.accounts.iter().flat_map(|account| account.logical.iter().map(|slot|
            json!({"computation_id":account.id,"role":slot.role,"scenario":slot.scenario}))).collect::<Vec<_>>();
        Ok(json!({"schema":"qr-fire-registered-replay-v1","plan_sha256":wire::hash(plan)?,
            "cohort":plan["execution"]["cohort"],"accounts":accounts,"logical_accounts":logical}))
    }
}

pub(crate) fn replay_registered(plan: &Value, origin: &Value, output: &Path) -> Result<Value> {
    if *origin != registered_origin(plan)? { return Err(unsupported()); }
    let mut prepared = PreparedRegistered::read(plan)?;
    let output = empty_directory(output)?;
    let mut tables = Vec::with_capacity(prepared.accounts.len());
    for (index, account) in prepared.accounts.iter().enumerate() {
        let slot = account.logical.first().ok_or_else(unsupported)?;
        let members = persist_book(&output.join(format!("account-{index:02}")),
            &mut prepared.market, slot, &prepared.formations[slot.sleeve])?;
        tables.push(Value::Object(members));
    }
    let receipt = prepared.receipt(plan, tables)?;
    create(&output.join("receipt.json"), wire::canonical(&receipt)?.as_bytes())?;
    Ok(receipt)
}

fn histories(contract: &Contract) -> Result<BTreeMap<String, Value>> {
    let x = &contract.old["execution"];
    let workload = wire::parse(&restored(&x["workload_ref"], x)?)?;
    let result = wire::parse(&restored(&x["result_ref"], x)?)?;
    let campaign_id = wire::hash(&contract.campaign)?;
    let item = &contract.source_proof["item"];
    if workload["plan_id"] != campaign_id || result["plan_id"] != campaign_id
        || workload["item_id"] != *item || result["item_id"] != *item
        || result["status"] != "completed" || result["delivery_comparison_id"] != x["comparison_id"]
        || workload["base_equivalences"] != result["base_equivalences"] {
        return Err(mismatch());
    }
    let object = |document: &Value, key| document[key].as_object().ok_or_else(mismatch).cloned();
    let native = object(&result, "accounts")?;
    let bases = object(&result, "base_accounts")?;
    let planned_native = object(&workload, "native_accounts")?;
    let planned_bases = object(&workload, "base_accounts")?;
    if native.keys().ne(planned_native.keys()) || bases.keys().ne(planned_bases.keys())
        || native.len() + bases.len() != contract.logical.len() {
        return Err(mismatch());
    }
    let window = json!({"start":contract.sessions.first(),"end":contract.sessions.last()});
    let mut output = BTreeMap::new();
    for slot in &contract.logical {
        let (rows, workload) = if slot.role == "base:candidate" { (&bases, &planned_bases) }
            else { (&native, &planned_native) };
        let row = rows.get(&slot.name).ok_or_else(mismatch)?;
        let frozen = workload.get(&slot.name).ok_or_else(mismatch)?;
        let identity = &row["identity"];
        if wire::hash(identity)? != row["account_id"] || row["account_id"] != frozen["account_id"]
            || identity != &frozen["identity"] || row["audit"]["status"] != "passed"
            || !wire::digest(wire::text(row, "manifest_sha256"))
            || identity["engine"] != "PeriodFIRE" || identity["execution_units"] != "a_share_board_v1"
            || identity["cost"].as_f64() != Some(f64::from(slot.terms.cost))
            || identity["delay"] != slot.terms.delay || identity["withdrawal"] != slot.terms.withdrawal
            || identity["fire"] != true || identity["account_window"] != window
            || identity["initial_cash"] != contract.campaign["initial_cash"] {
            return Err(mismatch());
        }
        output.insert(slot.name.clone(), row.clone());
    }
    Ok(output)
}

struct OriginalArchive<'a> {
    account_root: PathBuf,
    catalog: Value,
    execution: &'a Value,
}

fn original_audit_matches(execution: &Value, name: &str, historic: &Value, observed: &Value) -> bool {
    if observed == &historic["audit"] { return true; }
    let Some(mut economic) = observed.as_object().cloned() else { return false; };
    let Some(association) = economic.remove("technical_association") else { return false; };
    if Value::Object(economic) != historic["audit"] || !wire::digest(wire::text(&association,"old_account_id"))
        || association["old_account_id"] == historic["account_id"] || association["replay"] != false
        || !wire::text(execution,"comparison_id").ends_with(":FIRE44-01") { return false; }
    let cohort = wire::text(execution,"cohort");
    let old_id = wire::text(&association,"old_account_id");
    let bound_ref = |reference: &Value| wire::digest(wire::text(reference,"sha256"))
        && Path::new(wire::text(reference,"path")).parent().and_then(Path::file_name).and_then(|n|n.to_str()) == Some(old_id);
    let full = wire::fields(&association,&["kind","old_account_id","old_manifest_ref","replay","all_unchanged_tables_exact",
        "same_economic_trajectory","source_prefix_metadata_change"])
        && matches!(cohort,"cash_start_2020"|"continuous") && association["same_economic_trajectory"] == true
        && association["all_unchanged_tables_exact"] == true && bound_ref(&association["old_manifest_ref"])
        && ((association["kind"] == "Base_native_alias" && (name.starts_with("base:") || name.starts_with("parent"))
            && association["source_prefix_metadata_change"] == false)
            || (association["kind"] == "saved_T1" && cohort == "continuous"
                && matches!(name,"candidate"|"candidate_cost"|"control"|"control_cost"|"reverse")
                && association["source_prefix_metadata_change"] == true));
    let annual = wire::fields(&association,&["old_account_id","only_computation_files_changed",
        "original_manifest_ref","replay","same_economic_trajectory"])
        && cohort.starts_with("cash_start_") && (name.starts_with("base:") || name.starts_with("parent"))
        && association["only_computation_files_changed"] == true && association["same_economic_trajectory"] == true
        && bound_ref(&association["original_manifest_ref"]);
    full || annual
}

impl<'a> OriginalArchive<'a> {
    fn read(execution: &'a Value) -> Result<Self> {
        let account_root = PathBuf::from(wire::text(execution, "original_account_root"));
        if !account_root.is_absolute() { return Err(unsupported()); }
        let catalog = if execution["archive_catalog_ref"].is_null() {
            Value::Null
        } else {
            let catalog = wire::parse(&source_ref(&execution["archive_catalog_ref"])?)?;
            if catalog["schema"] != "backtest_historical_read_catalog_v1"
                || !Path::new(wire::text(&catalog, "object_root")).is_absolute() {
                return Err(mismatch());
            }
            catalog
        };
        Ok(Self { account_root, catalog, execution })
    }

    fn member(&self, path: &Path, digest: &str) -> Result<Option<Vec<u8>>> {
        if !wire::digest(digest) { return Err(mismatch()); }
        let reference = json!({"path":path,"sha256":digest});
        if path.is_file() {
            return checked_bytes(path, &reference).map(Some);
        }
        if self.execution["restored_source_refs"][digest].is_object() {
            return restored(&reference, self.execution).map(Some);
        }
        let entry = &self.catalog["objects"][digest];
        if entry.is_null() { return Ok(None); }
        let root = Path::new(wire::text(&self.catalog, "object_root"));
        let expected = root.join(&digest[..2]).join(&digest[2..4]).join(digest);
        let indicated = Path::new(wire::text(entry, "path"));
        if !wire::fields(entry, &["path", "bytes"]) || !entry["bytes"].is_u64()
            || indicated.canonicalize().map_err(|_| mismatch())? != expected.canonicalize().map_err(|_| mismatch())? {
            return Err(mismatch());
        }
        checked_bytes(&expected, &json!({"sha256":digest,"bytes":entry["bytes"]})).map(Some)
    }

    fn reference(&self, historic: &Value, name: &str) -> Result<Option<(PathBuf, Value)>> {
        let aid = wire::text(historic, "account_id");
        if !wire::digest(aid) { return Err(mismatch()); }
        let folder = self.account_root.join("accounts").join(aid);
        let Some(raw) = self.member(&folder.join("manifest.json"), wire::text(historic, "manifest_sha256"))?
            else { return Ok(None); };
        let manifest = wire::parse(&raw)?;
        if manifest["identity"] != historic["identity"] || !original_audit_matches(self.execution,name,historic,&manifest["audit"])
            || manifest["audit"]["status"] != "passed"
            || manifest["tables"].as_object().is_none_or(|tables| tables.len() != TABLES.len()
                || TABLES.iter().any(|table| !tables.contains_key(*table))) {
            return Err(mismatch());
        }
        Ok(Some((folder, manifest)))
    }
}

fn evidence(id: &str, verification: Option<&str>) -> Vec<String> {
    let stem = format!("accounts/{id}");
    let mut members = vec![format!("{stem}/manifest.json"), FORMATION_PROOF.to_owned(), NATIVE_FORMATION_PROOF.to_owned()];
    members.extend(TABLES.iter().map(|name| format!("{stem}/{name}.parquet")));
    if let Some(original) = verification {
        members.push(format!("{stem}/verification-{original}.json"));
    }
    members
}

fn table_refs(files: &Value, index: usize) -> Result<Value> {
    let mut tables = Map::new();
    for name in TABLES {
        let filename = format!("{name}.parquet");
        let reference = &files[format!("account-{index:02}/{filename}")];
        if !wire::digest(wire::text(reference, "sha256")) || !reference["bytes"].is_u64() {
            return Err(mismatch());
        }
        tables.insert(filename, reference.clone());
    }
    Ok(Value::Object(tables))
}

pub(crate) fn audit_registered(packet: &Value, source: &Path, destination: &Path) -> Result<(Value, Value)> {
    let plan = &packet["plan"];
    if packet["origin"] != registered_origin(plan)? { return Err(unsupported()); }
    let mut prepared = PreparedRegistered::read(plan)?;
    let files = &packet["replay_files"];
    let receipt = &packet["replay_receipt"];
    let source = source.canonicalize().map_err(|_| mismatch())?;
    let destination = empty_directory(destination)?;
    let inventory = (0..prepared.accounts.len()).map(|i| table_refs(files, i)).collect::<Result<Vec<_>>>()?;
    if destination.starts_with(&source) || source.starts_with(&destination)
        || worker::evidence_files(&source)? != *files
        || files.as_object().is_none_or(|f| f.len() != 1 + TABLES.len() * inventory.len())
        || *receipt != prepared.receipt(plan, inventory.clone())?
        || files["receipt.json"] != file_ref(wire::canonical(receipt)?.as_bytes()) {
        return Err(mismatch());
    }
    let historical = histories(&prepared.contract)?;
    let archive = OriginalArchive::read(&plan["execution"])?;
    let account_root = destination.join("accounts");
    fs::create_dir(&account_root).map_err(|_| mismatch())?;
    let mut series = BTreeMap::new();
    let mut signed = Vec::new();
    let mut verified = BTreeSet::new();
    let mut original_links = Map::new();
    for (index, (account, refs)) in prepared.accounts.iter().zip(inventory).enumerate() {
        let slot = account.logical.first().ok_or_else(mismatch)?;
        let market = &mut prepared.market;
        market.configure(slot.sleeve, f64::from(slot.terms.cost), slot.terms.delay, slot.terms.withdrawal)
            .map_err(|_| mismatch())?;
        let folder = source.join(format!("account-{index:02}"));
        let read = |table: &str| {
            let name = format!("{table}.parquet");
            checked_bytes(&folder.join(&name), &refs[&name])
        };
        let audit_refs = TABLES.iter().filter(|name| !matches!(**name, "frozen_targets" | "formation_receipt"))
            .map(|name| {
                let item = serde_json::from_value::<TableRef>(refs[format!("{name}.parquet")].clone()).map_err(|_| mismatch())?;
                Ok(((*name).to_owned(), item))
            }).collect::<Result<BTreeMap<_, _>>>()?;
        let audit = serde_json::to_value(stock_cash_ledger_audit::audit(&market.input, &folder, &audit_refs)
            .map_err(|e| bad(e.code))?).map_err(|_| mismatch())?;
        let positions = read("positions")?;
        let orders = read("orders")?;
        let output = account_root.join(&account.id);
        fs::create_dir(&output).map_err(|_| mismatch())?;
        let mut tables = Map::new();
        let expected_formation = &prepared.formations[slot.sleeve];
        let mut accounts: BTreeMap<&str, (&Value, Option<(PathBuf, Value)>, usize, Value)> = BTreeMap::new();
        for logical in &account.logical {
            let old = &historical[&logical.name];
            let id = wire::text(old, "account_id");
            let reference = archive.reference(old,&logical.name)?;
            if let Some((existing,_,_,_)) = accounts.get(id) {
                if existing["manifest_sha256"] != old["manifest_sha256"] || existing["audit"] != old["audit"] {
                    return Err(mismatch());
                }
            } else {
                let mut independent = audit.clone();
                if let Some(check) = participation(&old["identity"]["implementation_check"], &old["audit"]["implementation"],
                    market, logical, &prepared.contract.sessions, positions.clone(), orders.clone())? {
                    independent["implementation"] = check;
                }
                accounts.insert(id, (old, reference, 0, independent));
            }
        }
        for name in TABLES {
            let filename = format!("{name}.parquet");
            let raw = read(name)?;
            if let Some((_, expected)) = expected_formation.iter().find(|(table, _)| *table == name) {
                same_table(expected.clone(), raw.clone())?;
            }
            let mut shape = delivery::table_shape(&raw)?;
            for (_, previous, count, _) in accounts.values_mut() {
                if let Some((location, previous)) = previous {
                    let column = &previous["tables"][name];
                    let file = wire::text(column, "file");
                    if file != filename { return Err(mismatch()); }
                    if let Some(original) = archive.member(&location.join(file), wire::text(column, "sha256"))? {
                        shape = same_table(original, raw.clone())?;
                        *count += 1;
                    }
                }
            }
            shape["file"] = json!(filename);
            shape["sha256"] = refs[&filename]["sha256"].clone();
            tables.insert(name.to_owned(), shape);
            create(&output.join(filename), &raw)?;
        }
        let returns = daily(read("daily_equity")?, &prepared.contract.sessions)?;
        let manifest = json!({"identity":account.identity,"audit":audit,"tables":tables});
        create(&output.join("manifest.json"), wire::canonical(&manifest)?.as_bytes())?;
        for (id, (old, _, count, independent)) in accounts {
            if count == TABLES.len() {
                let comparison = json!({"original_account_id":id,"original_manifest_sha256":old["manifest_sha256"],
                    "new_account_id":account.id,"independent_audit":independent,
                    "exact_table_comparison":{"status":"passed","tables":count}});
                let name = format!("verification-{id}.json");
                create(&output.join(name), wire::canonical(&comparison)?.as_bytes())?;
                verified.insert((account.id.as_str(), id));
            }
        }
        for logical in &account.logical {
            series.insert(logical.name.clone(), returns.clone());
            let original = wire::text(&historical[&logical.name], "account_id");
            let link = verified.contains(&(account.id.as_str(), original)).then_some(original);
            original_links.insert(logical.name.clone(), json!({"computation_id":account.id,"original_account_id":link}));
            signed.push(json!({"role":logical.role,"scenario":logical.scenario,"cohort":plan["execution"]["cohort"],
                "computation_id":account.id,"evidence":evidence(&account.id, link)}));
        }
    }
    let (comparisons, cohorts) = calculated_evaluation(&prepared.contract, &series)?;
    let review = &prepared.contract.review;
    if series.len() != prepared.contract.logical.len()
        || !crate::trend_base_evaluation::compare_reference(&review["comparisons"], &comparisons).is_empty()
        || !crate::trend_base_evaluation::compare_reference(&review["cohorts"], &cohorts).is_empty() {
        return Err(bad("fire_economic_review_differs"));
    }
    let checked = verified.iter().map(|(_, id)| *id).collect::<BTreeSet<_>>().len();
    let roles_checked = original_links.values().filter(|link| !link["original_account_id"].is_null()).count();
    if roles_checked != signed.len() { return Err(bad("fire_original_archive_incomplete")); }
    let proof = json!({"schema":"qr-fire-registered-formation-v1","plan_sha256":wire::hash(plan)?,
        "original_signal_input_ref":plan["execution"]["independent_signal_source_ref"],
        "deployed_source_ref":prepared.contract.source_proof["base_source_ref"],
        "stream_tables":prepared.formations.iter().map(|(name, formation)| (*name, formation_refs(formation))).collect::<BTreeMap<_,_>>()});
    let original_source = restored(&plan["execution"]["independent_signal_source_ref"],&plan["execution"])?;
    create(&destination.join(FORMATION_PROOF), &original_source)?;
    let proof_ref = create(&destination.join(NATIVE_FORMATION_PROOF), wire::canonical(&proof)?.as_bytes())?;
    let report = json!({"audit_version":AUDIT,"accounts":signed,"original_links":original_links,
        "evaluation":{"comparisons":comparisons,"cohorts":cohorts,"original_review_sha256":plan["execution"]["economic_review_ref"]["sha256"],
        "original_table_comparison":"all_registered_original_accounts_exact",
        "qualification":{"schema":"qr-backtest-qualification-v1","basis":"historical_exact_reproduction",
            "original_accounts_checked":checked,"reproduced":["original_account_tables","original_economic_evaluation"],
            "limitations":{},"production_adoption_certified":false,"live_opening_tradability_certified":false},
        "stress_reference":{"schema":"qr-advisory-stress-v1","purpose":"research_reference_only","status":"unavailable",
            "reason":"The approved FIRE contract covers actual funded scenarios. Separate execution perturbations are unavailable."},
        "limitations":["The registered historical source and new independent audit support the engineering account.",
            "PIT first disclosure and live opening tradability remain uncertified."],
        "independent_signal_source_ref":plan["execution"]["independent_signal_source_ref"],
        "native_formation_proof_ref":{"path":NATIVE_FORMATION_PROOF,"sha256":proof_ref["sha256"],"bytes":proof_ref["bytes"]}}});
    if worker::evidence_files(&source)? != *files { return Err(mismatch()); }
    let output_files = worker::evidence_files(&destination)?;
    check_registered_delivery(plan, &report, &output_files)?;
    Ok((report, output_files))
}

pub(crate) fn check_registered_delivery(plan: &Value, report: &Value, files: &Value) -> Result<()> {
    worker::checked_audit(plan, report)?;
    worker::checked_audit_files(report, files)?;
    crate::native_sealing::validate_stress_reference(&plan["accounts"], &report["evaluation"]["stress_reference"])?;
    let evaluation = &report["evaluation"];
    let proof = &evaluation["native_formation_proof_ref"];
    let rows = array(&report["accounts"])?;
    let links = report["original_links"].as_object().ok_or_else(mismatch)?;
    let originals: Vec<_> = links.values().filter_map(|link| link["original_account_id"].as_str()).collect();
    let exact = originals.len() == rows.len();
    let qualification = &evaluation["qualification"];
    let original_count = originals.iter().copied().collect::<BTreeSet<_>>().len();
    if !supports_registered(plan) || report["audit_version"] != AUDIT
        || links.len() != rows.len()
        || evaluation["original_review_sha256"] != plan["execution"]["economic_review_ref"]["sha256"]
        || !exact || evaluation["original_table_comparison"] != "all_registered_original_accounts_exact"
        || qualification["schema"] != "qr-backtest-qualification-v1"
        || qualification["basis"] != "historical_exact_reproduction"
        || qualification["original_accounts_checked"] != original_count
        || qualification["reproduced"] != json!(["original_account_tables","original_economic_evaluation"])
        || qualification["limitations"] != json!({})
        || qualification["production_adoption_certified"] != false
        || qualification["live_opening_tradability_certified"] != false
        || evaluation["independent_signal_source_ref"] != plan["execution"]["independent_signal_source_ref"]
        || files[FORMATION_PROOF]["sha256"] != plan["execution"]["independent_signal_source_ref"]["sha256"]
        || files[FORMATION_PROOF]["bytes"] != plan["execution"]["independent_signal_source_ref"]["bytes"]
        || proof["path"] != NATIVE_FORMATION_PROOF || proof["sha256"] != files[NATIVE_FORMATION_PROOF]["sha256"]
        || proof["bytes"] != files[NATIVE_FORMATION_PROOF]["bytes"] {
        return Err(mismatch());
    }
    let members = rows.iter().try_fold(BTreeSet::new(), |mut members, row| {
        let id = wire::text(row, "computation_id");
        let role = wire::text(row, "role");
        let scenario = wire::text(row, "scenario");
        let label = if scenario == "normal" { role.to_owned() } else { format!("{role}_{scenario}") };
        let link = &report["original_links"][label];
        let original = link["original_account_id"].as_str();
        if link["computation_id"] != id || original.is_some_and(|original| !wire::digest(original))
            || row["evidence"] != json!(evidence(id, original)) {
            return Err(mismatch());
        }
        members.extend(evidence(id, original));
        Ok(members)
    })?;
    if files.as_object().is_none_or(|f| f.keys().ne(members.iter())) { return Err(mismatch()); }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn original_fire_audit_keeps_only_declared_technical_associations() {
        let old_id = "a".repeat(64);
        let historic = json!({"account_id":"b".repeat(64),"audit":{"status":"passed","implementation":{"check":"same"}}});
        let execution = json!({"comparison_id":"campaign:hash:FIRE44-01","cohort":"continuous"});
        let association = json!({"kind":"Base_native_alias","old_account_id":old_id,
            "old_manifest_ref":{"path":format!("D:/frozen/{old_id}/manifest.json"),"sha256":"c".repeat(64)},
            "replay":false,"all_unchanged_tables_exact":true,"same_economic_trajectory":true,"source_prefix_metadata_change":false});
        let mut observed = historic["audit"].clone();
        observed["technical_association"] = association;
        assert!(original_audit_matches(&execution,"base:candidate",&historic,&observed));
        assert!(!original_audit_matches(&execution,"candidate",&historic,&observed));
        observed["implementation"]["check"] = json!("different");
        assert!(!original_audit_matches(&execution,"base:candidate",&historic,&observed));
        observed["implementation"]["check"] = json!("same");
        observed["technical_association"]["replay"] = json!(true);
        assert!(!original_audit_matches(&execution,"base:candidate",&historic,&observed));
    }

    #[test]
    #[ignore = "reads the frozen FIRE registration and retained account Parquet, without funding"]
    fn registered_fire_audits_retained_accounts_without_old_service() {
        let path = |name| PathBuf::from(std::env::var_os(name).expect("pinned FIRE fixture path"));
        let plan = wire::parse(&fs::read(path("QR_FIRE_DIRECT_PLAN")).unwrap()).unwrap();
        let retained = path("QR_FIRE_DIRECT_RETAINED_REPLAY");
        let stage = path("QR_FIRE_DIRECT_TEST_STAGE");
        let previous = wire::parse(&fs::read(retained.join("receipt.json")).unwrap()).unwrap();
        let output = stage.join("replay");
        let audited = stage.join("audit");
        fs::create_dir(&output).unwrap();
        fs::create_dir(&audited).unwrap();
        validate_registered(&plan).unwrap();
        let prepared = PreparedRegistered::read(&plan).unwrap();
        assert_eq!(prepared.accounts.len(), 16);
        let mut tables = Vec::new();
        let old_rows = array(&previous["accounts"]).unwrap();
        for (index, account) in prepared.accounts.iter().enumerate() {
            let slot = &account.logical[0];
            let old = old_rows.iter().find(|old| old["role"] == slot.role && old["scenario"] == slot.scenario).unwrap();
            let directory = output.join(format!("account-{index:02}"));
            fs::create_dir(&directory).unwrap();
            for name in TABLES {
                let file = format!("{name}.parquet");
                let original = retained.join(format!("account-{:02}", old["index"].as_u64().unwrap())).join(&file);
                let raw = checked_bytes(&original, &old["tables"][file.as_str()]).unwrap();
                create(&directory.join(file), &raw).unwrap();
            }
            tables.push(old["tables"].clone());
        }
        let receipt = prepared.receipt(&plan, tables).unwrap();
        create(&output.join("receipt.json"), wire::canonical(&receipt).unwrap().as_bytes()).unwrap();
        let packet = json!({"plan":plan,"origin":registered_origin(&plan).unwrap(),
            "replay_receipt":receipt,"replay_files":worker::evidence_files(&output).unwrap()});
        let (report, files) = audit_registered(&packet, &output, &audited).unwrap();
        assert_eq!(report["evaluation"]["original_table_comparison"], "all_registered_original_accounts_exact");
        assert_eq!(report["evaluation"]["qualification"]["original_accounts_checked"], 16);
        assert_eq!(array(&report["accounts"]).unwrap().len(), 21);
        assert_eq!(files.as_object().unwrap().len(), 194);
        let mut altered = report.clone();
        altered["evaluation"]["qualification"]["original_accounts_checked"] = json!(15);
        assert!(check_registered_delivery(&plan, &altered, &files).is_err());
        create(&stage.join("report.json"), wire::canonical(&report).unwrap().as_bytes()).unwrap();
        create(&stage.join("files.json"), wire::canonical(&files).unwrap().as_bytes()).unwrap();
        println!("fire_registered_readonly={{\"logical_roles\":21,\"actual_accounts\":16,\"archived_tables_exact\":160,\"audited_members\":194}}");
    }
}
