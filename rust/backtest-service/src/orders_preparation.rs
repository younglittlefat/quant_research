//! Register lane-independent order plans against immutable engineering inputs.
use crate::{dividend_preparation::InputArchive, error::{Error, Result}, plan, stock_cash_account::{self, Input, StrategyOrder},
    wire, worker_orders};
use serde_json::{json, Value};
use std::{collections::BTreeMap, fs::{self, OpenOptions}, io::{ErrorKind, Write}, path::{Path, PathBuf}, sync::Arc};

fn invalid() -> Error { Error::bad("invalid_cash_orders_preparation") }

fn canonical_input(value: &Value) -> Result<(String,Input)> {
    let raw = wire::canonical(value)?;
    let input = serde_json::from_value(wire::parse(raw.as_bytes())?).map_err(|_| invalid())?;
    Ok((raw,input))
}

pub(crate) struct Service {
    root: PathBuf,
    release: PathBuf,
    archive: Arc<dyn InputArchive>,
    build: String,
}

fn prepared_plan(request: &Value, principal: &str, build: &str) -> Result<Value> {
    if !wire::fields(request,&["trial_id","task_id","lane","accounts"]) || !wire::token(principal) || !wire::digest(build) {
        return Err(invalid());
    }
    let accounts = request["accounts"].as_array().filter(|rows|!rows.is_empty()).ok_or_else(invalid)?;
    let mut matrix = Vec::with_capacity(accounts.len());
    for account in accounts {
        if !wire::fields(account,&["role","cohort","scenario","input_ref","orders_ref"]) { return Err(invalid()); }
        for name in ["input_ref","orders_ref"] {
            if !wire::fields(&account[name],&["sha256","bytes"]) || !wire::digest(wire::text(&account[name],"sha256"))
                || account[name]["bytes"].as_u64().is_none_or(|size|size==0) { return Err(invalid()); }
        }
        matrix.push(json!({"role":account["role"],"cohort":account["cohort"],"scenario":account["scenario"]}));
    }
    plan::account_matrix(&json!(matrix),true)?;
    let execution = json!({"schema":worker_orders::SCHEMA,"accounts":accounts});
    let definition = wire::hash(&json!({"schema":"qr-cash-orders-definition-v1","lane":request["lane"],"accounts":accounts}))?;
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
        if !wire::fields(&request,&["trial_id","task_id","lane","inputs","accounts"]) { return Err(invalid()); }
        if !["trial_id","task_id","lane"].iter().all(|key|wire::token(wire::text(&request,key))) { return Err(invalid()); }
        let inputs = request["inputs"].as_object().filter(|v|!v.is_empty()).ok_or_else(invalid)?;
        let accounts = request["accounts"].as_array().filter(|v|!v.is_empty()).ok_or_else(invalid)?;
        let mut decoded = BTreeMap::<String,Input>::new();
        let mut encoded = BTreeMap::<String,String>::new();
        for (name,value) in inputs {
            if !wire::token(name) { return Err(invalid()); }
            let (raw,input) = canonical_input(value)?;
            decoded.insert(name.clone(),input);
            encoded.insert(name.clone(),raw);
        }
        let mut matrix = Vec::with_capacity(accounts.len());
        for account in accounts {
            if !wire::fields(account,&["role","cohort","scenario","input_id","orders"]) { return Err(invalid()); }
            let input = decoded.get(wire::text(account,"input_id")).ok_or_else(invalid)?;
            let orders: Vec<StrategyOrder> = serde_json::from_value(account["orders"].clone()).map_err(|_| invalid())?;
            stock_cash_account::validate_orders(input,&orders).map_err(|_| invalid())?;
            matrix.push(json!({"role":account["role"],"cohort":account["cohort"],"scenario":account["scenario"]}));
        }
        plan::account_matrix(&json!(matrix),true)?;
        let mut input_refs = BTreeMap::<String,Value>::new();
        let mut order_refs = BTreeMap::<String,Value>::new();
        let mut bindings = Vec::with_capacity(accounts.len());
        for account in accounts {
            let name = wire::text(account,"input_id");
            if !input_refs.contains_key(name) {
                input_refs.insert(name.to_owned(),self.archive.put_bytes(encoded[name].as_bytes())?);
            }
            let raw = wire::canonical(&account["orders"])?;
            let sha = wire::sha256(raw.as_bytes());
            if !order_refs.contains_key(&sha) { order_refs.insert(sha.clone(),self.archive.put_bytes(raw.as_bytes())?); }
            bindings.push(json!({"role":account["role"],"cohort":account["cohort"],"scenario":account["scenario"],
                "input_ref":input_refs[name],"orders_ref":order_refs[&sha]}));
        }
        let frozen = json!({"trial_id":request["trial_id"],"task_id":request["task_id"],"lane":request["lane"],"accounts":bindings});
        let value = prepared_plan(&frozen,principal,&self.build)?;
        worker_orders::preflight(&value,&self.release)?;
        let file = plan::plan_filename(wire::text(&value,"trial_id"),wire::text(&value,"definition_sha256"))?;
        let target = self.root.join(file);
        let content = wire::canonical(&value)?.into_bytes();
        if target.exists() {
            let path = crate::checked_file(&target)?;
            if fs::read(path).map_err(|_| invalid())? != content { return Err(Error::new("cash_orders_plan_conflict",409)); }
        } else {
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
        Ok(json!({"trial_id":value["trial_id"],"definition_sha256":value["definition_sha256"],
            "plan_revision":value["plan_revision"],"accounts":value["accounts"]}))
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
        request["accounts"][0]["orders_ref"]["sha256"] = json!("c".repeat(64));
        assert_ne!(prepared_plan(&request,"research",&"b".repeat(64)).unwrap()["definition_sha256"],plan["definition_sha256"]);
    }

    #[test]
    fn validation_uses_the_same_normalized_decimal_as_the_archived_input() {
        let mut value = wire::parse(include_bytes!("../examples/order-input.json")).unwrap();
        value["actions"] = wire::parse(br#"[{"event_id":"dividend","ts_code":"600000.SH",
            "record_date":"2024-01-02","ex_date":"2024-01-03","cash_per_share":0.100049999999999999,
            "share_ratio":0.0,"taxable_bonus_per_share":0.0}]"#).unwrap();
        let (raw,input) = canonical_input(&value).unwrap();
        assert_eq!(input.actions[0].cash_per_share.to_string(),"0.10005");
        let archived: Input = serde_json::from_value(wire::parse(raw.as_bytes()).unwrap()).unwrap();
        assert_eq!(archived.actions[0].cash_per_share.to_string(),input.actions[0].cash_per_share.to_string());
    }
}
