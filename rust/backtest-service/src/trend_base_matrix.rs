//! Bind the historical trend engine to the signed plan's workload and sources.
use crate::{error::{Error, Result}, wire};
use serde_json::Value;
use std::{collections::{BTreeMap, BTreeSet}, fs, path::Path};

pub(crate) const TABLES: &[&str] = &["corporate_actions", "daily_account", "daily_equity", "decisions",
    "execution_contract", "fills", "positions", "targets"];

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct AccountJob {
    pub role: String,
    pub scenario: String,
    pub delay: usize,
    pub slippage_bps: u32,
    /// Original historical identity from the plan-bound workload. The later
    /// signed reproduction may have a different computation identity.
    pub original_account_id: String,
    pub original_identity: Value,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct LogicalAccount {
    pub role: String,
    pub scenario: String,
    /// Index of the one physical account to which this logical role points.
    pub physical: usize,
}

#[derive(Clone, Debug)]
pub struct MatrixPlan {
    cohort: String,
    original_plan_sha256: String,
    original_workload_sha256: String,
    original_review_sha256: String,
    original_review_bytes: usize,
    comparison_id: String,
    sources: Value,
    sessions: Vec<String>,
    tables: Vec<String>,
    physical_accounts: Vec<AccountJob>,
    logical_accounts: Vec<LogicalAccount>,
}

impl MatrixPlan {
    pub fn cohort(&self) -> &str { &self.cohort }
    pub fn tables(&self) -> &[String] { &self.tables }
    pub fn physical_accounts(&self) -> &[AccountJob] { &self.physical_accounts }
    pub fn logical_accounts(&self) -> &[LogicalAccount] { &self.logical_accounts }

    /// Relocate immutable source objects without changing their frozen digest or size.
    pub(crate) fn source_locations(&mut self, references: &Value) -> Result<()> {
        for name in ["quotes","events","runtime"] {
            let original = &self.sources[name];
            let replacement = &references[name];
            if original["sha256"] != replacement["sha256"] || original["bytes"] != replacement["bytes"]
                || !Path::new(wire::text(replacement,"path")).is_absolute() { return Err(bad()); }
        }
        self.sources = references.clone();
        Ok(())
    }

    /// Re-read the actual pinned objects; no digest supplied by an output
    /// writer can substitute for this source verification.
    pub fn verified_source(&self) -> Result<crate::trend_signal_source::SourceProjection> {
        crate::trend_signal_source::load_verified(&self.sources, &self.sessions)
    }

    /// Bind the old economic review to the original plan's frozen reference.
    /// This does not authenticate a signed account manifest or an output book.
    pub fn original_review(&self, raw: &[u8]) -> Result<Value> {
        if raw.len() != self.original_review_bytes || wire::sha256(raw) != self.original_review_sha256 {
            return Err(bad());
        }
        let review = wire::parse(raw)?;
        if review["complete"] != true || review["comparison_id"] != self.comparison_id { return Err(bad()); }
        Ok(review)
    }

    pub fn original_review_sha256(&self) -> &str { &self.original_review_sha256 }
}

fn bad() -> Error { Error::bad("unsupported_trend62_historical_matrix") }
fn text<'a>(value: &'a Value, key: &str) -> Result<&'a str> {
    value.get(key).and_then(Value::as_str).filter(|v| !v.is_empty()).ok_or_else(bad)
}

