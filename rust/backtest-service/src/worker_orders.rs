//! Lane-independent, frozen order submissions on the shared cash-account engine.
use crate::{
    aer_ledger_audit, error::{Error, Result}, etf_account, etf_account_tables, native_sealing, plan,
    stock_cash_account::{self, FormationOrderRules, Input, OrderSide, StrategyOrder},
    stock_cash_ledger_audit::{self, TableRef}, stock_cash_market::SourceRef, stock_cash_tables,
    wire, worker,
};
use serde_json::{json, Map, Value};
use std::{collections::{BTreeMap, BTreeSet}, fs::{self, OpenOptions}, io::Write, path::Path, sync::Arc};

pub(crate) const SCHEMA: &str = "qr-cash-orders-v1";
const ETF_RULE: &str = "etf_cash_v1";
const AUDIT: &str = "cash_orders_v1";
fn invalid() -> Error { Error::bad("invalid_cash_orders_contract") }

pub(crate) enum OrderInput {
    Stock(Input),
    Etf(etf_account::Input),
}

pub(crate) fn decode_input(value: &Value) -> Result<OrderInput> {
    if value.get("schema").is_some() {
        if !wire::fields(value,&["schema","account"]) || value["schema"] != "qr-etf-orders-v1" {
            return Err(invalid());
        }
        Ok(OrderInput::Etf(serde_json::from_value(value["account"].clone()).map_err(|_| invalid())?))
    } else {
        Ok(OrderInput::Stock(serde_json::from_value(value.clone()).map_err(|_| invalid())?))
    }
}

fn etf_requests(orders: &[StrategyOrder]) -> Result<Vec<etf_account::OrderRequest<'_>>> {
    orders.iter().map(|order| {
        if order.quantity <= 0 { return Err(invalid()); }
        Ok(etf_account::OrderRequest {
            trade_date:&order.trade_date, ts_code:&order.ts_code,
            quantity:if order.side == OrderSide::Buy { order.quantity } else { -order.quantity },
            limit_price:order.price.limit(),
        })
    }).collect()
}

impl OrderInput {
    pub(crate) fn rule(&self) -> Option<&'static str> {
        match self { Self::Stock(_) => None, Self::Etf(_) => Some(ETF_RULE) }
    }

    pub(crate) fn validate(&self, orders: &[StrategyOrder], legacy: Option<&FormationOrderRules>) -> Result<()> {
        match (self,legacy) {
            (Self::Stock(input),Some(rules)) => stock_cash_account::validate_orders_with_formation(input,orders,rules).map_err(|_| invalid()),
            (Self::Stock(input),None) => stock_cash_account::validate_orders(input,orders).map_err(|_| invalid()),
            (Self::Etf(input),None) => etf_account::validate_orders(input,&etf_requests(orders)?).map_err(|_| invalid()),
            (Self::Etf(_),Some(_)) => Err(invalid()),
        }
    }
}

pub(crate) fn valid_binding(value: &Value) -> bool {
    match (value.get("account_rule"),value.get("legacy_ref")) {
        (None,None) => wire::fields(value,&["role","cohort","scenario","input_ref","orders_ref"]),
        (None,Some(_)) => wire::fields(value,&["role","cohort","scenario","input_ref","orders_ref","legacy_ref"]),
        (Some(rule),None) => rule == ETF_RULE && wire::fields(value,&["role","cohort","scenario","input_ref","orders_ref","account_rule"]),
        _ => false,
    }
}
fn qualification() -> Value {
    json!({"schema":"qr-backtest-qualification-v1","basis":"strategy_declared_orders",
        "production_adoption_certified":false,"live_opening_tradability_certified":false,
        "market_data_provenance_certified":false})
}

pub(crate) fn supports(plan: &Value) -> bool {
    plan["runner"] == "historical" && plan["execution"]["schema"] == SCHEMA
}

