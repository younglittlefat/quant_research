//! Register lane-independent order plans against immutable engineering inputs.
use crate::{dividend_preparation::InputArchive, error::{Error, Result}, orders_admission, plan, stock_cash_account::{FormationOrderRules, StrategyOrder},
    wire, worker_orders};
use serde_json::{json, Value};
use std::{collections::BTreeMap, fs::{self, OpenOptions}, io::{ErrorKind, Write}, path::{Path, PathBuf}, sync::Arc};

fn invalid() -> Error { Error::bad("invalid_cash_orders_preparation") }

fn canonical_input(value: &Value) -> Result<(String,worker_orders::OrderInput)> {
    let raw = wire::canonical(value)?;
    let input = worker_orders::decode_input(&wire::parse(raw.as_bytes())?)?;
    Ok((raw,input))
}

pub(crate) struct Service {
    root: PathBuf,
    release: PathBuf,
    archive: Arc<dyn InputArchive>,
    build: String,
}

fn prepared_plan(request: &Value, principal: &str, build: &str) -> Result<Value> {
    if !(wire::fields(request,&["trial_id","task_id","lane","accounts"])
        || wire::fields(request,&["trial_id","task_id","lane","accounts","admission_ref"])
        || wire::fields(request,&["trial_id","task_id","lane","accounts","admission_ref","formation_contract"])
        || wire::fields(request,&["trial_id","task_id","lane","accounts","admission_ref","formation_contract","source_execution"]))
        || !wire::token(principal) || !wire::digest(build) {
        return Err(invalid());
    }
    let accounts = request["accounts"].as_array().filter(|rows|!rows.is_empty()).ok_or_else(invalid)?;
    let mut matrix = Vec::with_capacity(accounts.len());
    for account in accounts {
        if !worker_orders::valid_binding(account) { return Err(invalid()); }
        let mut names = vec!["input_ref","orders_ref"];
        if account.get("legacy_ref").is_some() { names.push("legacy_ref"); }
        for name in names {
            if !wire::fields(&account[name],&["sha256","bytes"]) || !wire::digest(wire::text(&account[name],"sha256"))
                || account[name]["bytes"].as_u64().is_none_or(|size|size==0) { return Err(invalid()); }
        }
        matrix.push(json!({"role":account["role"],"cohort":account["cohort"],"scenario":account["scenario"]}));
    }
    plan::account_matrix(&json!(matrix),true)?;
    let mut execution = json!({"schema":worker_orders::SCHEMA,"accounts":accounts});
    let mut definition_input = json!({"schema":"qr-cash-orders-definition-v1","lane":request["lane"],"accounts":accounts});
    if let Some(reference) = request.get("admission_ref") {
        if !orders_admission::reference(reference) { return Err(invalid()); }
        execution["admission_ref"] = reference.clone();
        definition_input["admission_ref"] = reference.clone();
    }
    if let Some(contract) = request.get("formation_contract") {
        execution["formation_contract"] = contract.clone();
        definition_input["formation_contract"] = contract.clone();
    }
    if let Some(source) = request.get("source_execution") {
        execution["source_execution"] = source.clone();
        definition_input["source_execution"] = source.clone();
    }
    let definition = wire::hash(&definition_input)?;
    let value = json!({"schema":"qr-backtest-plan-v1","trial_id":request["trial_id"],"task_id":request["task_id"],
        "lane":request["lane"],"definition_sha256":definition,"plan_revision":wire::hash(&execution)?,
        "build_sha256":build,"principals":[principal],"runner":"historical","execution":execution,
        "accounts":matrix,"disclosure":"owner"});
    plan::check_plan(&value)?;
    Ok(value)
}

impl Service {
    pub(crate) fn new(root: &Path, release: &Path, archive: Arc<dyn InputArchive>, build: &str) -> Result<Self> {
        let root = root.canonicalize().map_err(|_| Error::new("unsafe_plan_directory",503))?;
        if !root.is_absolute() || !wire::digest(build) { return Err(invalid()); }
        Ok(Self { root,release:release.to_path_buf(),archive,build:build.to_owned() })
    }