fn matrix(cohort: &str, accounts: &Value, workload: &Value) -> Result<(Vec<AccountJob>,Vec<LogicalAccount>)> {
    let native = workload["native_accounts"].as_object().filter(|m| !m.is_empty()).ok_or_else(bad)?;
    let bases = workload["base_accounts"].as_object().ok_or_else(bad)?;
    let equivalences = workload["base_equivalences"].as_object().ok_or_else(bad)?;
    if bases.len() != equivalences.len() || workload["role_count"].as_u64() != Some(native.len() as u64)
        || workload["unique_accounts"].as_u64() != Some(native.len() as u64)
        || bases.keys().any(|name| native.contains_key(name)) {
        return Err(bad());
    }
    let mut roles = BTreeMap::new();
    let rows = accounts.as_array().filter(|a| a.len() == native.len() + bases.len()).ok_or_else(bad)?;
    for row in rows {
        if !wire::fields(row, &["role", "cohort", "scenario"]) || row["cohort"] != cohort {
            return Err(bad());
        }
        let role = text(row, "role")?;
        let scenario = text(row, "scenario")?;
        if roles.insert(format!("{role}:{scenario}"), (role, scenario)).is_some() { return Err(bad()); }
    }
    let mut physical = Vec::new();
    let mut lookup = BTreeMap::new();
    let mut ids = BTreeSet::new();
    for (name, account) in native {
        let (role, scenario) = *roles.get(name).ok_or_else(bad)?;
        // Check capabilities of this financial engine rather than requiring a
        // particular cohort, number of roles or set of scenario rows.
        let (delay, slippage_bps) = match scenario {
            "normal" => (1, 5), "cost" => (1, 10), "delay" => (2, 5), _ => return Err(bad()),
        };
        let source = super::NativeSource {
            quotes_path: String::new(), events_path: String::new(), runtime_path: String::new(),
            cohort: cohort.into(), scenario: scenario.into(), role: native_role_name(role).into(),
        };
        super::native_role(&source)?;
        let id = text(account, "account_id")?;
        let identity = &account["identity"];
        if !wire::digest(id) || !ids.insert(id) || wire::hash(identity)? != id || identity["engine"] != "SignalTrend"
            || identity["cost"].as_f64() != Some(if slippage_bps == 10 { 2.0 } else { 1.0 })
            || identity["delay"].as_u64() != Some(delay as u64) || identity["initial_cash"].as_f64() != Some(100_000.0)
            || identity["withdrawal"] != false || identity["fire"] != false {
            return Err(bad());
        }
        lookup.insert(name.as_str(), physical.len());
        physical.push(AccountJob { role: role.into(), scenario: scenario.into(), delay, slippage_bps,
            original_account_id: id.into(), original_identity: identity.clone() });
    }
    for (name, alias) in bases {
        let (role, scenario) = *roles.get(name).ok_or_else(bad)?;
        let target = text(&workload["base_equivalences"][name], "native_role")?;
        let index = *lookup.get(target).ok_or_else(bad)?;
        if !role.starts_with("base:") || physical[index].scenario != scenario
            || alias["account_id"] != native[target]["account_id"] || alias["identity"] != native[target]["identity"] {
            return Err(bad());
        }
        lookup.insert(name, index);
    }
    let logical = rows.iter().map(|row| {
        let role = text(row, "role")?;
        let scenario = text(row, "scenario")?;
        let physical = *lookup.get(format!("{role}:{scenario}").as_str()).ok_or_else(bad)?;
        Ok(LogicalAccount { role: role.into(), scenario: scenario.into(), physical })
    }).collect::<Result<Vec<_>>>()?;
    // Evaluation is paired to the candidate in the same scenario.
    if logical.iter().any(|row| !roles.contains_key(&format!("candidate:{}", row.scenario))) {
        return Err(bad());
    }
    Ok((physical, logical))
}

fn native_role_name(role: &str) -> &str { if role == "deployed" { "base" } else { role } }

fn checked_ref(reference: &Value, raw: &[u8]) -> Result<()> {
    if reference["bytes"].as_u64() != Some(raw.len() as u64) || reference["sha256"] != wire::sha256(raw) {
        return Err(bad());
    }
    Ok(())
}