fn read_object(root: &Path, reference: &Value) -> Result<Vec<u8>> {
    let member: SourceRef = serde_json::from_value(reference.clone()).map_err(|_| invalid())?;
    let digest = &member.sha256;
    if !wire::digest(digest) || member.bytes == 0 { return Err(invalid()); }
    let path = root.join("quant_research").join("objects").join("sha256")
        .join(&digest[..2]).join(&digest[2..4]).join(digest);
    match fs::symlink_metadata(&path) {
        Ok(_) => {},
        Err(error) if error.kind() == std::io::ErrorKind::NotFound && path.parent().is_some_and(|p|p.is_dir()) =>
            return Err(Error::bad("cash_orders_source_missing")),
        Err(_) => return Err(Error::new("cash_orders_source_unavailable",503)),
    }
    let path = crate::checked_file(&path)?;
    if !path.starts_with(root) { return Err(invalid()); }
    let raw = fs::read(path).map_err(|_| Error::new("cash_orders_source_unavailable",503))?;
    if raw.len() != member.bytes || wire::sha256(&raw) != *digest { return Err(Error::bad("cash_orders_source_differs")); }
    Ok(raw)
}

struct Account {
    row: Value,
    input: Arc<OrderInput>,
    orders: Arc<Vec<StrategyOrder>>,
    input_raw: Arc<Vec<u8>>,
    orders_raw: Arc<Vec<u8>>,
    legacy: Option<(Arc<Vec<u8>>,Arc<FormationOrderRules>)>,
    id: String,
}

struct Prepared { plan_sha256: String, accounts: Vec<Account> }

fn account_id(plan: &Value, binding: &Value) -> Result<String> {
    let row = json!({"role":binding["role"],"cohort":binding["cohort"],"scenario":binding["scenario"]});
    let mut identity = json!({"schema":"qr-cash-orders-account-v1","plan_sha256":wire::hash(plan)?,
        "build_sha256":plan["build_sha256"],"account":row,"input_ref":binding["input_ref"],"orders_ref":binding["orders_ref"]});
    if let Some(reference) = binding.get("legacy_ref") { identity["legacy_ref"] = reference.clone(); }
    if let Some(rule) = binding.get("account_rule") { identity["account_rule"] = rule.clone(); }
    wire::hash(&identity)
}