    pub(crate) fn prepare(&self, raw: &[u8], principal: &str) -> Result<Value> {
        let request = wire::parse(raw)?;
        if wire::fields(&request, &["trial_id", "task_id", "lane", "accounts", "admission_sha256"]) {
            return self.prepare_admitted(&request, principal);
        }
        if !(wire::fields(&request,&["trial_id","task_id","lane","inputs","accounts"])
            || wire::fields(&request,&["trial_id","task_id","lane","inputs","accounts","admission_sha256"])) { return Err(invalid()); }
        if !["trial_id","task_id","lane"].iter().all(|key|wire::token(wire::text(&request,key))) { return Err(invalid()); }
        let inputs = request["inputs"].as_object().filter(|v|!v.is_empty()).ok_or_else(invalid)?;
        let accounts = request["accounts"].as_array().filter(|v|!v.is_empty()).ok_or_else(invalid)?;
        let admission = request.get("admission_sha256").map(|_| {
            orders_admission::read(&self.release, wire::text(&request,"admission_sha256"))
        }).transpose()?;
        let mut decoded = BTreeMap::<String,worker_orders::OrderInput>::new();
        let mut encoded = BTreeMap::<String,String>::new();
        for (name,value) in inputs {
            if !wire::token(name) { return Err(invalid()); }
            let (raw,input) = canonical_input(value)?;
            decoded.insert(name.clone(),input);
            encoded.insert(name.clone(),raw);
        }
        let mut matrix = Vec::with_capacity(accounts.len());
        for account in accounts {
            if !wire::fields(account,&["role","cohort","scenario","input_id","orders"])
                && !wire::fields(account,&["role","cohort","scenario","input_id","orders","legacy"])
                && !wire::fields(account,&["role","cohort","scenario","input_id","orders","account_identity"])
                && !wire::fields(account,&["role","cohort","scenario","input_id","orders","legacy","account_identity"]) { return Err(invalid()); }
            let input = decoded.get(wire::text(account,"input_id")).ok_or_else(invalid)?;
            let orders: Vec<StrategyOrder> = serde_json::from_value(account["orders"].clone()).map_err(|_| invalid())?;
            let legacy = if let Some(value) = account.get("legacy") {
                let raw = wire::canonical(value)?;
                Some(serde_json::from_value::<FormationOrderRules>(wire::parse(raw.as_bytes())?).map_err(|_| invalid())?)
            } else {
                None
            };
            input.validate(&orders,legacy.as_ref())?;
            matrix.push(json!({"role":account["role"],"cohort":account["cohort"],"scenario":account["scenario"]}));
        }
        plan::account_matrix(&json!(matrix),true)?;
        let mut objects = BTreeMap::new();
        let mut reference = |raw: &str| {
            let sha = wire::sha256(raw.as_bytes());
            objects.entry(sha.clone()).or_insert_with(||raw.to_owned());
            json!({"sha256":sha,"bytes":raw.len()})
        };
        let mut bindings = Vec::with_capacity(accounts.len());
        for account in accounts {
            let name = wire::text(account,"input_id");
            let raw = wire::canonical(&account["orders"])?;
            let mut binding = json!({"role":account["role"],"cohort":account["cohort"],"scenario":account["scenario"],
                "input_ref":reference(&encoded[name]),"orders_ref":reference(&raw)});
            if let Some(identity) = account.get("account_identity") { binding["account_identity"] = identity.clone(); }
            if let Some(rule) = decoded[name].rule() { binding["account_rule"] = json!(rule); }
            if let Some(value) = account.get("legacy") {
                let raw = wire::canonical(value)?;
                binding["legacy_ref"] = reference(&raw);
            }
            bindings.push(binding);
        }
        let mut frozen = json!({"trial_id":request["trial_id"],"task_id":request["task_id"],"lane":request["lane"],"accounts":bindings});
        if let Some((raw, admission)) = admission {
            frozen["admission_ref"] = json!({"sha256":wire::sha256(&raw),"bytes":raw.len()});
            if let Some(contract) = admission.get("formation_contract") { frozen["formation_contract"] = contract.clone(); }
            if let Some(source) = admission.get("source_execution") { frozen["source_execution"] = source.clone(); }
        }
        let value = prepared_plan(&frozen,principal,&self.build)?;
        if let Some((_, admission)) = orders_admission::load(&self.release, &value)? {
            for account in accounts {
                let input = &decoded[wire::text(account, "input_id")];
                orders_admission::check_end(&admission, input.last_session()?)?;
            }
        }
        for (sha,raw) in objects {
            if self.archive.put_bytes(raw.as_bytes())? != json!({"sha256":sha,"bytes":raw.len()}) {
                return Err(invalid());
            }
        }
        // Basic stock/ETF requests were validated above on the bytes just archived.
        // Formed and externally identified accounts also bind scenario/formation evidence.
        let needs_formation = value["execution"].get("admission_ref").is_some() || accounts.iter().any(|a| a.get("account_identity").is_some()) || decoded.values().any(|input| !matches!(
            input, worker_orders::OrderInput::Stock(_) | worker_orders::OrderInput::Etf(_, false)));
        self.register(&value, needs_formation)
    }