/// Match the provider's mechanism and executable parameter profile. These
/// are capabilities of the implemented formation kernels, not plan or run IDs.
fn check_signal(role: &str, identity: &Value, research: &Value, packet: &Value, experiment: &Value) -> Result<()> {
    let unsupported = || Error::bad("unsupported_trend_native_signal_or_parameters");
    if identity["sources"] != research["role_source_identities"][role] { return Err(unsupported()); }
    if role == "deployed" {
        let sources = &identity["sources"];
        if sources["native_deployed_code"] != "83db4c074d6425d934c3b8d9b60a3a81543995f66d62dfe3cfdd07a6e94a239a"
            || sources["native_deployed_config"] != "e0650d0e7c5f2524e9b556571db76899442b2f41dc8e4ce1646d33e0ac43dbe1" {
            return Err(unsupported());
        }
        return Ok(());
    }
    let (mechanism, policy) = match role {
        "candidate" => ("consensus_transfer", "eef033d31c92bb4538903b42a9c42725a07b4a5003e673679b7207dc0842ac32"),
        "control:cash" => ("component_cash_reference", "5ba1d5884cd294e9e59fecd853c565301e974298735e4b4876d80a8f01d173ac"),
        "control:direct_parent" => ("disagreement_cash", "a350b2705db2e22255e6186cf99c311dacf1090f312356acb15d14afeb6a83c5"),
        "control:simple_transfer" => ("component_simple_transfer", "996b5877f20d43b7a34489a30a498c56fd901961fda52f3449fa55a9ece88fdb"),
        "control:state_parent" => ("component_state_parent", "572d831d590cfe87ea93f62e195e5262873e2830f00eb77c73e6a09f0cdab781"),
        _ => return Err(unsupported()),
    };
    let signal = &packet["roles"][role];
    let parameters = &signal["parameters"];
    let preparation = &signal["preparation_parameters"];
    let config = &preparation["component_config"];
    let profile = serde_json::json!({"execution_policy":config["execution_policy"], "modes":config["modes"],
        "position_sizing":config["position_sizing"], "scoring":config["scoring"],
        "components":config["production"]["manifest"]["family_mix_config"]["components"]});
    let code = &signal["code_files"];
    let refs = &packet["references"];
    let symbols = serde_json::json!(crate::trend_signal_formation::SYMBOLS);
    if signal["schema"] != 1 || signal["definition"] != *experiment
        || signal["mechanism"] != format!("quant_research_signals.trend.{mechanism}")
        || signal["capability"] != "weights" || signal["allow_empty_decisions"] != false
        || !wire::fields(parameters, &["arm", "policy_config_sha256", "source_gate_sha256"])
        || parameters["arm"] != role || parameters["policy_config_sha256"] != policy
        || parameters["source_gate_sha256"] != refs["admission"]["sha256"]
        || signal["clock"]["information_cutoff"] != "23:59" || signal["clock"]["timezone"] != "Asia/Shanghai"
        || signal["clock"]["execution"] != "T+1 09:30 raw open; normal 5bps slip, cost 10bps slip, delay T+2 fresh account replay"
        || signal["preparation"] != "quant_research_signal_runtime.adapter.prepare_trend_inputs"
        || !wire::fields(preparation, &["assets", "symbols", "initial_cash", "features", "window", "component_config"])
        || preparation["assets"] != symbols || preparation["symbols"] != symbols || preparation["initial_cash"].as_f64() != Some(100_000.0)
        || preparation["window"] != packet["window"] || preparation["features"].as_array().is_none_or(|a| !a.is_empty())
        || wire::hash(&profile)? != "88131a5163151977a5483144850dbc406722f8610f1691b4160c281d2416e4c1"
        || code["quant_research_signals.trend"] != "73d3225e1b7137591b3adf99ff006f155778e8ced2068b31ee18e4c73572142b"
        || code["quant_research_signals.trend_components"] != "1626d6be9f7829228648ce2fd5baf70f5299730b4d9071209a8c7e95f11d5fd6"
        || code["quant_research_signal_runtime.adapter"] != "100af1847d177a094965f388205e3384d34f25cd5a15f7d66f29d1b1208ae0db"
        || ["admission", "calendar", "event_proofs", "events", "quotes", "runtime"].iter()
            .any(|name| signal["input_hashes"][*name] != refs[*name]["sha256"]) {
        return Err(unsupported());
    }
    Ok(())
}