fn prepare(plan: &Value, release: &Path) -> Result<Prepared> {
    if !supports(plan) { return Err(invalid()); }
    plan::check_plan(plan)?;
    let installed = crate::checked_file(&release.join("installation.json"))?;
    let settings = wire::parse(&fs::read(installed).map_err(|_| invalid())?)?;
    let root = Path::new(wire::text(&settings,"archive_root"));
    if !root.is_absolute() || settings["environment"] != "engineering" { return Err(invalid()); }
    let root = root.canonicalize().map_err(|_| Error::new("cash_orders_source_unavailable",503))?;
    let declared = plan::account_matrix(&plan["accounts"],true)?;
    let bindings = plan["execution"]["accounts"].as_array().filter(|a|a.len()==declared.len()).ok_or_else(invalid)?;
    let mut seen = BTreeSet::new();
    let mut inputs = BTreeMap::<String,(Arc<Vec<u8>>,Arc<OrderInput>)>::new();
    let mut orders = BTreeMap::<String,(Arc<Vec<u8>>,Arc<Vec<StrategyOrder>>)>::new();
    let mut legacy = BTreeMap::<String,(Arc<Vec<u8>>,Arc<FormationOrderRules>)>::new();
    let mut accounts = Vec::with_capacity(bindings.len());
    let plan_sha256 = wire::hash(plan)?;
    for binding in bindings {
        if !valid_binding(binding) { return Err(invalid()); }
        let keys = ["role","cohort","scenario"];
        let tuple = keys.map(|key| wire::text(binding,key).to_owned());
        if !declared.contains(&(tuple[0].clone(),tuple[1].clone(),tuple[2].clone())) || !seen.insert(tuple.clone()) {
            return Err(invalid());
        }
        let input_ref = &binding["input_ref"];
        let order_ref = &binding["orders_ref"];
        let input_meta: SourceRef = serde_json::from_value(input_ref.clone()).map_err(|_| invalid())?;
        let order_meta: SourceRef = serde_json::from_value(order_ref.clone()).map_err(|_| invalid())?;
        let input_hash = input_meta.sha256;
        let order_hash = order_meta.sha256;
        if !inputs.contains_key(&input_hash) {
            let raw = read_object(&root,input_ref)?;
            let input = decode_input(&wire::parse(&raw)?)?;
            inputs.insert(input_hash.clone(),(Arc::new(raw),Arc::new(input)));
        }
        if !orders.contains_key(&order_hash) {
            let raw = read_object(&root,order_ref)?;
            let list = serde_json::from_value::<Vec<StrategyOrder>>(wire::parse(&raw)?).map_err(|_| invalid())?;
            orders.insert(order_hash.clone(),(Arc::new(raw),Arc::new(list)));
        }
        let (input_raw,input) = inputs.get(&input_hash).ok_or_else(invalid)?;
        let (orders_raw,orders) = orders.get(&order_hash).ok_or_else(invalid)?;
        if input_raw.len() != input_meta.bytes || orders_raw.len() != order_meta.bytes { return Err(invalid()); }
        let input = input.clone();
        let orders = orders.clone();
        if binding.get("account_rule").and_then(Value::as_str) != input.rule() { return Err(invalid()); }
        let formation = if let Some(reference) = binding.get("legacy_ref") {
            let meta: SourceRef = serde_json::from_value(reference.clone()).map_err(|_| invalid())?;
            if !legacy.contains_key(&meta.sha256) {
                let raw = read_object(&root,reference)?;
                let rules = serde_json::from_value::<FormationOrderRules>(wire::parse(&raw)?).map_err(|_| invalid())?;
                legacy.insert(meta.sha256.clone(),(Arc::new(raw),Arc::new(rules)));
            }
            let (raw,rules) = legacy.get(&meta.sha256).ok_or_else(invalid)?;
            if raw.len() != meta.bytes { return Err(invalid()); }
            Some((raw.clone(),rules.clone()))
        } else {
            None
        };
        input.validate(&orders,formation.as_ref().map(|(_,rules)| rules.as_ref()))?;
        let row = json!({"role":tuple[0],"cohort":tuple[1],"scenario":tuple[2]});
        let id = account_id(plan,binding)?;
        accounts.push(Account { row,input,orders,input_raw:input_raw.clone(),orders_raw:orders_raw.clone(),legacy:formation,id });
    }
    Ok(Prepared { plan_sha256,accounts })
}

pub(crate) fn preflight(plan: &Value, release: &Path) -> Result<Value> {
    prepare(plan,release)?;
    Ok(json!({"schema":"qr-cash-orders-origin-v1","plan_sha256":wire::hash(plan)?}))
}

fn create(path: &Path, bytes: &[u8]) -> Result<Value> {
    let mut out = OpenOptions::new().write(true).create_new(true).open(path).map_err(|_| invalid())?;
    out.write_all(bytes).map_err(|_| invalid())?;
    Ok(json!({"sha256":wire::sha256(bytes),"bytes":bytes.len()}))
}

fn expected_tables(input: &OrderInput) -> BTreeSet<&'static str> {
    match input {
        OrderInput::Stock(input) => {
            let mut names = BTreeSet::from(["daily_equity","orders","targets","positions","accounting","corporate_actions","tax_ledger"]);
            if input.dividend_income { names.insert("corporate_action_issues"); }
            if input.share_exchange.is_some() { names.insert("share_exchange_ledger"); }
            names
        }
        OrderInput::Etf(_) => BTreeSet::from(["daily_equity","order_ledger","holding_ledger","corporate_action_ledger","dividend_entitlements"]),
    }
}