    fn prepare_admitted(&self, request: &Value, principal: &str) -> Result<Value> {
        let digest = wire::text(request, "admission_sha256");
        let (raw, admission) = orders_admission::read(&self.release, digest)?;
        let invalid = || Error::bad("invalid_research_order_admission");
        let submitted = request["accounts"].as_array().ok_or_else(invalid)?;
        let approved = admission["accounts"].as_array().ok_or_else(invalid)?;
        if submitted.len() != approved.len() { return Err(invalid()); }
        let mut orders = BTreeMap::new();
        for (account, binding) in submitted.iter().zip(approved) {
            if ["role", "cohort", "scenario"].iter().any(|key| account[*key] != binding[*key])
                || account["input_sha256"] != binding["input_ref"]["sha256"] {
                return Err(invalid());
            }
            if wire::fields(account, &["role", "cohort", "scenario", "input_sha256", "orders_ref"]) {
                if account["orders_ref"] != binding["orders_ref"] || !orders_admission::reference(&account["orders_ref"]) {
                    return Err(invalid());
                }
                continue;
            }
            if !wire::fields(account, &["role", "cohort", "scenario", "input_sha256", "orders"]) || !account["orders"].is_array() {
                return Err(invalid());
            }
            let bytes = wire::canonical(&account["orders"])?;
            let reference = &binding["orders_ref"];
            let sha = wire::sha256(bytes.as_bytes());
            if reference["sha256"] != sha || reference["bytes"] != bytes.len() {
                return Err(invalid());
            }
            orders.insert(sha, bytes);
        }
        let mut frozen = json!({"trial_id":request["trial_id"],"task_id":request["task_id"],
            "lane":request["lane"],"accounts":approved,"admission_ref":{"sha256":digest,"bytes":raw.len()}});
        if let Some(contract) = admission.get("formation_contract") { frozen["formation_contract"] = contract.clone(); }
        if let Some(source) = admission.get("source_execution") { frozen["source_execution"] = source.clone(); }
        let value = prepared_plan(&frozen, principal, &self.build)?;
        orders_admission::check(&admission, &value)?;
        for (sha, bytes) in orders {
            if self.archive.put_bytes(bytes.as_bytes())? != json!({"sha256":sha,"bytes":bytes.len()}) {
                return Err(invalid());
            }
        }
        self.register(&value, true)
    }