/// A diagnostic entry point. Service callers additionally authenticate the
/// original plan via its protected release and check the new plan's packet SHA.
pub fn from_original(plan: &Value, packet_raw: &[u8], workload_raw: &[u8]) -> Result<MatrixPlan> {
    let reference = &plan["execution"]["plan_ref"];
    let path = Path::new(text(reference, "path")?);
    if !path.is_absolute() { return Err(bad()); }
    let raw = fs::read(path).map_err(|_| bad())?;
    from_contract(plan, packet_raw, workload_raw, &raw)
}

pub(crate) fn from_contract(plan: &Value, packet_raw: &[u8], workload_raw: &[u8], research_raw: &[u8]) -> Result<MatrixPlan> {
    let execution = &plan["execution"];
    if text(plan, "lane")? != "trend_following" || text(plan, "runner")? != "historical"
        || text(execution, "schema")? != "historical_campaign_replay_v1" { return Err(bad()); }
    let cohort = text(execution, "cohort")?;
    let workload_ref = &execution["workload_ref"];
    checked_ref(workload_ref, workload_raw)?;
    checked_ref(&execution["plan_ref"], research_raw)?;
    let packet = wire::parse(packet_raw)?;
    let workload = wire::parse(workload_raw)?;
    let research = wire::parse(research_raw)?;
    let item = text(&workload, "item_id")?;
    let experiment = research["experiments"].as_array().ok_or_else(bad)?.iter()
        .find(|experiment| experiment["item_id"] == item).ok_or_else(bad)?;
    let cohort_packet = &packet["cohorts"][cohort];
    let sources = &cohort_packet["references"];
    let delivery = &research["delivery_contract"];
    let tables: Vec<String> = delivery["required_tables"].as_array().ok_or_else(bad)?
        .iter().map(|v| v.as_str().map(str::to_owned).ok_or_else(bad)).collect::<Result<_>>()?;
    let sessions: Vec<String> = delivery["sessions"].as_array().filter(|s| s.len() >= 2).ok_or_else(bad)?
        .iter().map(|v| v.as_str().map(str::to_owned).ok_or_else(bad)).collect::<Result<_>>()?;
    if packet["schema"] != "signal_trend_provider_v2" || research["lane"] != plan["lane"]
        || research["initial_cash"].as_f64() != Some(100_000.0) || workload["plan_id"] != wire::hash(&research)?
        || plan["definition_sha256"] != wire::candidate_identity(experiment)?
        || cohort_packet["window"]["start"] != *sessions.first().unwrap()
        || cohort_packet["window"]["end"] != *sessions.last().unwrap()
        || tables.len() != TABLES.len() || tables.iter().map(String::as_str).collect::<BTreeSet<_>>() != TABLES.iter().copied().collect() {
        return Err(bad());
    }
    for (ref_name, source_name) in [("quotes", "quotes"), ("events", "events"), ("runtime", "native_runtime")] {
        let reference = &sources[ref_name];
        if reference["sha256"] != research["source_identities"][source_name]
            || !wire::digest(wire::text(reference, "sha256")) || reference["bytes"].as_u64().is_none()
            || !Path::new(wire::text(reference, "path")).is_absolute() { return Err(bad()); }
    }
    let (physical_accounts, logical_accounts) = matrix(cohort, &plan["accounts"], &workload)?;
    let jobs = research["account_jobs"].as_array().filter(|rows| rows.len() == physical_accounts.len()).ok_or_else(bad)?;
    let mut registered = BTreeMap::new();
    for row in jobs {
        let row = row.as_array().filter(|row| row.len() == 5).ok_or_else(bad)?;
        let name = row[0].as_str().ok_or_else(bad)?;
        if registered.insert(name, row).is_some() { return Err(bad()); }
    }
    for job in &physical_accounts {
        let identity = &job.original_identity;
        let name = format!("{}:{}", job.role, job.scenario);
        let row = registered.get(name.as_str()).ok_or_else(bad)?;
        if row[1] != job.role || row[2].as_f64() != identity["cost"].as_f64() || row[3] != identity["delay"]
            || row[4] != identity["withdrawal"] || identity["execution_sources"] != research["source_identities"]
            || identity["account_window"] != cohort_packet["window"]
            || identity["execution_session"]["initial_positions"].as_object().is_none_or(|p| !p.is_empty()) {
            return Err(bad());
        }
        check_signal(&job.role, identity, &research, cohort_packet, experiment)?;
    }
    let review_ref = &execution["economic_review_ref"];
    let original_review_sha256 = text(review_ref, "sha256")?.to_owned();
    let original_review_bytes = review_ref["bytes"].as_u64().and_then(|n| usize::try_from(n).ok())
        .filter(|n| *n > 0).ok_or_else(bad)?;
    if !wire::digest(&original_review_sha256) { return Err(bad()); }
    Ok(MatrixPlan { cohort: cohort.into(), original_plan_sha256: wire::hash(plan)?,
        original_workload_sha256: text(workload_ref,"sha256")?.into(), original_review_sha256, original_review_bytes,
        comparison_id: text(execution, "comparison_id")?.into(), sources: sources.clone(), sessions, tables,
        physical_accounts, logical_accounts })
}