pub(crate) fn replay(plan: &Value, release: &Path, origin: &Value, output: &Path) -> Result<Value> {
    if origin["schema"] != "qr-cash-orders-origin-v1" || origin["plan_sha256"] != wire::hash(plan)?
        || !wire::fields(origin,&["schema","plan_sha256"]) { return Err(invalid()); }
    let prepared = prepare(plan,release)?;
    let mut rows = Vec::with_capacity(prepared.accounts.len());
    for account in &prepared.accounts {
        let folder = output.join(&account.id);
        fs::create_dir(&folder).map_err(|_| invalid())?;
        let files = match account.input.as_ref() {
            OrderInput::Stock(input) => {
                let book = match &account.legacy {
                    Some((_,rules)) => stock_cash_account::replay_orders_with_formation(input,&account.orders,rules),
                    None => stock_cash_account::replay_orders(input,&account.orders),
                }.map_err(|_| Error::bad("cash_orders_replay_failed"))?;
                stock_cash_tables::encode_book(&book,false).map_err(|_| invalid())?
            }
            OrderInput::Etf(input) => {
                let book = etf_account::replay_orders(input,&etf_requests(&account.orders)?)
                    .map_err(|_| Error::bad("cash_orders_replay_failed"))?;
                etf_account_tables::encode_order_book(&book).map_err(|_| invalid())?
            }
        };
        if files.keys().copied().collect::<BTreeSet<_>>() != expected_tables(&account.input) { return Err(invalid()); }
        let mut refs = Map::new();
        for (name,bytes) in files { refs.insert(name.to_owned(),create(&folder.join(format!("{name}.parquet")),&bytes)?); }
        rows.push(json!({"account":account.row,"computation_id":account.id,"tables":refs}));
    }
    Ok(json!({"schema":"qr-cash-orders-replay-v1","plan_sha256":prepared.plan_sha256,"accounts":rows}))
}

pub(crate) fn audit(packet: &Value, release: &Path, source: &Path, destination: &Path) -> Result<(Value,Value)> {
    let plan = &packet["plan"];
    if packet["origin"] != json!({"schema":"qr-cash-orders-origin-v1","plan_sha256":wire::hash(plan)?})
        || worker::evidence_files(source)? != packet["replay_files"] { return Err(invalid()); }
    let prepared = prepare(plan,release)?;
    let receipt = &packet["replay_receipt"];
    if receipt["schema"] != "qr-cash-orders-replay-v1" || receipt["plan_sha256"] != prepared.plan_sha256 { return Err(invalid()); }
    let rows = receipt["accounts"].as_array().filter(|a|a.len()==prepared.accounts.len()).ok_or_else(invalid)?;
    let bindings = plan["execution"]["accounts"].as_array().filter(|a|a.len()==prepared.accounts.len()).ok_or_else(invalid)?;
    let mut signed = Vec::new();
    let mut audits = Vec::new();
    let mut copied_inputs = BTreeSet::new();
    fs::create_dir(destination.join("inputs")).map_err(|_| invalid())?;
    for ((account,row),binding) in prepared.accounts.iter().zip(rows).zip(bindings) {
        if row["account"] != account.row || row["computation_id"] != account.id { return Err(invalid()); }
        let refs = row["tables"].as_object().ok_or_else(invalid)?;
        if refs.keys().map(String::as_str).collect::<BTreeSet<_>>() != expected_tables(&account.input) { return Err(invalid()); }
        let mut tables = BTreeMap::new();
        for (name, reference) in refs {
            let relative = format!("{}/{}.parquet",account.id,name);
            if packet["replay_files"][relative.as_str()] != *reference { return Err(invalid()); }
            tables.insert(name.clone(),serde_json::from_value::<TableRef>(reference.clone()).map_err(|_| invalid())?);
        }
        let audit = match account.input.as_ref() {
            OrderInput::Stock(input) => {
                let result = match &account.legacy {
                    Some((_,rules)) => stock_cash_ledger_audit::audit_orders_with_formation(input,&account.orders,rules,&source.join(&account.id),&tables),
                    None => stock_cash_ledger_audit::audit_orders(input,&account.orders,&source.join(&account.id),&tables),
                }.map_err(|error| Error::bad(error.code))?;
                serde_json::to_value(result).map_err(|_| invalid())?
            }
            OrderInput::Etf(input) => aer_ledger_audit::audit_orders(input,&etf_requests(&account.orders)?,&source.join(&account.id),&row["tables"])
                .map_err(Error::bad)?,
        };
        let folder = destination.join(&account.id);
        fs::create_dir(&folder).map_err(|_| invalid())?;
        let mut evidence = Vec::new();
        let mut sources = vec![(&binding["input_ref"],&account.input_raw),(&binding["orders_ref"],&account.orders_raw)];
        if let Some((raw,_)) = &account.legacy { sources.push((&binding["legacy_ref"],raw)); }
        for (reference,raw) in sources {
            let sha = wire::text(reference,"sha256");
            let name = format!("inputs/{sha}.json");
            if copied_inputs.insert(name.clone()) { create(&destination.join(&name),raw)?; }
            if !evidence.contains(&name) { evidence.push(name); }
        }
        for (name, reference) in refs {
            let file = format!("{name}.parquet");
            let raw = fs::read(source.join(&account.id).join(&file)).map_err(|_| invalid())?;
            if reference["sha256"] != wire::sha256(&raw) || reference["bytes"] != raw.len() { return Err(invalid()); }
            create(&folder.join(&file),&raw)?;
            evidence.push(format!("{}/{file}",account.id));
        }
        create(&folder.join("audit.json"),wire::canonical(&audit)?.as_bytes())?;
        evidence.push(format!("{}/audit.json",account.id));
        let mut signed_row = account.row.clone();
        signed_row["computation_id"] = json!(account.id);
        signed_row["evidence"] = json!(evidence);
        signed.push(signed_row);
        audits.push(json!({"account":account.row,"computation_id":account.id,"audit":audit,
            "tables":refs.keys().collect::<Vec<_>>() }));
    }
    if worker::evidence_files(source)? != packet["replay_files"] { return Err(Error::bad("verified_evidence_changed")); }
    let report = json!({"audit_version":AUDIT,"accounts":signed,"account_audits":audits,
        "evaluation":{"scope":"strategy_orders_engineering","qualification":qualification(),
            "stress_reference":{"schema":"qr-advisory-stress-v1","purpose":"research_reference_only",
                "status":"unavailable","reason":"This order-stream interface does not calculate advisory stress assessments."}}});
    let files = worker::evidence_files(destination)?;
    check_delivery(plan,&report,&files)?;
    Ok((report,files))
}