    fn register(&self, value: &Value, references_need_preflight: bool) -> Result<Value> {
        let file = plan::plan_filename(wire::text(&value,"trial_id"),wire::text(&value,"definition_sha256"))?;
        let target = self.root.join(file);
        let content = wire::canonical(&value)?.into_bytes();
        if target.exists() {
            let path = crate::checked_file(&target)?;
            if fs::read(path).map_err(|_| invalid())? != content { return Err(Error::new("cash_orders_plan_conflict",409)); }
        } else {
            if references_need_preflight { worker_orders::preflight(value,&self.release)?; }
            let temp = self.root.join(format!(".cash-orders-{}.tmp",uuid::Uuid::new_v4().simple()));
            let mut file = OpenOptions::new().write(true).create_new(true).open(&temp).map_err(|_| Error::unavailable())?;
            let published = (|| -> Result<()> {
                file.write_all(&content).and_then(|_|file.sync_all()).map_err(|_| Error::unavailable())?;
                drop(file);
                match fs::hard_link(&temp,&target) {
                    Ok(()) => {},
                    Err(error) if error.kind()==ErrorKind::AlreadyExists => {
                        let path = crate::checked_file(&target)?;
                        if fs::read(path).map_err(|_| invalid())? != content { return Err(Error::new("cash_orders_plan_conflict",409)); }
                    }
                    Err(_) => return Err(Error::unavailable()),
                }
                Ok(())
            })();
            let removed = fs::remove_file(&temp);
            published?;
            removed.map_err(|_| Error::unavailable())?;
        }
        let mut receipt = worker_orders::formation_status(value["execution"]["formation_contract"].is_string()
            && value["execution"]["admission_ref"].is_object());
        receipt["trial_id"] = value["trial_id"].clone();
        receipt["definition_sha256"] = value["definition_sha256"].clone();
        receipt["plan_revision"] = value["plan_revision"].clone();
        receipt["accounts"] = value["accounts"].clone();
        Ok(receipt)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn plan_is_determined_by_orders_without_a_lane_allowlist() {
        let reference = json!({"sha256":"a".repeat(64),"bytes":10});
        let mut request = json!({"trial_id":"fixture","task_id":"task","lane":"custom_lane","accounts":[
            {"role":"candidate","cohort":"continuous","scenario":"normal","input_ref":reference,"orders_ref":reference}]});
        let plan = prepared_plan(&request,"research",&"b".repeat(64)).unwrap();
        assert_eq!(plan["execution"]["schema"],worker_orders::SCHEMA);
        assert_eq!(plan["lane"],"custom_lane");
        request["accounts"][0]["legacy_ref"] = reference.clone();
        assert_ne!(prepared_plan(&request,"research",&"b".repeat(64)).unwrap()["definition_sha256"],plan["definition_sha256"]);
        request["accounts"][0].as_object_mut().unwrap().remove("legacy_ref");
        request["accounts"][0]["orders_ref"]["sha256"] = json!("c".repeat(64));
        assert_ne!(prepared_plan(&request,"research",&"b".repeat(64)).unwrap()["definition_sha256"],plan["definition_sha256"]);
    }

    #[test]
    fn registration_retry_checks_the_registered_bytes_without_reopening_market_data() {
        struct UnusedArchive;
        impl InputArchive for UnusedArchive {
            fn read(&self, _: &Value) -> Result<Vec<u8>> { panic!("unexpected archive read") }
            fn put_bytes(&self, _: &[u8]) -> Result<Value> { panic!("unexpected upload") }
        }
        let root = crate::worker_fixture::create("qr-order-registration");
        let build = "b".repeat(64);
        let service = Service::new(&root, &root, Arc::new(UnusedArchive), &build).unwrap();
        let reference = json!({"sha256":"a".repeat(64),"bytes":2});
        let request = json!({"trial_id":"fixture","task_id":"task","lane":"custom_lane","accounts":[
            {"role":"candidate","cohort":"continuous","scenario":"normal","input_ref":reference,"orders_ref":reference}]});
        let plan = prepared_plan(&request, "research", &build).unwrap();
        assert!(service.register(&plan, true).is_err());
        let target = root.join(plan::plan_filename("fixture", wire::text(&plan, "definition_sha256")).unwrap());
        fs::write(&target, wire::canonical(&plan).unwrap()).unwrap();
        assert_eq!(service.register(&plan, true).unwrap()["definition_sha256"], plan["definition_sha256"]);
        fs::write(&target, b"{}").unwrap();
        assert_eq!(service.register(&plan, true).unwrap_err().code, "cash_orders_plan_conflict");
        crate::worker_fixture::cleanup(&root, "qr-order-registration");
    }

    #[test]
    fn validation_uses_the_same_normalized_decimal_as_the_archived_input() {
        let mut value = wire::parse(include_bytes!("../examples/order-input.json")).unwrap();
        value["actions"] = wire::parse(br#"[{"event_id":"dividend","ts_code":"600000.SH",
            "record_date":"2024-01-02","ex_date":"2024-01-03","cash_per_share":0.100049999999999999,
            "share_ratio":0.0,"taxable_bonus_per_share":0.0}]"#).unwrap();
        let (raw,input) = canonical_input(&value).unwrap();
        let worker_orders::OrderInput::Stock(input) = input else { panic!("stock fixture") };
        assert_eq!(input.actions[0].cash_per_share.to_string(),"0.10005");
        let worker_orders::OrderInput::Stock(archived) = worker_orders::decode_input(&wire::parse(raw.as_bytes()).unwrap()).unwrap()
            else { panic!("stock fixture") };
        assert_eq!(archived.actions[0].cash_per_share.to_string(),input.actions[0].cash_per_share.to_string());
    }

    #[test]
    fn service_value_path_preserves_sub_ulp_market_quotes() {
        for text in ["1032669271.9999999","130449443.99999999","2083930578.0000002"] {
            let value = wire::parse(text.as_bytes()).unwrap();
            let normalized = wire::canonical(&value).unwrap();
            let decoded: f64 = serde_json::from_value(value).unwrap();
            let direct: f64 = serde_json::from_slice(text.as_bytes()).unwrap();
            let reread: f64 = serde_json::from_slice(normalized.as_bytes()).unwrap();
            let expected = text.parse::<f64>().unwrap();
            assert_eq!(decoded.to_bits(),expected.to_bits());
            assert_eq!(direct.to_bits(),expected.to_bits());
            assert_eq!(reread.to_bits(),expected.to_bits());
        }
    }
}