/// Re-form every physical account from its own cash/holdings/fills. Only
/// verified source projections and account-independent daily market facts
/// are shared. The sink receives each book before the next account starts;
/// it must persist, independently audit and bind the result itself.
///
/// The returned timing receipt is engineering diagnostics, never an audit,
/// evaluation, signature or permission to publish a service result.
pub fn execute_frozen(scope: &MatrixPlan,
    mut sink: impl FnMut(usize, &AccountJob, Value) -> Result<()>) -> Result<Value> {
    use chrono::NaiveDate;
    use std::{collections::BTreeMap, time::Instant};
    let started = Instant::now();
    let mut input = super::Input {
        schema:"qr-trend-v2-native-engineering-v1".into(),
        initial_cash:100_000.0, delay:1, slippage_bps:5.0, opening_policy:None,
        sessions:Vec::new(), quotes:Default::default(), carriers:None, cash_target_marks:None, shared_market_ref:None, orders:None, targets:None,
        engineering_vintage:None, opening_buy_allocation:None,
        native_source:Some(super::NativeSource { quotes_path:text(&scope.sources["quotes"], "path")?.into(),
            events_path:text(&scope.sources["events"], "path")?.into(), runtime_path:text(&scope.sources["runtime"], "path")?.into(),
            cohort:scope.cohort.clone(),scenario:"normal".into(),role:"base".into() }),
        corporate_actions:Vec::new(),
    };
    let market = super::apply_projection(&mut input, scope.verified_source()?)?;
    let source_seconds = started.elapsed().as_secs_f64();
    let mut cache = Vec::with_capacity(input.sessions.len().saturating_sub(1));
    for day in input.sessions.iter().take(input.sessions.len()-1) {
        let day = NaiveDate::parse_from_str(day,"%Y-%m-%d").map_err(|_| bad())?;
        let formed = crate::trend_signal_formation::prepare_day(&market,day)
            .and_then(crate::trend_signal_formation::FormationDay::compact_for_accounts)
            .map_err(|_| Error::bad("trend_native_formation_failed"))?;
        cache.push(formed);
    }
    let preparation_seconds = started.elapsed().as_secs_f64()-source_seconds;
    let retained_bars: usize = cache.iter().map(|day| day.cached_raw_bar_count()).sum();
    let mut times = Vec::new();
    for (index, job) in scope.physical_accounts.iter().enumerate() {
        let clock = Instant::now();
        input.delay = job.delay;
        input.slippage_bps = f64::from(job.slippage_bps);
        let source = input.native_source.as_mut().ok_or_else(bad)?;
        source.scenario.clone_from(&job.scenario);
        source.role = native_role_name(&job.role).into();
        let role = super::native_role(source)?;
        let book = super::replay(&input,Some((market.as_slice(),role,Some(&cache))),None)?;
        let book = serde_json::to_value(book).map_err(|_| bad())?;
        let account_seconds = clock.elapsed().as_secs_f64();
        let sink_clock = Instant::now();
        sink(index,job,book)?;
        times.push(serde_json::json!({"role":job.role,"scenario":job.scenario,
            "account_seconds":account_seconds,"sink_seconds":sink_clock.elapsed().as_secs_f64()}));
    }
    Ok(serde_json::json!({"schema":"qr-trend62-native-matrix-work-v1",
        "status":"formed_not_audited","cohort":scope.cohort,
        "original_plan_sha256":scope.original_plan_sha256,
        "original_workload_sha256":scope.original_workload_sha256,
        "physical_accounts":scope.physical_accounts.len(),"logical_accounts":scope.logical_accounts.len(),
        "sessions_per_account":input.sessions.len(),"shared_source_loads":1,
        "shared_market_formations":cache.len(),"retained_raw_bars":retained_bars,
        "retained_raw_bar_bytes_lower_bound":retained_bars * std::mem::size_of::<crate::trend_base::Bar>(),
        "initial_cash_per_account":100_000.0,
        "source_seconds":source_seconds,"formation_seconds":preparation_seconds,
        "accounts":times,"wall_seconds":started.elapsed().as_secs_f64(),
        "limitations":["engineering output requires persisted independent audit and evaluation",
                       "not signed or admitted to a service"]}))
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn sample() -> (Value,Value) {
        let mut accounts = Vec::new();
        let mut native = serde_json::Map::new();
        let mut bases = serde_json::Map::new();
        let mut equivalent = serde_json::Map::new();
        for (i, role) in ["candidate", "deployed"].into_iter().enumerate() {
            for (j, scenario) in ["cost", "delay", "normal"].into_iter().enumerate() {
                accounts.push(json!({"role":role,"cohort":"test","scenario":scenario}));
                let identity=json!({"key":i*3+j, "engine":"SignalTrend", "cost":if scenario == "cost" {2.0} else {1.0},
                    "delay":if scenario == "delay" {2} else {1}, "initial_cash":100_000.0, "fire":false, "withdrawal":false});
                native.insert(format!("{role}:{scenario}"),json!({"account_id":wire::hash(&identity).unwrap(),
                                                                  "identity":identity}));
            }
        }
        for scenario in ["cost", "delay", "normal"] {
            let alias = format!("base:candidate:{scenario}");
            accounts.push(json!({"role":"base:candidate","cohort":"test","scenario":scenario}));
            bases.insert(alias.clone(),native[&format!("deployed:{scenario}")].clone());
            equivalent.insert(alias,json!({"native_role":format!("deployed:{scenario}")}));
        }
        (Value::Array(accounts),json!({"item_id":"TREND62-CONSENSUS-TRANSFER","role_count":6,
            "unique_accounts":6,"native_accounts":native,"base_accounts":bases,"base_equivalences":equivalent}))
    }

    #[test]
    fn independent_scenarios_and_exact_declared_aliases() {
        let (accounts,workload) = sample();
        let (physical,logical) = matrix("test",&accounts,&workload).unwrap();
        assert_eq!((physical.len(),logical.len()),(6,9));
        for alias in logical.iter().filter(|x| x.role == "base:candidate") {
            assert_eq!(physical[alias.physical].role,"deployed");
            assert_eq!(physical[alias.physical].scenario,alias.scenario);
        }
        for job in physical {
            assert_eq!((job.delay,job.slippage_bps),match job.scenario.as_str() {
                "cost" => (1,10),"delay" => (2,5),"normal" => (1,5),_ => unreachable!(),
            });
        }
    }

    #[test]
    fn rejects_changed_alias_missing_role_or_duplicate_identity() {
        let (accounts,mut workload) = sample();
        workload["base_equivalences"]["base:candidate:delay"]["native_role"] = json!("deployed:normal");
        assert!(matrix("test",&accounts,&workload).is_err());
        let (mut accounts,workload) = sample();
        accounts.as_array_mut().unwrap().pop();
        assert!(matrix("test",&accounts,&workload).is_err());
        let (accounts,mut workload) = sample();
        workload["native_accounts"]["candidate:cost"]["account_id"] =
            workload["native_accounts"]["candidate:normal"]["account_id"].clone();
        assert!(matrix("test",&accounts,&workload).is_err());
    }
}