pub(crate) fn check_delivery(plan: &Value, report: &Value, files: &Value) -> Result<()> {
    worker::checked_audit(plan,report)?;
    worker::checked_audit_files(report,files)?;
    native_sealing::validate_stress_reference(&plan["accounts"],&report["evaluation"]["stress_reference"])?;
    let rows = report["accounts"].as_array().ok_or_else(invalid)?;
    let audits = report["account_audits"].as_array().filter(|a|a.len()==rows.len()).ok_or_else(invalid)?;
    let bindings = plan["execution"]["accounts"].as_array().filter(|a|a.len()==rows.len()).ok_or_else(invalid)?;
    let mut names = BTreeSet::new();
    for ((row,audit),binding) in rows.iter().zip(audits).zip(bindings) {
        let id = wire::text(row,"computation_id");
        if id != account_id(plan,binding)? || audit["computation_id"] != id || audit["audit"]["status"] != "passed"
            || ["role","cohort","scenario"].iter().any(|key|audit["account"][*key] != row[*key] || row[*key] != binding[*key]) {
            return Err(invalid());
        }
        let evidence = row["evidence"].as_array().ok_or_else(invalid)?;
        let tables = audit["tables"].as_array().ok_or_else(invalid)?;
        if !valid_binding(binding) { return Err(invalid()); }
        let actual_tables = tables.iter().map(|name|name.as_str().ok_or_else(invalid))
            .collect::<Result<BTreeSet<_>>>()?;
        let (required,allowed) = if binding.get("account_rule").is_some() {
            let names = BTreeSet::from(["daily_equity","order_ledger","holding_ledger","corporate_action_ledger","dividend_entitlements"]);
            (names.clone(),names)
        } else {
            (BTreeSet::from(["daily_equity","orders","targets","positions","accounting","corporate_actions","tax_ledger"]),
             BTreeSet::from(["daily_equity","orders","targets","positions","accounting","corporate_actions","tax_ledger",
                 "corporate_action_issues","share_exchange_ledger"]))
        };
        if actual_tables.len() != tables.len() || !required.is_subset(&actual_tables) || !actual_tables.is_subset(&allowed) {
            return Err(invalid());
        }
        let mut expected = BTreeSet::from([format!("{id}/audit.json")]);
        let mut sources = vec![&binding["input_ref"],&binding["orders_ref"]];
        if let Some(reference) = binding.get("legacy_ref") { sources.push(reference); }
        for reference in sources {
            let sha = wire::text(reference,"sha256");
            if !wire::digest(sha) { return Err(invalid()); }
            let name = format!("inputs/{sha}.json");
            if files[name.as_str()] != *reference { return Err(invalid()); }
            expected.insert(name);
        }
        for name in tables {
            let name = name.as_str().ok_or_else(invalid)?;
            expected.insert(format!("{id}/{name}.parquet"));
        }
        let actual = evidence.iter().map(|name|name.as_str().map(str::to_owned).ok_or_else(invalid))
            .collect::<Result<BTreeSet<_>>>()?;
        if actual != expected || actual.len() != evidence.len() { return Err(invalid()); }
        for name in evidence { names.insert(name.as_str().ok_or_else(invalid)?.to_owned()); }
        let key = format!("{id}/audit.json");
        let raw = wire::canonical(&audit["audit"])?;
        if files[key.as_str()]["sha256"] != wire::sha256(raw.as_bytes()) || files[key.as_str()]["bytes"] != raw.len() {
            return Err(invalid());
        }
    }
    if !supports(plan) || report["audit_version"] != AUDIT
        || report["evaluation"]["scope"] != "strategy_orders_engineering"
        || report["evaluation"]["qualification"] != qualification()
        || files.as_object().is_none_or(|m|m.keys().ne(names.iter())) { return Err(invalid()); }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn strategy_orders_use_one_shared_lane_independent_worker() {
        let root = crate::worker_fixture::create("cash-orders-worker");
        let archive = root.join("archive");
        let release = root.join("release");
        let source = root.join("replay");
        let destination = root.join("audit");
        for dir in [&archive,&release,&source,&destination] { fs::create_dir(dir).unwrap(); }
        let archive = archive.canonicalize().unwrap();
        create(&release.join("installation.json"),wire::canonical(&json!({"environment":"engineering","archive_root":archive})).unwrap().as_bytes()).unwrap();
        let put = |value:Value| {
            let raw = wire::canonical(&value).unwrap().into_bytes();
            let sha = wire::sha256(&raw);
            let path = archive.join("quant_research").join("objects").join("sha256").join(&sha[..2]).join(&sha[2..4]).join(&sha);
            fs::create_dir_all(path.parent().unwrap()).unwrap();
            fs::write(path,&raw).unwrap();
            json!({"sha256":sha,"bytes":raw.len()})
        };
        let quote = json!({"open":10.0,"close":10.0,"pre_close":10.0,"volume":9000.0,
            "adv20":200000.0,"up_limit":11.0,"down_limit":9.0});
        let input = put(json!({"sessions":["2024-01-01","2024-01-02","2024-01-03","2024-01-04"],
            "codes":["600000.SH"],"stocks":["600000.SH"],"quotes":[[quote],[quote],[quote],[quote]],
            "actions":[],"action_issues":[],"suspensions":[],"delisted":{},"pauses":{},
            "targets":[],"policy":"formation","start":"2024-01-02","end":"2024-01-04",
            "execution_units":"a_share_board_v1","initial_cash":10000.0,"cost_multiple":1.0,
            "delay":0,"dividend_income":false,"withdrawal":false,"slippage_bps":0.0}));
        let candidate = put(json!([
            {"trade_date":"2024-01-02","ts_code":"600000.SH","side":"buy","quantity":100,"price":{"rule":"market_open"}},
            {"trade_date":"2024-01-03","ts_code":"600000.SH","side":"sell","quantity":100,"price":{"rule":"open_limit","limit_price":9.9}}
        ]));
        let legacy = put(json!({"schema":"qr-legacy-formation-v1","source_sha256":"a".repeat(64),
            "formation_delay":1,"targets":[
                {"formation_date":"2024-01-01","ts_code":"600000.SH","target_weight":0.2},
                {"formation_date":"2024-01-02","ts_code":"600000.SH","target_weight":0.0}]}));
        let base = put(json!([]));
        let etf = put(json!({"schema":"qr-etf-orders-v1","account":{
            "sessions":["2024-01-03"],"codes":["510300.SH"],
            "quotes":[[{"open":4.0,"close":4.0,"pre_close":4.0,"volume":10000.0}]],
            "dividends":[],"cost_bps":5,"item_id":"etf-fixture","initial_cash":2000.0}}));
        let etf_orders = put(json!([{"trade_date":"2024-01-03","ts_code":"510300.SH","side":"buy",
            "quantity":100,"price":{"rule":"market_open"}}]));
        let roles = json!([{"role":"candidate","cohort":"continuous","scenario":"normal"},
            {"role":"base","cohort":"continuous","scenario":"normal"},
            {"role":"etf","cohort":"continuous","scenario":"normal"}]);
        let bindings = json!([{"role":"candidate","cohort":"continuous","scenario":"normal","input_ref":input,"orders_ref":candidate,"legacy_ref":legacy},
            {"role":"base","cohort":"continuous","scenario":"normal","input_ref":input,"orders_ref":base},
            {"role":"etf","cohort":"continuous","scenario":"normal","input_ref":etf,"orders_ref":etf_orders,"account_rule":ETF_RULE}]);
        let plan = json!({"schema":"qr-backtest-plan-v1","trial_id":"orders-fixture","task_id":"task","lane":"custom_lane",
            "definition_sha256":"a".repeat(64),"plan_revision":"b".repeat(64),"build_sha256":"c".repeat(64),
            "principals":["research"],"runner":"historical","execution":{"schema":SCHEMA,"accounts":bindings},
            "accounts":roles,"disclosure":"owner"});
        let origin = preflight(&plan,&release).unwrap();
        let receipt = replay(&plan,&release,&origin,&source).unwrap();
        let packet = json!({"plan":plan,"origin":origin,"replay_receipt":receipt,"replay_files":worker::evidence_files(&source).unwrap()});
        let (report,files) = audit(&packet,&release,&source,&destination).unwrap();
        assert_eq!(report["accounts"].as_array().unwrap().len(),3);
        assert!(report["account_audits"].as_array().unwrap().iter().all(|v|v["audit"]["status"] == "passed"));
        let etf_id = report["accounts"][2]["computation_id"].as_str().unwrap();
        let etf_rows = aer_ledger_audit::table(&source.join(etf_id),&packet["replay_receipt"]["accounts"][2]["tables"],"order_ledger").unwrap();
        assert_eq!(etf_rows[0]["filled_shares"],100);
        assert!((etf_rows[0]["commission_cny"].as_f64().unwrap()-5.08).abs() < 1e-9);
        assert!((etf_rows[0]["cash_after"].as_f64().unwrap()-1594.92).abs() < 1e-9);
        let mut changed = report.clone();
        changed["accounts"][0]["computation_id"] = json!("0".repeat(64));
        assert!(check_delivery(&plan,&changed,&files).is_err());
        let mut changed = report.clone();
        changed["evaluation"]["qualification"]["production_adoption_certified"] = json!(true);
        assert!(check_delivery(&plan,&changed,&files).is_err());
        let mut changed = files.clone();
        let input_path = format!("inputs/{}.json",plan["execution"]["accounts"][0]["input_ref"]["sha256"].as_str().unwrap());
        changed[input_path.as_str()]["sha256"] = json!("0".repeat(64));
        assert!(check_delivery(&plan,&report,&changed).is_err());
        let mut changed = plan.clone();
        changed["execution"]["accounts"][0]["legacy_ref"]["sha256"] = json!("d".repeat(64));
        assert!(check_delivery(&changed,&report,&files).is_err());
        let mut changed = plan.clone();
        changed["execution"]["accounts"][2].as_object_mut().unwrap().remove("account_rule");
        assert!(preflight(&changed,&release).is_err());
        crate::worker_fixture::cleanup(&root,"cash-orders-worker");
    }
}
