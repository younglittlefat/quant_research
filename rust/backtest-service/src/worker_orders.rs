//! Lane-independent, frozen order submissions on the shared cash-account engine.
use crate::{
    aer_ledger_audit, error::{Error, Result}, etf_account, etf_account_tables, native_sealing, orders_admission, plan,
    resource_governor, stock_cash_account::{self, FormationOrderRules, Input, OrderSide, StrategyOrder},
    stock_cash_ledger_audit::{self, TableRef}, stock_cash_market::SourceRef, stock_cash_tables,
    wire, worker,
};
use serde_json::{json, Map, Value};
use crate::trend_replay;
#[derive(Default)]
pub(crate) struct MarketCache {
    etf: trend_replay::MarketCache,
    stocks: crate::stock_shared_market::Cache,
}

use std::{collections::{BTreeMap, BTreeSet}, fs::{self, OpenOptions}, io::Write, path::Path, sync::Arc};
use parquet::file::reader::{FileReader, SerializedFileReader};

pub(crate) const SCHEMA: &str = "qr-cash-orders-v1";
const ETF_RULE: &str = "etf_cash_v1";
const FORMED_ETF_RULE: &str = "etf_formed_cash_v1";
const TREND_STOCK_RULE: &str = "trend_stock_round_v1";
const FORMED_STOCK_RULE: &str = "stock_formed_cash_v1";
const OBSERVED_TREND_RULE: &str = "trend_observed_open_v1";
const TREND_TABLES: [&str; 8] = ["daily_equity", "daily_account", "fills", "positions", "corporate_actions",
    "execution_contract", "decisions", "targets"];
const AUDIT: &str = "cash_orders_v1";
const TREND_COST_AUDIT: &str = "trend_round_live_daily_cost_v1";
const TREND_COST_POLICY: &str = "trend_live_daily_20261204";
fn invalid() -> Error { Error::bad("invalid_cash_orders_contract") }

pub(crate) enum OrderInput {
    Stock(Input),
    FormedStock(Input),
    Etf(etf_account::Input, bool),
    ObservedTrend(crate::trend_replay::ObservedOrders),
}

fn decode_formed_stock(raw: &[u8]) -> Result<OrderInput> {
    #[derive(serde::Deserialize)]
    #[serde(deny_unknown_fields)]
    struct FormedStockInput {
        schema: String,
        account: Input,
    }

    let input: FormedStockInput = serde_json::from_slice(raw).map_err(|_| invalid())?;
    if input.schema != "qr-stock-formed-orders-v1" {
        return Err(invalid());
    }
    Ok(OrderInput::FormedStock(input.account))
}

pub(crate) fn decode_input(value: &Value) -> Result<OrderInput> {
    if value.get("schema").is_some() {
        if wire::fields(value, &["schema", "account"]) && value["schema"] == "qr-stock-formed-orders-v1" {
            return Ok(OrderInput::FormedStock(serde_json::from_value(value["account"].clone()).map_err(|_| invalid())?));
        }
        if wire::fields(value, &["schema", "account"]) && value["schema"] == "qr-trend-orders-v1" {
            return Ok(OrderInput::ObservedTrend(crate::trend_replay::ObservedOrders::decode(value["account"].clone())?));
        }
        if !wire::fields(value,&["schema","account"])
            || !matches!(value["schema"].as_str(), Some("qr-etf-orders-v1" | "qr-etf-formed-orders-v1")) {
            return Err(invalid());
        }
        Ok(OrderInput::Etf(serde_json::from_value(value["account"].clone()).map_err(|_| invalid())?,
            value["schema"] == "qr-etf-formed-orders-v1"))
    } else {
        Ok(OrderInput::Stock(serde_json::from_value(value.clone()).map_err(|_| invalid())?))
    }
}

pub(crate) fn form_target_orders(bytes: &[u8]) -> Result<Vec<StrategyOrder>> {
    let value = wire::parse(bytes)?;
    if value["schema"] == "qr-stock-formed-orders-v1" {
        if let OrderInput::FormedStock(input) = decode_formed_stock(bytes)? {
            return stock_cash_account::form_orders(&input).map_err(|_| Error::bad("stock_order_formation_failed"));
        }
    } else if let OrderInput::Etf(input, true) = decode_input(&value)? {
        return etf_account::form_orders(&input).map_err(|_| Error::bad("etf_order_formation_failed"));
    }
    Err(Error::bad("formation_input_requires_frozen_targets"))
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
    pub(crate) fn last_session(&self) -> Result<&str> {
        match self {
            Self::Stock(input) | Self::FormedStock(input) => input.sessions.last().map(String::as_str),
            Self::Etf(input, _) => input.sessions.last().map(String::as_str),
            Self::ObservedTrend(input) => input.last_session(),
        }.ok_or_else(invalid)
    }

    pub(crate) fn rule(&self) -> Option<&'static str> {
        match self {
            Self::Stock(_) => None,
            Self::FormedStock(input) if input.trend_market.is_some() => Some(TREND_STOCK_RULE),
            Self::FormedStock(_) => Some(FORMED_STOCK_RULE),
            Self::Etf(_, false) => Some(ETF_RULE),
            Self::Etf(_, true) => Some(FORMED_ETF_RULE),
            Self::ObservedTrend(_) => Some(OBSERVED_TREND_RULE),
        }
    }

    pub(crate) fn validate(&self, orders: &[StrategyOrder], legacy: Option<&FormationOrderRules>) -> Result<()> {
        match (self,legacy) {
            (Self::Stock(input),Some(rules)) => stock_cash_account::validate_orders_with_formation(input,orders,rules).map_err(|_| invalid()),
            (Self::Stock(input),None) => stock_cash_account::validate_orders(input,orders).map_err(|_| invalid()),
            (Self::FormedStock(input),None) => stock_cash_account::validate_formed_orders(input,orders).map_err(|_| invalid()),
            (Self::Etf(input,formed),None) => {
                if *formed && (input.targets.is_empty() || input.execution_lag == 0 ||
                    orders.iter().any(|order| order.price.limit().is_some())) { return Err(invalid()); }
                etf_account::validate_orders(input,&etf_requests(orders)?).map_err(|_| invalid())
            }
            (Self::ObservedTrend(input), None) => input.validate_orders(orders),
            (_, Some(_)) => Err(invalid()),
        }
    }
}

pub(crate) fn valid_binding(value: &Value) -> bool {
    match (value.get("account_rule"),value.get("legacy_ref")) {
        (None,None) => wire::fields(value,&["role","cohort","scenario","input_ref","orders_ref"]),
        (None,Some(_)) => wire::fields(value,&["role","cohort","scenario","input_ref","orders_ref","legacy_ref"]),
        (Some(rule),None) if rule == TREND_STOCK_RULE => wire::fields(value,&["role","cohort","scenario","input_ref","orders_ref","account_rule","account_identity"])
            && orders_admission::reference(&value["account_identity"]["identity"]["shared_market_ref"]),
        (Some(rule),None) => (rule == ETF_RULE || rule == FORMED_ETF_RULE || rule == FORMED_STOCK_RULE || rule == OBSERVED_TREND_RULE)
            && (wire::fields(value,&["role","cohort","scenario","input_ref","orders_ref","account_rule"])
                || rule == OBSERVED_TREND_RULE && wire::fields(value,&["role","cohort","scenario","input_ref","orders_ref","account_rule","account_identity"]))
            && (value.get("account_identity").is_none() || rule == OBSERVED_TREND_RULE
                && value["account_identity"]["identity"].is_object()
                && wire::digest(wire::text(&value["account_identity"],"account_id"))),
        _ => false,
    }
}
pub(crate) fn formation_authenticated(plan: &Value, admission: Option<&Value>) -> bool {
    // Admission bytes come from the operator registry. Both input and order refs
    // (and every account axis) must agree with that immutable formation.
    admission.is_some_and(|approved|
        approved["schema"] == "qr-research-order-admission-v2"
        && approved["formation_contract"].is_string()
        && approved["formation_contract"] == plan["execution"]["formation_contract"]
        && approved["accounts"] == plan["execution"]["accounts"])
}

pub(crate) fn formation_status(authenticated: bool) -> Value {
    let mut status = json!({"formation_authenticated":authenticated});
    if !authenticated {
        status["limitations"] = json!({"formation_unauthenticated":{
            "status":"confirmed","reason":"No matching service-formed inputs and orders."}});
    }
    status
}

fn qualification(status: &Value) -> Value {
    let mut value = json!({"schema":"qr-backtest-qualification-v1","basis":"strategy_declared_orders",
        "production_adoption_certified":false,"live_opening_tradability_certified":false,
        "market_data_provenance_certified":false});
    value.as_object_mut().unwrap().extend(status.as_object().unwrap().clone());
    value
}

pub(crate) fn supports(plan: &Value) -> bool {
    plan["runner"] == "historical" && plan["execution"]["schema"] == SCHEMA
}

fn read_object(root: &Path, reference: &Value) -> Result<Vec<u8>> {
    let raw = read_object_bytes(root, reference)?;
    if wire::sha256(&raw) != wire::text(reference, "sha256") { return Err(Error::bad("cash_orders_source_differs")); }
    Ok(raw)
}

fn read_object_bytes(root: &Path, reference: &Value) -> Result<Vec<u8>> {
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
    if raw.len() != member.bytes { return Err(Error::bad("cash_orders_source_differs")); }
    Ok(raw)
}

struct Account<'a> {
    row: Value,
    input: Arc<OrderInput>,
    orders: Arc<Vec<StrategyOrder>>,
    legacy: Option<(Arc<Vec<u8>>,Arc<FormationOrderRules>)>,
    formation: Option<std::borrow::Cow<'a, Value>>,
    grid: Option<&'a Value>,
    id: String,
    is_alias: bool,
    remaining_aliases: usize,
}

impl Account<'_> {
    fn trace(&self) -> Option<trend_replay::FormationTrace<'_>> {
        self.formation.as_deref().map(|raw| trend_replay::FormationTrace { raw, grid:self.grid })
    }
}

// Share immutable market inputs within one preflight, replay or independent audit.
// Every account still validates its own orders, decision trace and funding contract.
#[derive(Default)]
struct AccountInputs {
    entries: BTreeMap<(String, bool), (Arc<Vec<u8>>, Arc<OrderInput>)>,
    retained_bytes: usize,
}

impl AccountInputs {
    #[cfg(test)]
    fn load(&mut self, root: &Path, reference: &Value, formed_stock: bool, shared: bool) -> Result<(Arc<Vec<u8>>, Arc<OrderInput>)> {
        self.load_cached(root, reference, formed_stock, shared, &mut MarketCache::default())
    }

    fn load_cached(&mut self, root: &Path, reference: &Value, formed_stock: bool, shared: bool, markets: &mut MarketCache)
        -> Result<(Arc<Vec<u8>>, Arc<OrderInput>)> {
        let meta: SourceRef = serde_json::from_value(reference.clone()).map_err(|_| invalid())?;
        let key = (meta.sha256, formed_stock);
        if let Some((raw, input)) = self.entries.get(&key) {
            if raw.len() != meta.bytes { return Err(Error::bad("cash_orders_source_differs")); }
            return Ok((raw.clone(), input.clone()));
        }
        let raw = Arc::new(read_object(root, reference)?);
        let input = Arc::new(if formed_stock {
            decode_formed_stock(&raw)?
        } else {
            let binding = wire::parse(&raw)?;
            if binding["schema"] == "qr-trend-stock-orders-v1" {
                OrderInput::FormedStock(markets.stocks.bind(&binding, |r| read_object_bytes(root,r))?)
            } else if binding["schema"] == "qr-trend-orders-v2" {
                OrderInput::ObservedTrend(markets.etf.bind(&binding, |r| read_object_bytes(root, r))?)
            } else {
                decode_input(&binding)?
            }
        });
        const MAX_RAW_BYTES: usize = 32 * 1024 * 1024;
        if shared && self.entries.len() < 32 && raw.len() <= MAX_RAW_BYTES - self.retained_bytes {
            self.retained_bytes += raw.len();
            self.entries.insert(key, (raw.clone(), input.clone()));
        }
        Ok((raw, input))
    }
}

struct Prepared {
    plan_sha256: String,
    root: std::path::PathBuf,
    admission_files: BTreeMap<String, Vec<u8>>,
    formation: Option<Value>,
}

const RESEARCH_EVIDENCE: [&str; 3] = ["strategy_ref", "market_ref", "formation_ref"];

fn formation_evidence(plan: &Value) -> Result<BTreeSet<String>> {
    let bindings = plan["execution"]["accounts"].as_array().ok_or_else(invalid)?;
    let (lane, rule, tables) = match plan["execution"]["formation_contract"].as_str() {
        None if plan["execution"].get("formation_contract").is_none() => return Ok(BTreeSet::new()),
        Some("trend_round" | "trend_diagnostic") => ("trend_following", OBSERVED_TREND_RULE, &["targets", "receipt"][..]),
        Some("dividend_search" | "dividend_core_satellite") => ("a_share_dividend_income", FORMED_STOCK_RULE, &[][..]),
        Some(TREND_STOCK_RULE) => ("trend_following", TREND_STOCK_RULE, &[][..]),
        Some("fire_historical_cost") => ("bank_fire_cashflow", FORMED_STOCK_RULE, &[][..]),
        Some("aer_reconstruction") => ("adaptive_etf_rotation", FORMED_ETF_RULE, &["frozen_targets", "formation_receipt"][..]),
        _ => return Err(invalid()),
    };
    if plan["lane"] != lane || plan["execution"].get("admission_ref").is_none()
        || bindings.iter().any(|binding| binding["account_rule"] != rule) {
        return Err(invalid());
    }
    let accounts = plan::account_matrix(&plan["accounts"], true)?;
    if rule == OBSERVED_TREND_RULE || rule == TREND_STOCK_RULE {
        let roles: BTreeSet<_> = accounts.iter().map(|(role, _, _)| role.as_str()).collect();
        let cohorts: BTreeSet<_> = accounts.iter().map(|(_, cohort, _)| cohort.as_str()).collect();
        let diagnostic = plan["execution"]["formation_contract"] == "trend_diagnostic";
        let complete = if diagnostic { accounts.len() == roles.len() && accounts.iter().all(|(_,_,s)| s == "normal") }
            else { accounts.len() == 3 * roles.len() && accounts.iter().all(|(_,_,s)| matches!(s.as_str(), "normal" | "cost" | "delay")) };
        if cohorts.len() != 1 || !complete {
            return Err(invalid());
        }
    }
    let mut files = BTreeSet::new();
    for (role, _, _) in &accounts {
        files.extend(tables.iter().map(|table| format!("{role}-{table}.parquet")));
    }
    files.extend(crate::stock_order_formation::formation_members(wire::text(&plan["execution"],"formation_contract"), accounts.len()));
    Ok(files)
}

fn require_formation_schema(plan: &Value, proof: Option<&Value>) -> Result<()> {
    let expected = match plan["execution"]["formation_contract"].as_str() {
        None => return Ok(()),
        Some("trend_round" | "trend_diagnostic") => "qr-order-formation-v1",
        Some("aer_reconstruction") => "qr-order-aer-formation-v1",
        _ => "qr-order-stock-formation-v1",
    };
    let proof = proof.filter(|proof| proof["schema"] == expected).ok_or_else(invalid)?;
    let details = &proof["details"];
    let compatible = match plan["execution"]["formation_contract"].as_str() {
        Some("trend_diagnostic") => {
            let refs = &proof["diagnostic_references"];
            refs["parent_run"] == plan["execution"]["source_execution"]["parent_run"]
                && refs["accounts"].as_object().is_some_and(|rows| !rows.is_empty() && rows.values().all(|row|
                    wire::digest(wire::text(row,"account_id")) && row["tables"].as_object().is_some_and(|t|
                        t.len() == TREND_TABLES.len() && TREND_TABLES.iter().all(|name|
                            t.get(&format!("{name}.parquet")).is_some_and(orders_admission::reference)))))
        }
        Some("dividend_search") => {
            let contract = &details["source_contract"];
            orders_admission::dividend_source_fields(contract)
                && ["definition_ref","freeze_ref"].iter().all(|key| orders_admission::reference(&contract[*key]))
                && ["input_zip_sha256","packet_sha256"].iter().all(|key|wire::digest(wire::text(contract,key)))
        }
        Some("dividend_core_satellite") => orders_admission::reference(&details["source_definition_ref"]),
        Some("fire_historical_cost") => details.get("source_ref").is_some(),
        _ => true,
    };
    if !compatible { return Err(invalid()); }
    Ok(())
}

fn require_formation_evidence(plan: &Value, names: &BTreeSet<String>) -> Result<()> {
    if !formation_evidence(plan)?.is_subset(names) {
        return Err(Error::bad("required_research_formation_evidence_missing"));
    }
    Ok(())
}

pub(crate) fn campaign_books(plan:&Value)->bool {
    matches!(plan["execution"]["formation_contract"].as_str(),Some("trend_round"|TREND_STOCK_RULE))
}

fn signed_account_dir(id: &str, trend_round: bool) -> String {
    if trend_round { format!("accounts/{id}") } else { id.to_owned() }
}

fn account_id(plan: &Value, plan_sha256: &str, binding: &Value) -> Result<String> {
    if (binding["account_rule"] == OBSERVED_TREND_RULE || binding["account_rule"]==TREND_STOCK_RULE) && binding.get("account_identity").is_some() {
        let identity = &binding["account_identity"]["identity"];
        let account_id = wire::text(&binding["account_identity"], "account_id");
        if !identity.is_object() || !wire::digest(account_id) || wire::hash(identity)? != account_id {
            return Err(Error::bad("trend_order_account_identity_differs"));
        }
        return Ok(account_id.to_owned());
    }
    if plan["execution"]["formation_contract"] == "trend_round" {
        return Err(Error::bad("trend_order_account_identity_missing"));
    }
    let row = json!({"role":binding["role"],"cohort":binding["cohort"],"scenario":binding["scenario"]});
    let mut identity = json!({"schema":"qr-cash-orders-account-v1","plan_sha256":plan_sha256,
        "build_sha256":plan["build_sha256"],"account":row,"input_ref":binding["input_ref"],"orders_ref":binding["orders_ref"]});
    if let Some(reference) = binding.get("legacy_ref") { identity["legacy_ref"] = reference.clone(); }
    if let Some(rule) = binding.get("account_rule") { identity["account_rule"] = rule.clone(); }
    wire::hash(&identity)
}

fn prepare(plan: &Value, release: &Path, audit_evidence: bool) -> Result<Prepared> {
    if !supports(plan) { return Err(invalid()); }
    plan::check_plan(plan)?;
    let installed = crate::checked_file(&release.join("installation.json"))?;
    let settings = wire::parse(&fs::read(installed).map_err(|_| invalid())?)?;
    let root = Path::new(wire::text(&settings,"archive_root"));
    if !root.is_absolute() || settings["environment"] != "engineering" { return Err(invalid()); }
    let root = root.canonicalize().map_err(|_| Error::new("cash_orders_source_unavailable",503))?;
    let admission = orders_admission::load(release, plan)?;
    let mut admission_files = BTreeMap::new();
    if let Some((raw, declaration)) = &admission {
        admission_files.insert("admission.json".to_owned(), raw.clone());
        for key in RESEARCH_EVIDENCE {
            if !audit_evidence && key != "formation_ref"
                && !(key == "market_ref" && plan["execution"]["formation_contract"] == "dividend_search") { continue; }
            admission_files.insert(format!("{key}.json"), read_object(&root, &declaration[key])?);
        }
    }
    let formation = admission_files.get("formation_ref.json").map(|raw| wire::parse(raw)).transpose()?;
    require_formation_schema(plan, formation.as_ref())?;
    if plan["execution"]["formation_contract"] == "dividend_search" {
        let contract = &formation.as_ref().ok_or_else(invalid)?["details"]["source_contract"];
        let declaration = &admission.as_ref().ok_or_else(invalid)?.1;
        let market = wire::parse(admission_files.get("market_ref.json").ok_or_else(invalid)?)?;
        if declaration.get("source_execution").is_some_and(|source| source != contract)
            || contract["definition_ref"] != declaration["strategy_ref"] ||
            ["input_zip_sha256","packet_sha256"].iter().any(|key| market[*key] != contract[*key]) {
            return Err(Error::bad("dividend_order_formation_source_differs"));
        }
    }
    if let Some(formation) = formation.as_ref().filter(|_| audit_evidence) {
        if formation["schema"] == "qr-order-aer-formation-v1" {
            let roles = formation["roles"].as_object().ok_or_else(invalid)?;
            let members = formation["members"].as_object().ok_or_else(invalid)?;
            let matrix = plan::account_matrix(&plan["accounts"], true)?;
            let expected_roles: BTreeSet<_> = matrix.iter().map(|(role,_,_)| role.as_str()).collect();
            if roles.keys().map(String::as_str).collect::<BTreeSet<_>>() != expected_roles
                || members.len() != roles.len() * 2 { return Err(invalid()); }
            for (role, tables) in roles {
                if !wire::fields(tables, &["frozen_targets", "formation_receipt"]) { return Err(invalid()); }
                for table in ["frozen_targets", "formation_receipt"] {
                    let filename = format!("{role}-{table}.parquet");
                    let reference = &tables[table]["ref"];
                    if tables[table]["file"] != filename || members.get(&filename) != Some(reference) {
                        return Err(invalid());
                    }
                    admission_files.insert(filename, read_object(&root, reference)?);
                }
            }
        } else if formation["schema"] == "qr-order-formation-v1" {
            if let Some(members) = formation.get("members") {
                let members = members.as_object().ok_or_else(invalid)?;
                let roles = formation["signal_tables"].as_object().ok_or_else(invalid)?;
                let matrix = plan::account_matrix(&plan["accounts"], true)?;
                let expected_roles: BTreeSet<_> = matrix.iter().map(|(role, _, _)| role.as_str()).collect();
                if roles.keys().map(String::as_str).collect::<BTreeSet<_>>() != expected_roles
                    || members.len() != roles.len() * 2 { return Err(invalid()); }
                for (role, trace) in roles {
                    for table in ["targets", "receipt"] {
                        let filename = format!("{role}-{table}.parquet");
                        let reference = members.get(&filename).ok_or_else(invalid)?;
                        let source = &trace["files"][table];
                        if source["path"] != format!("formations/{filename}") || source["sha256"] != reference["sha256"] {
                            return Err(invalid());
                        }
                        admission_files.insert(filename, read_object(&root, reference)?);
                    }
                }
            }
        } else if formation["schema"] == "qr-order-stock-formation-v1" {
            if let Some(members) = formation["details"].get("members") {
                let contract = plan["execution"]["formation_contract"].as_str().unwrap_or("dividend_search");
                let count = plan["accounts"].as_array().ok_or_else(invalid)?.len();
                let names = crate::stock_order_formation::formation_members(contract, count);
                let members = members.as_object().ok_or_else(invalid)?;
                if names.is_empty() || names.iter().ne(members.keys()) { return Err(invalid()); }
                for (name, reference) in members {
                    admission_files.insert(name.clone(), read_object(&root, reference)?);
                }
            }
        }
    }
    if audit_evidence { require_formation_evidence(plan, &admission_files.keys().cloned().collect())?; }
    Ok(Prepared { plan_sha256: wire::hash(plan)?, root, admission_files, formation })
}

impl Prepared {
fn for_each_account<'a>(&'a self, plan: &Value, markets: &mut MarketCache, mut visit: impl FnMut(Account<'a>, &Value) -> Result<()>) -> Result<()> {
    let admission = self.admission_files.get("admission.json").map(|raw| wire::parse(raw)).transpose()?;
    let formation = &self.formation;
    let traces = formation.as_ref().filter(|value| value["schema"] == "qr-order-formation-v1")
        .map(|value| value["accounts"].as_object().ok_or_else(invalid)).transpose()?;
    let declared = plan::account_matrix(&plan["accounts"],true)?;
    let bindings = plan["execution"]["accounts"].as_array().filter(|a|a.len()==declared.len()).ok_or_else(invalid)?;
    let trend_round = plan["execution"]["formation_contract"] == "trend_round";
    let mut remaining = BTreeMap::new();
    let mut first_accounts = BTreeMap::<String, (&Value, Option<&Value>)>::new();
    if trend_round {
        for binding in bindings {
            let id = wire::text(&binding["account_identity"], "account_id");
            *remaining.entry(id).or_insert(0) += 1;
        }
    }
    if bindings.iter().any(|binding| binding["account_rule"] == FORMED_STOCK_RULE || binding["account_rule"] == TREND_STOCK_RULE) &&
        formation.as_ref().is_some_and(|proof| proof["schema"] == "qr-order-stock-formation-v1" &&
        proof["accounts"] != plan["execution"]["accounts"]) {
        return Err(Error::bad("stock_order_contract_scenario_differs"));
    }
    let mut seen = BTreeSet::new();
    let mut orders = BTreeMap::<String,(Arc<Vec<u8>>,Arc<Vec<StrategyOrder>>)>::new();
    let mut input_refs = BTreeSet::new();
    let repeated_inputs: BTreeSet<_> = bindings.iter().map(|row| wire::text(&row["input_ref"], "sha256"))
        .filter(|digest| !input_refs.insert(*digest)).collect();
    let mut inputs = AccountInputs::default();
    let mut vintage_bytes: Option<Vec<u8>> = None;
    let mut vintage_grids = BTreeMap::new();
    let mut legacy = BTreeMap::<String,(Arc<Vec<u8>>,Arc<FormationOrderRules>)>::new();
    for binding in bindings {
        if !valid_binding(binding) { return Err(invalid()); }
        let keys = ["role","cohort","scenario"];
        let tuple = keys.map(|key| wire::text(binding,key).to_owned());
        if !declared.contains(&(tuple[0].clone(),tuple[1].clone(),tuple[2].clone())) || !seen.insert(tuple.clone()) {
            return Err(invalid());
        }
        let input_ref = &binding["input_ref"];
        let order_ref = &binding["orders_ref"];
        let order_meta: SourceRef = serde_json::from_value(order_ref.clone()).map_err(|_| invalid())?;
        let order_hash = order_meta.sha256;
        let (input_raw, input) = inputs.load_cached(&self.root, input_ref, binding["account_rule"] == FORMED_STOCK_RULE,
            repeated_inputs.contains(wire::text(input_ref, "sha256")), markets)?;
        if binding["account_rule"] == TREND_STOCK_RULE {
            let actual = wire::parse(&input_raw)?;
            let proof = formation.as_ref().ok_or_else(invalid)?;
            let id=&binding["account_identity"]["identity"];
            let scenario=wire::text(binding,"scenario");
            if id["role"]!=binding["role"] || id["cohort"]!=binding["cohort"] || id["scenario"]!=binding["scenario"]
                || id["runtime"]!=proof["details"]["runtime_ref"]["sha256"] || id["definition"]!=proof["details"]["definition_ref"]["sha256"]
                || id["input"]!=input_ref["sha256"] || id["targets"]!=proof["details"]["targets_sha256"]
                || id["initial_cash"]!=100000 || id["cost_policy"]!=TREND_STOCK_RULE || id["withdrawal"]!=false
                || id["delay"]!=if scenario=="delay" {2} else {1} || id["cost"]!=if scenario=="cost" {2} else {1}
                || id["slippage_bps"]!=if scenario=="cost" {50} else {25} { return Err(invalid()); }
            if plan["execution"]["formation_contract"] != TREND_STOCK_RULE
                || actual["market_ref"] != binding["account_identity"]["identity"]["shared_market_ref"]
                || actual["market_ref"] != proof["details"]["shared_market_ref"]
                || actual["targets"] != proof["details"]["targets"][&tuple[0]]
                || proof["details"]["definition_ref"] != admission.as_ref().ok_or_else(invalid)?["strategy_ref"]
                || proof["details"]["runtime_ref"] != admission.as_ref().ok_or_else(invalid)?["market_ref"]
            { return Err(Error::bad("trend_stock_formation_differs")); }
        }
        if !orders.contains_key(&order_hash) {
            let raw = read_object(&self.root,order_ref)?;
            let list = serde_json::from_value::<Vec<StrategyOrder>>(wire::parse(&raw)?).map_err(|_| invalid())?;
            orders.insert(order_hash.clone(),(Arc::new(raw),Arc::new(list)));
        }
        let (orders_raw,orders) = orders.get(&order_hash).ok_or_else(invalid)?;
        if orders_raw.len() != order_meta.bytes { return Err(invalid()); }
        let orders = orders.clone();
        if let Some(admission) = &admission {
            orders_admission::check_end(admission, input.last_session()?)?;
        }
        if binding.get("account_rule").and_then(Value::as_str) != input.rule() { return Err(invalid()); }
        if let OrderInput::ObservedTrend(input) = input.as_ref() {
            if input.market_ref() != binding["account_identity"]["identity"].get("shared_market_ref") { return Err(invalid()); }
            if tuple[2] != input.scenario() {
                return Err(Error::bad("trend_order_contract_scenario_differs"));
            }
            if trend_round || plan["execution"]["formation_contract"] == "trend_diagnostic" {
                let identity = &binding["account_identity"]["identity"];
                let cost = if input.scenario() == "cost" { 2.0 } else { 1.0 };
                if identity["cost_policy"] != TREND_COST_POLICY || identity["cost"].as_f64() != Some(cost)
                    || identity["initial_cash"].as_f64() != Some(100_000.0)
                    || identity["delay"].as_u64() != Some(input.delay() as u64)
                    || identity["slippage_bps"].as_f64() != Some(input.slippage_bps())
                    || identity["withdrawal"].as_bool() != Some(false) {
                    return Err(Error::bad("trend_order_contract_scenario_differs"));
                }
            }
        }
        if let OrderInput::Etf(input, true) = input.as_ref() {
            let scenario = crate::aer_evaluation::formed_scenario(input.cost_bps, input.execution_lag, input.opening_clock.legacy())
                .ok_or_else(invalid)?;
            if formation.as_ref().is_none_or(|proof| proof["schema"] != "qr-order-aer-formation-v1")
                || tuple[2] != scenario {
                return Err(Error::bad("etf_order_contract_scenario_differs"));
            }
        }
        if let OrderInput::FormedStock(input) = input.as_ref() {
            if let Some(clock) = plan["execution"]["source_execution"].get("opening_clock") {
                if serde_json::to_value(input.opening_clock).map_err(|_| invalid())? != *clock {
                    return Err(Error::bad("dividend_order_formation_source_differs"));
                }
            }
            let scenario = crate::stock_order_formation::formed_scenario(wire::text(plan, "lane"), input)
                .ok_or_else(invalid)?;
            if formation.as_ref().is_none_or(|proof| proof["schema"] != "qr-order-stock-formation-v1")
                || tuple[2] != scenario { return Err(Error::bad("stock_order_contract_scenario_differs")); }
        }
        let formation = if let Some(reference) = binding.get("legacy_ref") {
            let meta: SourceRef = serde_json::from_value(reference.clone()).map_err(|_| invalid())?;
            if !legacy.contains_key(&meta.sha256) {
                let raw = read_object(&self.root,reference)?;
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
        let mut engineering_trace = None;
        if let OrderInput::ObservedTrend(account) = input.as_ref() {
            if let Some(value) = account.engineering_vintage() {
                use crate::dynamic_etf_formation as vintage;
                let contract: vintage::Contract = serde_json::from_value(value.clone()).map_err(|_| invalid())?;
                if admission.is_some() || plan["lane"]!="trend_following"
                    || !wire::text(plan,"task_id").starts_with("engineering-")
                    || contract.source_ref!=json!({"sha256":vintage::SOURCE,"bytes":vintage::SOURCE_BYTES})
                    || contract.program_sha256!=vintage::program_hash() || contract.schema!="engineering_etf_provider_vintage_v1" {
                    return Err(Error::bad("engineering_vintage_scope_or_identity_differs"));
                }
                if vintage_bytes.is_none() { vintage_bytes=Some(read_object(&self.root,&contract.source_ref)?); }
                let key=(contract.formation_step,account.sessions().to_owned());
                let grid=match vintage_grids.entry(key) {
                    std::collections::btree_map::Entry::Vacant(entry)=>entry.insert(vintage::eligibility_grid(
                        vintage_bytes.as_deref().ok_or_else(invalid)?,account.sessions(),contract.formation_step)?),
                    std::collections::btree_map::Entry::Occupied(entry)=>entry.into_mut(),
                };
                let targets=vintage::re_form(grid,&contract)?;
                let formed=account.engineering_trace(&targets,&contract.program_sha256,vintage::SOURCE)?;
                account.validate_formation(&orders,trend_replay::FormationTrace {raw:&formed,grid:None})?;
                engineering_trace=Some(formed);
            }
        }
        let mut grid = None;
        let trace = match input.as_ref() {
            OrderInput::ObservedTrend(input) if admission.is_some() => {
                let key = tuple.join("/");
                let trace = traces.and_then(|rows| rows.get(&key)).ok_or_else(invalid)?;
                if let Some(role) = trace.get("grid_role") {
                    if input.market_ref().is_none() || role != &binding["role"] { return Err(invalid()); }
                    grid = Some(self.formation.as_ref().ok_or_else(invalid)?["frozen_grids"]
                        .get(role.as_str().ok_or_else(invalid)?).ok_or_else(invalid)?);
                }
                input.validate_formation(&orders, trend_replay::FormationTrace {raw:trace,grid})?;
                Some(trace)
            }
            _ => None,
        };
        let id = account_id(plan,&self.plan_sha256,binding)?;
        let mut is_alias = false;
        let mut remaining_aliases = 0;
        if trend_round {
            let count = remaining.get_mut(id.as_str()).ok_or_else(invalid)?;
            *count -= 1;
            remaining_aliases = *count;
            if let Some((original, original_trace)) = first_accounts.get(&id) {
                // The role is a reporting label. Every input consumed by the
                // ledger and by its independent audit must still agree.
                if ["cohort", "scenario", "account_rule", "account_identity", "input_ref", "orders_ref"]
                    .iter().any(|name| binding[*name] != original[*name]) || trace != *original_trace {
                    return Err(Error::bad("trend_shared_account_inputs_differ"));
                }
                is_alias = true;
            } else if remaining_aliases > 0 {
                first_accounts.insert(id.clone(), (binding, trace));
            }
        }
        visit(Account { row, input, orders, grid, legacy:formation, formation:engineering_trace.map(std::borrow::Cow::Owned).or_else(||trace.map(std::borrow::Cow::Borrowed)), id,
                        is_alias, remaining_aliases }, binding)?;
    }
    Ok(())
}
}

pub(crate) fn origin(plan: &Value) -> Result<Value> {
    Ok(json!({"schema":"qr-cash-orders-origin-v1","plan_sha256":wire::hash(plan)?}))
}

pub(crate) fn preflight(plan: &Value, release: &Path) -> Result<Value> {
    let prepared = prepare(plan,release,false)?;
    prepared.for_each_account(plan, &mut MarketCache::default(), |_, _| Ok(()))?;
    Ok(json!({"schema":"qr-cash-orders-origin-v1","plan_sha256":prepared.plan_sha256}))
}

fn create(path: &Path, bytes: &[u8]) -> Result<Value> {
    let mut out = OpenOptions::new().write(true).create_new(true).open(path).map_err(|_| invalid())?;
    out.write_all(bytes).map_err(|_| invalid())?;
    Ok(json!({"sha256":wire::sha256(bytes),"bytes":bytes.len()}))
}

fn table_schema(path: &Path) -> Result<Value> {
    let reader = SerializedFileReader::new(fs::File::open(path).map_err(|_| invalid())?).map_err(|_| invalid())?;
    let metadata = reader.metadata().file_metadata();
    Ok(json!({"rows":metadata.num_rows(),"columns":metadata.schema_descr().columns().iter()
        .map(|column| column.name()).collect::<Vec<_>>() }))
}

fn expected_tables(input: &OrderInput) -> BTreeSet<&'static str> {
    match input {
        OrderInput::Stock(input) | OrderInput::FormedStock(input) => {
            let mut names = BTreeSet::from(["daily_equity","orders","targets","positions","accounting","corporate_actions","tax_ledger"]);
            if input.dividend_income { names.insert("corporate_action_issues"); }
            if input.share_exchange.is_some() { names.insert("share_exchange_ledger"); }
            names
        }
        OrderInput::Etf(..) => BTreeSet::from(["daily_equity","order_ledger","holding_ledger","corporate_action_ledger","dividend_entitlements"]),
        OrderInput::ObservedTrend(_) => BTreeSet::from(TREND_TABLES),
    }
}

// Budget extra resident inputs, decoded ledgers and Parquet buffers for each
// additional physical account. Keep at most one governed batch of accounts live.
fn account_workspace_bytes(bindings: &[Value]) -> u64 {
    bindings.iter().map(|b| ["input_ref", "orders_ref", "legacy_ref"].iter()
        .map(|k| b[*k]["bytes"].as_u64().unwrap_or(0)).fold(0u64, u64::saturating_add))
        .max().unwrap_or(0).saturating_mul(32).max(256 << 20)
}

impl Prepared {
    fn compute_accounts<R: Send>(&self, plan: &Value, markets: &mut MarketCache,
        compute: impl Fn(usize, &Account) -> Result<R> + Sync,
        mut collect: impl FnMut(usize, Account, Option<R>) -> Result<()>) -> Result<()> {
        let bindings = plan["execution"]["accounts"].as_array().ok_or_else(invalid)?;
        let budget = account_workspace_bytes(bindings);
        let mut batch = Vec::new();
        let mut limit = 1;
        let mut index = 0;
        self.for_each_account(plan, markets, |account, _| {
            if batch.is_empty() {
                limit = resource_governor::decision(bindings.len() - index, budget).workers;
            }
            batch.push((index, account));
            index += 1;
            if batch.len() == limit || index == bindings.len() {
                let physical: Vec<_> = batch.iter().filter(|(_, a)| !a.is_alias).collect();
                let mut results = resource_governor::governed_map(&physical, budget,
                    |(i, a)| compute(*i, a))?.into_iter();
                for (i, account) in batch.drain(..) {
                    let result = if account.is_alias { None } else { Some(results.next().ok_or_else(invalid)?) };
                    collect(i, account, result)?;
                }
            }
            Ok(())
        })
    }
}

fn replay_account(account: &Account, output: &Path) -> Result<Map<String, Value>> {
    let folder = output.join(&account.id);
    fs::create_dir(&folder).map_err(|_| invalid())?;
    let files = match account.input.as_ref() {
        OrderInput::Stock(input) => {
            let book = match &account.legacy {
                Some((_,rules)) => stock_cash_account::replay_orders_with_formation(input,&account.orders,rules),
                None => stock_cash_account::replay_orders(input,&account.orders),
            }.map_err(|_| Error::bad("cash_orders_replay_failed"))?;
            stock_cash_tables::encode_book(&book, input.slippage_bps.is_some()).map_err(|_| invalid())?
        }
        OrderInput::FormedStock(input) => {
            let book = stock_cash_account::replay_formed_orders(input,&account.orders)
                .map_err(|error| {
                    eprintln!("Formed stock replay {}: {error}", account.row);
                    Error::bad("formed_cash_orders_replay_failed")
                })?;
            stock_cash_tables::encode_book(&book, input.slippage_bps.is_some()).map_err(|error| {
                eprintln!("Formed stock ledger {}: {error}", account.row);
                Error::bad("formed_cash_orders_table_encoding_failed")
            })?
        }
        OrderInput::Etf(input, formed) => {
            let orders = etf_requests(&account.orders)?;
            let book = if *formed { etf_account::replay_formed_orders(input, &orders) }
                else { etf_account::replay_orders(input, &orders) }
                .map_err(|_| Error::bad("cash_orders_replay_failed"))?;
            etf_account_tables::encode_order_book(&book).map_err(|_| invalid())?
        }
        OrderInput::ObservedTrend(input) => {
            let book = input.replay_orders(&account.orders, account.trace())?;
            let tables = crate::trend_base_tables::encode_native_book(&book)?;
            TREND_TABLES.into_iter().map(|name| tables.get(&format!("{name}.parquet")).cloned()
                .map(|raw| (name, raw)).ok_or_else(invalid)).collect::<Result<_>>()?
        }
    };
    if files.keys().copied().collect::<BTreeSet<_>>() != expected_tables(&account.input) { return Err(invalid()); }
    let mut refs = Map::new();
    for (name,bytes) in files { refs.insert(name.to_owned(),create(&folder.join(format!("{name}.parquet")),&bytes)?); }
    Ok(refs)
}

#[cfg(test)]
pub(crate) fn replay(plan: &Value, release: &Path, origin: &Value, output: &Path) -> Result<Value> {
    replay_cached(plan, release, origin, output, &mut MarketCache::default())
}

pub(crate) fn replay_cached(plan: &Value, release: &Path, origin: &Value, output: &Path, markets: &mut MarketCache) -> Result<Value> {
    if origin["schema"] != "qr-cash-orders-origin-v1" || origin["plan_sha256"] != wire::hash(plan)?
        || !wire::fields(origin,&["schema","plan_sha256"]) { return Err(invalid()); }
    let prepared = prepare(plan,release,false)?;
    let mut rows = Vec::new();
    let mut shared_tables = BTreeMap::<String, Map<String, Value>>::new();
    prepared.compute_accounts(plan, markets, |_, account| replay_account(account, output), |_, account, refs| {
        let refs = match refs {
            Some(refs) => refs,
            None => shared_tables.remove(&account.id).ok_or_else(invalid)?,
        };
        rows.push(json!({"account":account.row,"computation_id":account.id,"tables":refs}));
        if account.remaining_aliases > 0 { shared_tables.insert(account.id, refs); }
        Ok(())
    })?;
    Ok(json!({"schema":"qr-cash-orders-replay-v1","plan_sha256":prepared.plan_sha256,"accounts":rows}))
}

struct AuditedAccount {
    audit: Value,
    tables: BTreeMap<String, TableRef>,
    trend_book: Option<Value>,
}

fn audit_account(account: &Account, row: &Value, source: &Path, capacity: Option<&crate::aer_capacity::Capacity>)
    -> Result<AuditedAccount> {
    let refs = row["tables"].as_object().ok_or_else(invalid)?;
    if refs.keys().map(String::as_str).collect::<BTreeSet<_>>() != expected_tables(&account.input) { return Err(invalid()); }
    let mut tables = BTreeMap::new();
    for (name, reference) in refs {
        tables.insert(name.clone(),serde_json::from_value::<TableRef>(reference.clone()).map_err(|_| invalid())?);
    }
    let mut trend_book = None;
    let audit = match account.input.as_ref() {
        OrderInput::Stock(input) => {
            let result = match &account.legacy {
                Some((_,rules)) => stock_cash_ledger_audit::audit_orders_with_formation(input,&account.orders,rules,&source.join(&account.id),&tables),
                None => stock_cash_ledger_audit::audit_orders(input,&account.orders,&source.join(&account.id),&tables),
            }.map_err(|error| Error::bad(error.code))?;
            serde_json::to_value(result).map_err(|_| invalid())?
        }
        OrderInput::FormedStock(input) => {
            let result = stock_cash_ledger_audit::audit_formed_orders(input, &account.orders,
                &source.join(&account.id), &tables).map_err(|error| Error::bad(error.code))?;
            serde_json::to_value(result).map_err(|_| invalid())?
        }
        OrderInput::Etf(input, formed) => {
            let orders = etf_requests(&account.orders)?;
            let folder = source.join(&account.id);
            let audit = if *formed { aer_ledger_audit::audit_formed_orders(input, &orders, &folder, &row["tables"]) }
                else { aer_ledger_audit::audit_orders(input, &orders, &folder, &row["tables"]) };
            let mut checked = audit.map_err(Error::bad)?;
            if let Some(capacity) = capacity {
                checked["capacity"] = crate::aer_capacity::audit(capacity, &folder, &row["tables"]).map_err(Error::bad)?;
            }
            checked
        }
        OrderInput::ObservedTrend(input) => {
            let book = crate::trend_base_readback::decode_book_with_contract(|filename| {
                let name = filename.strip_suffix(".parquet").ok_or_else(invalid)?;
                let raw = fs::read(source.join(&account.id).join(filename)).map_err(|_| invalid())?;
                if refs[name]["sha256"] != wire::sha256(&raw) || refs[name]["bytes"] != raw.len() {
                    return Err(Error::bad("verified_evidence_changed"));
                }
                Ok(raw)
            }, true)?;
            let checked = input.audit_orders(&account.orders, &book, wire::text(&account.row, "cohort"),
                                             account.trace())?;
            trend_book = Some(book);
            checked
        }
    };
    Ok(AuditedAccount {audit, tables, trend_book})
}

#[cfg(test)]
pub(crate) fn audit(packet: &Value, release: &Path, source: &Path, destination: &Path) -> Result<(Value,Value)> {
    audit_cached(packet, release, source, destination, &mut MarketCache::default())
}

pub(crate) fn audit_cached(packet: &Value, release: &Path, source: &Path, destination: &Path, markets: &mut MarketCache) -> Result<(Value,Value)> {
    let plan = &packet["plan"];
    if packet["origin"] != json!({"schema":"qr-cash-orders-origin-v1","plan_sha256":wire::hash(plan)?}) { return Err(invalid()); }
    let prepared = prepare(plan,release,true)?;
    let receipt = &packet["replay_receipt"];
    if receipt["schema"] != "qr-cash-orders-replay-v1" || receipt["plan_sha256"] != prepared.plan_sha256 { return Err(invalid()); }
    let len = plan["execution"]["accounts"].as_array().ok_or_else(invalid)?.len();
    let rows = receipt["accounts"].as_array().filter(|a| a.len() == len).ok_or_else(invalid)?;
    let mut signed = Vec::new();
    let mut audits = Vec::new();
    let formation = &prepared.formation;
    let mut trend_evaluation = if plan["execution"]["formation_contract"] == "trend_round" {
        let source = |name: &str| wire::parse(prepared.admission_files.get(name).ok_or_else(invalid)?);
        Some(crate::trend_order_evaluation::Round::new(source("strategy_ref.json")?, source("market_ref.json")?,
            &formation.as_ref().ok_or_else(invalid)?["evaluation_inputs"], wire::text(&plan["accounts"][0],"cohort"))?)
    } else { None };
    let aer = if plan["execution"]["formation_contract"] == "aer_reconstruction" {
        let market = wire::parse(prepared.admission_files.get("market_ref.json").ok_or_else(invalid)?)?;
        let capacity = crate::aer_capacity::from_market_plan(&market).map_err(Error::bad)?;
        let receipt = prepared.admission_files.get("candidate-formation_receipt.parquet").ok_or_else(invalid)?;
        Some((capacity, crate::aer_evaluation::signed_ready_dates(receipt).map_err(Error::bad)?))
    } else { None };
    let dcs = formation.as_ref().filter(|proof|
        proof["schema"] == "qr-order-stock-formation-v1"
        && proof["details"].get("source_definition_ref").is_some());
    let mut dcs_stress = crate::worker_dividend::OrderStress::default();
    let mut dcs_summaries = Vec::new();
    let stock_contract = plan["execution"]["formation_contract"].as_str();
    let fire = stock_contract == Some("fire_historical_cost");
    let mut stock_round = matches!(stock_contract, Some("fire_historical_cost" | "dividend_search"))
        .then(|| crate::stock_order_evaluation::StockRound::new(&plan["accounts"])).transpose()?;
    let mut files = Map::new();
    let mut research_refs = Map::new();
    if !prepared.admission_files.is_empty() {
        fs::create_dir(destination.join("research")).map_err(|_| invalid())?;
        for (file, raw) in &prepared.admission_files {
            let relative = format!("research/{file}");
            let reference = if file == "admission.json" {
                create(&destination.join(&relative), raw)?
            } else {
                json!({"sha256":wire::sha256(raw),"bytes":raw.len()})
            };
            files.insert(relative.clone(), reference.clone());
            research_refs.insert(relative, reference);
        }
    }
    let trend_round = campaign_books(plan);
    let mut shared_trend_books = BTreeMap::new();
    prepared.compute_accounts(plan, markets,
        |i, account| audit_account(account, &rows[i], source, aer.as_ref().map(|(cap, _)| cap)),
        |i, account, computed| {
        let binding = &plan["execution"]["accounts"][i];
        let row = &rows[i];
        if row["account"] != account.row || row["computation_id"] != account.id { return Err(invalid()); }
        let refs = row["tables"].as_object().ok_or_else(invalid)?;
        let AuditedAccount {mut audit, tables, trend_book} = match computed {
            Some(checked) => checked,
            None => {
                let (original_refs, checked) = shared_trend_books.remove(&account.id).ok_or_else(invalid)?;
                if refs != original_refs { return Err(Error::bad("verified_evidence_changed")); }
                checked
            }
        };
        if let OrderInput::FormedStock(input) = account.input.as_ref() {
            if let Some(round) = &mut stock_round {
                round.observe(&account.row, input, &source.join(&account.id), &tables, &audit, fire)?;
            }
            if let Some(formation) = dcs {
                let details = &formation["details"];
                let role = wire::text(&account.row, "role");
                let mechanism = details["mechanisms"][role].as_str().ok_or_else(invalid)?;
                let receipts = details["receipts"].as_array().ok_or_else(invalid)?;
                let summary = crate::worker_dividend::summarize_order_account(
                    &account.row, input, mechanism, receipts, &source.join(&account.id),
                    &tables, audit["max_residual_cny"].as_f64().ok_or_else(invalid)?, &mut dcs_stress,
                )?;
                audit["summary"] = summary.clone();
                let mut summary = summary.as_object().ok_or_else(invalid)?.clone();
                summary.extend(account.row.as_object().ok_or_else(invalid)?.clone());
                summary.insert("initial_cash_cny".into(), json!(input.initial_cash));
                dcs_summaries.push(Value::Object(summary));
            }
        }
        if let (Some(round), Some(book), OrderInput::ObservedTrend(input)) =
            (&mut trend_evaluation, &trend_book, account.input.as_ref()) {
            round.observe(&account.row, book, input)?;
        }
        if account.remaining_aliases > 0 {
            let checked = AuditedAccount { audit: audit.clone(), tables, trend_book };
            shared_trend_books.insert(account.id.clone(), (refs, checked));
        }
        let relative = signed_account_dir(&account.id, trend_round);
        let folder = destination.join(&relative);
        let mut evidence: Vec<_> = research_refs.keys().cloned().collect();
        if plan["execution"]["formation_contract"] == "fire_historical_cost" {
            for table in crate::stock_order_formation::FIRE_TABLES {
                let name = format!("fire-{:03}-{table}.parquet", audits.len());
                let reference = research_refs.get(&format!("research/{name}")).ok_or_else(invalid)?;
                files.insert(format!("{relative}/{table}.parquet"), reference.clone());
                evidence.push(format!("{relative}/{table}.parquet"));
            }
        }
        if let Some(reference) = binding["account_identity"]["identity"].get("shared_market_ref") {
            let name = format!("inputs/{}.zip", wire::text(reference, "sha256"));
            files.insert(name.clone(), reference.clone());
            evidence.push(name);
        }
        for key in ["input_ref", "orders_ref", "legacy_ref"] {
            if let Some(reference) = binding.get(key) {
                let name = format!("inputs/{}.json", wire::text(reference,"sha256"));
                files.insert(name.clone(), reference.clone());
                if !evidence.contains(&name) { evidence.push(name); }
            }
        }
        let mut table_schemas = Map::new();
        for (name, reference) in refs {
            let file = format!("{name}.parquet");
            if !account.is_alias {
                files.insert(format!("{relative}/{file}"), reference.clone());
                if trend_round {
                    let shape = table_schema(&folder.join(&file))?;
                    table_schemas.insert(name.clone(), json!({"file":file,"sha256":reference["sha256"],
                        "rows":shape["rows"],"columns":shape["columns"]}));
                }
            }
            evidence.push(format!("{relative}/{file}"));
        }
        if !account.is_alias {
            let audit_raw = wire::canonical(&audit)?;
            if stock_contract == Some("dividend_search") {
                files.insert(format!("{relative}/order_audit.json"), create(&folder.join("order_audit.json"),audit_raw.as_bytes())?);
                evidence.push(format!("{relative}/order_audit.json"));
                let summary = stock_round.as_ref().ok_or_else(invalid)?.latest_summary()?;
                files.insert(format!("{relative}/audit.json"), create(&folder.join("audit.json"),wire::canonical(summary)?.as_bytes())?);
            } else {
                files.insert(format!("{relative}/audit.json"), create(&folder.join("audit.json"),audit_raw.as_bytes())?);
            }
        }
        evidence.push(format!("{relative}/audit.json"));
        if trend_round {
            let identity = &binding["account_identity"]["identity"];
            if wire::hash(identity)? != account.id || audit["status"] != "passed" {
                return Err(Error::bad("trend_order_account_identity_differs"));
            }
            if !account.is_alias {
                let manifest = json!({"identity":identity,"audit":audit,"tables":table_schemas});
                files.insert(format!("{relative}/manifest.json"), create(&folder.join("manifest.json"),wire::canonical(&manifest)?.as_bytes())?);
            }
            evidence.push(format!("{relative}/manifest.json"));
        }
        let mut signed_row = account.row.clone();
        signed_row["computation_id"] = json!(account.id);
        signed_row["evidence"] = json!(evidence);
        signed.push(signed_row);
        audits.push(json!({"account":account.row,"computation_id":account.id,"audit":audit,
            "tables":refs.keys().collect::<Vec<_>>() }));
        Ok(())
    })?;
    let admitted = prepared.admission_files.get("admission.json").map(|raw| wire::parse(raw)).transpose()?;
    let status = formation_status(formation_authenticated(plan, admitted.as_ref()));
    let mut report = json!({"audit_version":AUDIT,"accounts":signed,"account_audits":audits,
        "evaluation":{"scope":"strategy_orders_engineering","qualification":qualification(&status),
            "stress_reference":{"schema":"qr-advisory-stress-v1","purpose":"research_reference_only",
                "status":"unavailable","reason":"This order-stream interface does not calculate advisory stress assessments."}}});
    if !research_refs.is_empty() {
        report["evaluation"]["research_admission"] = Value::Object(research_refs);
    }
    if plan["execution"]["formation_contract"] == "trend_round" {
        let mut round = trend_evaluation.ok_or_else(invalid)?;
        if let Some(reference) = plan["execution"]["source_execution"].get("passive_reference") {
            add_passive_accounts(&mut round, reference, release, &prepared, plan)?;
            report["evaluation"]["passive_reference"] = reference.clone();
        }
        round.finish(&mut report["evaluation"])?;
        report["audit_version"] = json!(TREND_COST_AUDIT);
        report["evaluation"]["cost_policy"] = json!(TREND_COST_POLICY);
        report["evaluation"]["scenario_slippage_bps"] = trend_rates(&report)?;
    }
    if plan["execution"]["formation_contract"] == TREND_STOCK_RULE {
        if let Some(reference)=plan["execution"]["source_execution"].get("passive_reference") {
            report["evaluation"]["referenced_stock_accounts"]=stock_passive_accounts(reference,release,&prepared,plan)?;
            report["evaluation"]["passive_reference"]=reference.clone();
        }
    }
    if plan["execution"]["formation_contract"] == "trend_diagnostic" {
        report["evaluation"]["diagnostic_references"] = formation.as_ref().ok_or_else(invalid)?["diagnostic_references"].clone();
    }
    if dcs.is_some() {
        report["evaluation"]["comparisons"] = json!(crate::worker_dividend::compare_order_accounts(&dcs_summaries)?);
        report["evaluation"]["accounts"] = json!(dcs_summaries);
        report["evaluation"]["stress_reference"] = dcs_stress.finish(len)?;
    }
    if let Some(round) = stock_round { round.finish(&mut report["evaluation"], fire)?; }
    if let Some((_, ready)) = aer {
        let computed = crate::aer_evaluation::evaluate_checked_rows(
            source, receipt["accounts"].as_array().ok_or_else(invalid)?,
            report["account_audits"].as_array().ok_or_else(invalid)?, &ready, &receipt["plan_sha256"],
        ).map_err(Error::bad)?;
        for key in ["activity", "comparisons", "stress_reference"] {
            report["evaluation"][key] = computed[key].clone();
        }
    }
    let files = Value::Object(files);
    check_copied_tables(receipt, &files, trend_round)?;
    Ok((report,files))
}

fn verified_passive_origin(reference:&Value,release:&Path,prepared:&Prepared,plan:&Value)->Result<(Value,Value)> {
    let settings = wire::parse(&fs::read(release.join("installation.json")).map_err(|_|invalid())?)?;
    let store = crate::queue::Store::new(wire::text(&settings,"store_prefix"), wire::text(&settings,"environment"))?;
    let run = wire::text(reference, "run_id");
    if !wire::run_id(run) { return Err(invalid()); }
    let job = store.get(run)?.ok_or_else(invalid)?;
    let envelope = &job["attestation"];
    crate::attestation::check_registered(&job, envelope)?;
    let load = |r: &Value| wire::parse(&read_object(&prepared.root, r)?);
    let prior = load(&reference["plan_ref"])?;
    let mut origin = settings.clone();
    origin["build_sha256"] = reference["build_sha256"].clone();
    let manifest = crate::attestation::verify_manifest(envelope, &origin, &prior, run)?;
    let execution = &plan["execution"]["source_execution"];
    let source = &prior["execution"]["source_execution"];
    // Cross-build reuse is limited to builds named by the operator at installation.
    if (origin["build_sha256"] != settings["build_sha256"] && !settings["passive_reference_builds"]
        .as_array().is_some_and(|builds|builds.contains(&origin["build_sha256"])))
        || job["plan_sha256"] != manifest["plan_sha256"] || manifest["artifact_ref"] != reference["artifact"]
        || prior["trial_id"] != reference["trial_id"] || prior["definition_sha256"] != reference["definition_sha256"]
        || prior["execution"]["formation_contract"] != plan["execution"]["formation_contract"]
        || manifest["evaluation"]["qualification"]["formation_authenticated"] != true
        || ["cohort","runtime_ref","initial_cash","cost_policy","opening_policy"].iter().any(|k|source[*k] != execution[*k]) {
        return Err(invalid());
    }
    Ok((prior,manifest.clone()))
}

fn stock_passive_accounts(reference:&Value,release:&Path,prepared:&Prepared,plan:&Value)->Result<Value> {
    let (prior,manifest)=verified_passive_origin(reference,release,prepared,plan)?;
    let names:BTreeSet<_>=reference["roles"].as_array().ok_or_else(invalid)?.iter()
        .map(|v|v.as_str().ok_or_else(invalid)).collect::<Result<_>>()?;
    let proof=&prepared.formation.as_ref().ok_or_else(invalid)?["details"];
    let old_admission=wire::parse(&read_object(&prepared.root,&prior["execution"]["admission_ref"])?)?;
    let old_proof=wire::parse(&read_object(&prepared.root,&old_admission["formation_ref"])?)?;
    let details=&old_proof["details"];
    if names.is_empty() || proof["passive_roles"]!=reference["roles"] ||
        names.iter().any(|role| !proof["targets"][*role].is_array()
            || details["targets"][*role]!=proof["targets"][*role]
            || details["roles"][*role]!=proof["roles"][*role]
            || !matches!(proof["roles"][*role]["signal"].as_str(),Some("liquidity"|"equal")))
        || proof["program"]!=details["program"] || proof["runtime_ref"]!=details["runtime_ref"] {
        return Err(invalid());
    }
    let mut books=Vec::new();
    let mut covered=BTreeSet::new();
    let mut checksums=Vec::new();
    for a in manifest["accounts"].as_array().ok_or_else(invalid)? {
        let role=wire::text(a,"role");
        if !names.contains(role) {continue;}
        let scenario=wire::text(a,"scenario");
        if !matches!(scenario,"normal"|"cost"|"delay") || !covered.insert((role,scenario)) {return Err(invalid());}
        let mut tables=Map::new();
        let mut ordered=Vec::new();
        for item in a["evidence"].as_array().ok_or_else(invalid)? {
            let path=wire::text(item,"path");
            if let Some((folder,name))=path.rsplit_once('/') {
                if folder==format!("accounts/{}",wire::text(a,"computation_id")) && name.ends_with(".parquet") {
                    let r=json!({"sha256":item["sha256"],"bytes":item["bytes"]});
                    read_object(&prepared.root,&r)?;
                    ordered.push(json!({"name":name,"bytes":r["bytes"],"sha256":r["sha256"]}));
                    tables.insert(name.to_owned(),r);
                }
            }
        }
        if tables.len()!=8 {return Err(invalid());}
        checksums.push(json!({"role":role,"cohort":a["cohort"],"scenario":scenario,"computation_id":a["computation_id"],"tables":ordered}));
        books.push(json!({"role":role,"cohort":a["cohort"],"scenario":scenario,"computation_id":a["computation_id"],"tables":tables}));
    }
    if covered.len()!=names.len()*3 || reference["accounts_sha256"]!=wire::hash(&json!(checksums))? {return Err(invalid());}
    Ok(json!(books))
}

/// Use the prior completed job as authority for the comparison. The submitted
/// run keeps its own active account matrix and never claims to have replayed
/// these referenced accounts.
fn add_passive_accounts(round: &mut crate::trend_order_evaluation::Round, reference: &Value,
    release: &Path, prepared: &Prepared, plan: &Value) -> Result<()> {
    let (prior,manifest)=verified_passive_origin(reference,release,prepared,plan)?;
    let load = |r: &Value| wire::parse(&read_object(&prepared.root, r)?);
    let grids = |proof: &Value| -> Result<Value> {
        let study = load(&proof["formed_study_ref"])?;
        let formation = load(&study["formation_ref"])?;
        load(&formation["targets"])
    };
    let original = load(&prior["execution"]["admission_ref"])?;
    let old = grids(&load(&original["formation_ref"])?)?;
    let new = grids(prepared.formation.as_ref().ok_or_else(invalid)?)?;
    let names: BTreeSet<_> = reference["roles"].as_array().ok_or_else(invalid)?.iter()
        .map(|v| v.as_str().ok_or_else(invalid)).collect::<Result<_>>()?;
    for role in &names {
        if !role.strip_prefix("Passive-Full-Equal-").or_else(||role.strip_prefix("Passive-Top20-Liq-"))
            .is_some_and(|step|step.parse::<usize>().is_ok_and(|n|n>0))
            || !new[*role].is_object() || new[*role] != old[*role] { return Err(invalid()); }
    }
    let mut covered = BTreeSet::new();
    for account in manifest["accounts"].as_array().ok_or_else(invalid)? {
        let role = wire::text(account,"role");
        if !names.contains(role) { continue; }
        let scenario = wire::text(account,"scenario");
        if !matches!(scenario, "normal"|"cost"|"delay") || !covered.insert((role,scenario)) { return Err(invalid()); }
        let member = format!("accounts/{}/daily_equity.parquet", wire::text(account, "computation_id"));
        let table = account["evidence"].as_array().ok_or_else(invalid)?.iter().find(|r| r["path"] == member).ok_or_else(invalid)?;
        round.reference_account(account, &manifest["evaluation"], read_object(&prepared.root, &json!({
            "sha256":table["sha256"], "bytes":table["bytes"]}))?)?;
    }
    if names.is_empty() || covered.len() != names.len()*3 { return Err(invalid()); }
    Ok(())
}

pub(crate) fn archived_member(name: &str, plan: &Value) -> bool {
    name.starts_with("inputs/") || (name.starts_with("research/") && name != "research/admission.json")
        || (plan["execution"]["formation_contract"] == "fire_historical_cost" && name.split_once('/')
            .and_then(|(_, file)| file.strip_suffix(".parquet"))
            .is_some_and(|table| crate::stock_order_formation::FIRE_TABLES.contains(&table)))
}

fn check_copied_tables(receipt: &Value, files: &Value, trend: bool) -> Result<()> {
    for account in receipt["accounts"].as_array().ok_or_else(invalid)? {
        let directory = signed_account_dir(wire::text(account, "computation_id"), trend);
        for (table, reference) in account["tables"].as_object().ok_or_else(invalid)? {
            if files.get(format!("{directory}/{table}.parquet")) != Some(reference) {
                return Err(Error::bad("verified_evidence_changed"));
            }
        }
    }
    Ok(())
}

pub(crate) fn check_delivery(plan: &Value, report: &Value, files: &Value) -> Result<()> {
    worker::checked_audit(plan,report)?;
    worker::checked_audit_files(report,files)?;
    native_sealing::validate_plan_stress(plan,&report["evaluation"])?;
    let rows = report["accounts"].as_array().ok_or_else(invalid)?;
    let audits = report["account_audits"].as_array().filter(|a|a.len()==rows.len()).ok_or_else(invalid)?;
    let bindings = plan["execution"]["accounts"].as_array().filter(|a|a.len()==rows.len()).ok_or_else(invalid)?;
    let required_formation = formation_evidence(plan)?;
    let admitted = if let Some(reference) = plan["execution"].get("admission_ref") {
        let refs = report["evaluation"]["research_admission"].as_object().ok_or_else(invalid)?;
        require_formation_evidence(plan, &refs.keys().filter_map(|name|
            name.strip_prefix("research/").map(str::to_owned)).collect())?;
        let etf_roles: BTreeSet<_> = bindings.iter().filter(|binding| binding["account_rule"] == FORMED_ETF_RULE)
            .map(|binding| wire::text(binding, "role")).collect();
        let trend_roles: BTreeSet<_> = bindings.iter().filter(|binding| binding["account_rule"] == OBSERVED_TREND_RULE)
            .map(|binding| wire::text(binding, "role")).collect();
        let mut allowed: BTreeSet<_> = RESEARCH_EVIDENCE.iter().map(|key| format!("research/{key}.json")).collect();
        allowed.insert("research/admission.json".to_owned());
        allowed.extend(required_formation.into_iter().map(|name| format!("research/{name}")));
        for role in etf_roles {
            for table in ["frozen_targets", "formation_receipt"] {
                allowed.insert(format!("research/{role}-{table}.parquet"));
            }
        }
        let required = allowed.clone();
        let includes_trend = trend_roles.iter().any(|role| refs.contains_key(&format!("research/{role}-targets.parquet"))
            || refs.contains_key(&format!("research/{role}-receipt.parquet")));
        if plan["execution"].get("formation_contract").is_none() && includes_trend {
            for role in trend_roles {
                for table in ["targets", "receipt"] {
                    allowed.insert(format!("research/{role}-{table}.parquet"));
                }
            }
        }
        if plan["lane"] == "a_share_dividend_income" && bindings.iter().all(|binding| binding["account_rule"] == FORMED_STOCK_RULE)
            && plan["execution"].get("formation_contract").is_none() && refs.contains_key("research/formation.parquet") {
            allowed.insert("research/formation.parquet".to_owned());
        }
        if refs.keys().ne(allowed.iter()) || !required.iter().all(|key| refs.contains_key(key))
            || refs.get("research/admission.json") != Some(reference)
            || refs.iter().any(|(name, reference)| !orders_admission::reference(reference) || files[name] != *reference) {
            return Err(invalid());
        }
        Some(refs)
    } else {
        if report["evaluation"].get("research_admission").is_some() { return Err(invalid()); }
        None
    };
    let trend = campaign_books(plan);
    let mut names = BTreeSet::new();
    let plan_sha256 = wire::hash(plan)?;
    for (i, ((row,audit),binding)) in rows.iter().zip(audits).zip(bindings).enumerate() {
        let id = wire::text(row,"computation_id");
        if id != account_id(plan,&plan_sha256,binding)? || audit["computation_id"] != id || audit["audit"]["status"] != "passed"
            || ["role","cohort","scenario"].iter().any(|key|audit["account"][*key] != row[*key] || row[*key] != binding[*key]) {
            return Err(invalid());
        }
        let evidence = row["evidence"].as_array().ok_or_else(invalid)?;
        let tables = audit["tables"].as_array().ok_or_else(invalid)?;
        if !valid_binding(binding) { return Err(invalid()); }
        let actual_tables = tables.iter().map(|name|name.as_str().ok_or_else(invalid))
            .collect::<Result<BTreeSet<_>>>()?;
        let (required,allowed) = if binding["account_rule"] == OBSERVED_TREND_RULE {
            let names = BTreeSet::from(TREND_TABLES);
            (names.clone(), names)
        } else if binding["account_rule"] == ETF_RULE || binding["account_rule"] == FORMED_ETF_RULE {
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
        let relative = signed_account_dir(id, trend);
        let mut expected = BTreeSet::from([format!("{relative}/audit.json")]);
        let summary_audit = plan["execution"]["formation_contract"] == "dividend_search";
        if summary_audit {
            let summary = &report["evaluation"]["accounts"][i];
            if ["role","cohort","scenario"].iter().any(|key| summary[*key]!=row[*key]) { return Err(invalid()); }
            let raw = wire::canonical(summary)?;
            if files[format!("{relative}/audit.json")] != json!({"sha256":wire::sha256(raw.as_bytes()),"bytes":raw.len()}) {
                return Err(invalid());
            }
            expected.insert(format!("{relative}/order_audit.json"));
        }
        if plan["execution"]["formation_contract"] == "fire_historical_cost" {
            for table in crate::stock_order_formation::FIRE_TABLES {
                let path = format!("{relative}/{table}.parquet");
                let proof = format!("research/fire-{i:03}-{table}.parquet");
                if files[&path] != files[&proof] { return Err(invalid()); }
                expected.insert(path);
            }
        }
        if trend {
            expected.insert(format!("{relative}/manifest.json"));
        }
        if let Some(refs) = admitted { expected.extend(refs.keys().cloned()); }
        if let Some(reference) = binding["account_identity"]["identity"].get("shared_market_ref") {
            let name = format!("inputs/{}.zip", wire::text(reference, "sha256"));
            if !orders_admission::reference(reference) || files[&name] != *reference { return Err(invalid()); }
            expected.insert(name);
        }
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
            expected.insert(format!("{relative}/{name}.parquet"));
        }
        let actual = evidence.iter().map(|name|name.as_str().map(str::to_owned).ok_or_else(invalid))
            .collect::<Result<BTreeSet<_>>>()?;
        if actual != expected || actual.len() != evidence.len() { return Err(invalid()); }
        for name in evidence { names.insert(name.as_str().ok_or_else(invalid)?.to_owned()); }
        let audit_file = if summary_audit { "order_audit.json" } else { "audit.json" };
        let key = format!("{relative}/{audit_file}");
        let raw = wire::canonical(&audit["audit"])?;
        if files[key.as_str()]["sha256"] != wire::sha256(raw.as_bytes()) || files[key.as_str()]["bytes"] != raw.len() {
            return Err(invalid());
        }
        if trend {
            let path = format!("{relative}/manifest.json");
            let manifest_ref = files.get(&path).filter(|value| wire::fields(value, &["sha256", "bytes"]))
                .ok_or_else(invalid)?;
            if !wire::digest(wire::text(manifest_ref, "sha256")) || manifest_ref["bytes"].as_u64().is_none_or(|size| size == 0) {
                return Err(invalid());
            }
        }
    }
    let etf_round = plan["execution"]["formation_contract"]=="trend_round";
    if etf_round && (report["evaluation"]["cost_policy"] != TREND_COST_POLICY
        || report["evaluation"]["scenario_slippage_bps"] != trend_rates(report)?
        || report["evaluation"].get("minimum_rebalance_notional").is_some()) {
        return Err(invalid());
    }
    if !supports(plan) || report["audit_version"] != if etf_round { TREND_COST_AUDIT } else { AUDIT }
        || report["evaluation"]["scope"] != if etf_round { "trend_following_round" } else { "strategy_orders_engineering" }
        || report["evaluation"]["qualification"] != qualification(&formation_status(admitted.is_some() && plan["execution"]["formation_contract"].is_string()))
        || files.as_object().is_none_or(|m|m.keys().ne(names.iter())) { return Err(invalid()); }
    Ok(())
}

fn trend_rates(report: &Value) -> Result<Value> {
    let mut rates = Map::new();
    for row in report["account_audits"].as_array().ok_or_else(invalid)? {
        let scenario = wire::text(&row["account"], "scenario");
        let expected = match scenario { "normal" | "delay" => 25, "cost" => 50, _ => return Err(invalid()) };
        let audited = &row["audit"]["execution_cost"];
        if audited["slippage_bps"] != expected || ["commission_cny", "slippage_cny"].iter()
            .any(|key| audited[*key].as_f64().is_none_or(|n| !n.is_finite() || n < 0.0)) {
            return Err(invalid());
        }
        rates.insert(scenario.into(), audited["slippage_bps"].clone());
    }
    if rates.len() != 3 { return Err(invalid()); }
    Ok(Value::Object(rates))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn u14_manual_or_mutated_orders_marked_formation_unauthenticated() {
        let row = json!({"orders_ref":{"sha256":"a".repeat(64),"bytes":12},
                         "input_ref":{"sha256":"b".repeat(64),"bytes":50}});
        let plan = json!({"execution":{"formation_contract":"dividend_search","accounts":[row]}});
        let proof = json!({"schema":"qr-research-order-admission-v2","formation_contract":"dividend_search","accounts":[row]});
        assert!(formation_authenticated(&plan, Some(&proof)));
        let mut modified = plan.clone();
        modified["execution"]["accounts"][0]["orders_ref"]["sha256"] = json!(wire::hash(&json!([{"quantity":101}])).unwrap());
        for authenticated in [formation_authenticated(&modified, Some(&proof)), formation_authenticated(&plan, None)] {
            let metadata = crate::queue::status(&json!({"formation_authenticated":authenticated}));
            assert_eq!(metadata["formation_authenticated"], false);
            assert_eq!(metadata["limitations"]["formation_unauthenticated"]["status"], "confirmed");
            println!("U14_RECEIPT={metadata}");
        }
    }

    #[test]
    fn stock_trend_fixture_replay_audit() {
        use std::time::Instant;
        // The engineering Python test writes the same bytes as the research adapter.
        let Some(root) = std::env::var_os("QR_STOCK_ENGINE_FIXTURE") else { return; };
        let root = Path::new(&root);
        let output = root.join(std::env::var("QR_BACKTEST_MAX_WORKERS").unwrap());
        fs::create_dir(&output).unwrap();
        if root.join("plan.json").exists() {
            let plan=wire::parse(&fs::read(root.join("plan.json")).unwrap()).unwrap();
            let release=root.join("release");
            let origin=preflight(&plan,&release).unwrap();
            let source=output.join("accounts");
            fs::create_dir(&source).unwrap();
            let mut cache=MarketCache::default();
            let replay=replay_cached(&plan,&release,&origin,&source,&mut cache).unwrap();
            let packet=json!({"plan":plan,"origin":origin,"replay_receipt":replay});
            let (report,files)=audit_cached(&packet,&release,&source,&output,&mut cache).unwrap();
            check_delivery(&plan,&report,&files).unwrap();
            fs::write(output.join("metrics.json"),serde_json::to_vec(&report).unwrap()).unwrap();
            return;
        }
        let bindings: Vec<Value> = serde_json::from_slice(&fs::read(root.join("bindings.json")).unwrap()).unwrap();
        let mut cache = crate::stock_shared_market::Cache::default();
        let mut reads = 0;
        let start = Instant::now();
        let mut accounts = Vec::new();
        let mut orders_elapsed = 0.0;
        for (i,binding) in bindings.iter().enumerate() {
            let input = cache.bind(binding, |_| {
                reads += 1; Ok(fs::read(root.join("market.zip")).unwrap())
            }).unwrap();
            let formation = Instant::now();
            let orders = stock_cash_account::form_orders(&input).unwrap();
            orders_elapsed += formation.elapsed().as_secs_f64();
            let scenario=crate::stock_order_formation::formed_scenario("trend_following",&input).unwrap();
            assert_eq!(binding["scenario"],scenario);
            accounts.push(Account { row:json!({"role":i,"scenario":scenario}), input:Arc::new(OrderInput::FormedStock(input)),
                orders:Arc::new(orders), grid:None,legacy:None,formation:None,id:format!("account-{i}"),is_alias:false,remaining_aliases:0 });
        }
        assert_eq!(reads,1);
        let decode_bind = start.elapsed().as_secs_f64()-orders_elapsed;
        let start = Instant::now();
        resource_governor::CAPTURED_DECISIONS.set(Some(Vec::new()));
        let budget=256 << 20;
        let refs=resource_governor::governed_map(&accounts,budget,|a|replay_account(a,&output)).unwrap();
        let replay=start.elapsed().as_secs_f64();
        let start = Instant::now();
        let pairs:Vec<_>=accounts.iter().zip(&refs).collect();
        let audits=resource_governor::governed_map(&pairs,budget,|(a,r)|
            audit_account(a,&json!({"tables":r}),&output,None)).unwrap();
        let audit=start.elapsed().as_secs_f64();
        assert!(audits.iter().all(|r| r.audit["status"]=="passed" && r.tables.len()==8));
        let workers:Vec<_>=resource_governor::CAPTURED_DECISIONS.take().unwrap().iter().map(|d|d.workers).collect();
        #[cfg(windows)]
        let peak_working_set_bytes = {
            #[repr(C)]
            #[derive(Default)]
            struct Counters { size:u32, faults:u32, peak_working_set:usize, other:[usize;7] }
            #[link(name="psapi")]
            extern "system" { fn GetProcessMemoryInfo(h:isize,p:*mut Counters,n:u32)->i32; }
            let mut v=Counters::default();
            v.size=std::mem::size_of::<Counters>() as u32;
            assert_ne!(unsafe { GetProcessMemoryInfo(-1,&mut v,v.size) },0);
            v.peak_working_set
        };
        #[cfg(not(windows))]
        let peak_working_set_bytes:Option<usize>=None;
        let metrics=json!({"peak_working_set_bytes":peak_working_set_bytes,"workers":workers,"market_reads":reads,"decode_and_bind_s":decode_bind,"formation_s":orders_elapsed,
            "replay_s":replay,"audit_s":audit,"tables":refs,"accounts":accounts.len()});
        fs::write(output.join("metrics.json"),serde_json::to_vec(&metrics).unwrap()).unwrap();
        let a=&accounts[0];
        let original=&refs[0];
        for name in original.keys() {
            let file=output.join(&a.id).join(format!("{name}.parquet"));
            let bytes=fs::read(&file).unwrap();
            fs::write(&file,&bytes[..bytes.len()-1]).unwrap();
            assert!(audit_account(a,&json!({"tables":original}),&output,None).is_err());
            fs::write(file,bytes).unwrap();
        }
        let OrderInput::FormedStock(input)=a.input.as_ref() else { unreachable!() };
        if !a.orders.is_empty() {
            assert!(stock_cash_account::replay_formed_orders(input,&a.orders[1..]).is_err());
            let mut altered=input.clone();
            altered.targets.clear();
            assert!(stock_cash_account::replay_formed_orders(&altered,&a.orders).is_err());
        }
    }

    // Freeze both the valid shared-account plan and its invalid alias variants.
    fn trend_alias_fixture(root: &Path, sessions: usize, shared: bool) -> (Value, Value, Vec<Value>) {
        let archive = root.join("archive");
        let release = root.join("release");
        let admissions = release.join("order-admissions");
        fs::create_dir(&archive).unwrap();
        fs::create_dir_all(&admissions).unwrap();
        let archive = archive.canonicalize().unwrap();
        let write_json = |path: &Path, value: &Value| {
            create(path, wire::canonical(value).unwrap().as_bytes()).unwrap()
        };
        write_json(&release.join("installation.json"), &json!({"environment":"engineering","archive_root":archive}));
        let put_bytes = |raw: &[u8]| {
            let sha = wire::sha256(raw);
            let path = archive.join("quant_research/objects/sha256").join(&sha[..2]).join(&sha[2..4]).join(&sha);
            fs::create_dir_all(path.parent().unwrap()).unwrap();
            fs::write(path, raw).unwrap();
            json!({"sha256":sha,"bytes":raw.len()})
        };
        let put = |value: &Value| put_bytes(wire::canonical(value).unwrap().as_bytes());
        use chrono::Datelike;
        let days: Vec<_> = chrono::NaiveDate::from_ymd_opt(2024, 1, 2).unwrap().iter_days()
            .filter(|d| d.weekday().number_from_monday() <= 5)
            .take(sessions).map(|d| d.to_string()).collect();
        let symbol = "510300.SH";
        let cohort = "continuous";
        let quote = json!({"open":4.0,"close":4.0,"high":4.0,"low":4.0,"volume":1000.0,
            "pre_close":4.0,"observed_open":4.0,"up_limit":4.4,"down_limit":3.6,
            "valuation_only":false,"opening_halt":false,"full_session_halt":false});
        let quotes: Map<_, _> = days.iter().map(|day| (day.to_string(), json!({(symbol):quote}))).collect();
        let input = |delay: usize, bps: u64| json!({"schema":"qr-trend-orders-v1","account":{
            "schema":"qr-trend-v2-close-targets-v1","sessions":days,"initial_cash":100000.0,"delay":delay,
            "slippage_bps":bps,"quotes":quotes,"targets":{},"opening_policy":OBSERVED_TREND_RULE}});
        let shared_ref = shared.then(|| {
            use std::io::Cursor;
            let mut zip = zip::ZipWriter::new(Cursor::new(Vec::new()));
            let options = zip::write::SimpleFileOptions::default();
            for (name, data) in [("metadata.json", json!({"schema":"qr-trend-market-v1","sessions":days,
                "symbols":[symbol],"corporate_actions":[]})), ("0", json!(days.iter().enumerate()
                    .map(|(i,_)| json!([i,quote])).collect::<Vec<_>>()))] {
                zip.start_file(name, options).unwrap();
                zip.write_all(&serde_json::to_vec(&data).unwrap()).unwrap();
            }
            put_bytes(&zip.finish().unwrap().into_inner())
        });
        let mut roles = vec!["candidate", "family_mix", "direct_control"];
        if shared { roles.push("second_control"); }
        let declarations: Map<_,_> = roles.iter().map(|&name| (name.to_owned(), json!({}))).collect();
        let strategy = put(&json!({"candidate_id":"suite","roles":declarations,
            "candidates":{"case":"candidate"},"controls":{"case":roles[2..].to_vec()}}));
        let market = put(&json!({"fixture":"market"}));
        let mut bindings = Vec::new();
        let mut rows = Vec::new();
        let mut traces = Map::new();
        let mut members = Map::new();
        let mut signal_tables = Map::new();
        let mut assets = Map::new();
        let market_input = crate::trend_replay::ObservedOrders::decode(input(1, 25)["account"].clone()).unwrap();
        let cash_book = market_input.replay_orders(&[], None).unwrap();
        let formation_tables = crate::trend_base_tables::encode_native_book(&cash_book).unwrap();
        for role in roles {
            assets.insert(role.to_owned(), json!([symbol]));
            let mut files = Map::new();
            for (label, source) in [("targets", "targets.parquet"), ("receipt", "decisions.parquet")] {
                let name = format!("{role}-{label}.parquet");
                let reference = put_bytes(&formation_tables[source]);
                files.insert(label.to_owned(), json!({"path":format!("formations/{name}"),"sha256":reference["sha256"]}));
                members.insert(name, reference);
            }
            signal_tables.insert(role.to_owned(), json!({"files":files}));
            let funded = role != "family_mix";
            for (scenario, delay, bps, cost) in [("normal", 1, 25, 1.0), ("cost", 1, 50, 2.0), ("delay", 2, 25, 1.0)] {
                let row = json!({"role":role,"cohort":cohort,"scenario":scenario});
                let orders = if funded { json!([{"trade_date":days[delay],"ts_code":symbol,"side":"buy","quantity":100,
                    "price":{"rule":"market_open"}}]) } else { json!([]) };
                let mut trace = Map::new();
                for (i, day) in days[..days.len()-1].iter().enumerate() {
                    let buy = i == 0 && funded;
                    let targets = if buy { json!({(symbol):{"target_weight":0.2}}) } else { json!({}) };
                    let orders = if buy { json!([{"symbol":symbol,"action":"buy","shares":100}]) } else { json!([]) };
                    trace.insert(day.to_string(), json!({"target_order":if buy {vec![symbol]} else {vec![]},
                        "decision":{"decision_date":day,"decision_model":"fixture",
                            "target_portfolio":{"target_positions":targets},"orders":orders}}));
                }
                let mut identity = json!({"funded":funded,"cost_policy":TREND_COST_POLICY,"initial_cash":100000.0,
                    "withdrawal":false,"delay":delay,"slippage_bps":bps,"cost":cost});
                traces.insert(format!("{role}/{cohort}/{scenario}"), Value::Object(trace));
                let mut binding = row.clone();
                binding["account_rule"] = json!(OBSERVED_TREND_RULE);
                let mut bound = input(delay, bps);
                if let Some(reference) = &shared_ref {
                    let parameters = bound["account"].as_object_mut().unwrap();
                    parameters.remove("sessions");
                    parameters.remove("quotes");
                    parameters.insert("opening_buy_allocation".into(), Value::Null);
                    bound = json!({"schema":"qr-trend-orders-v2","account":parameters,"carriers":[symbol],"market_ref":reference});
                    identity["shared_market_ref"] = reference.clone();
                }
                binding["input_ref"] = put(&bound);
                binding["orders_ref"] = put(&orders);
                binding["account_identity"] = json!({"identity":identity,"account_id":wire::hash(&identity).unwrap()});
                rows.push(row);
                bindings.push(binding);
            }
        }
        let formation = json!({"schema":"qr-order-formation-v1","accounts":traces,
            "members":members,"signal_tables":signal_tables,"evaluation_inputs":{"assets":assets,
                "attribution_unavailable":"synthetic fixture","opening_policy":OBSERVED_TREND_RULE}});
        let make_plan = |bindings: &[Value], formation: &Value| {
            let admission = json!({"schema":"qr-research-order-admission-v2","trial_id":"shared-orders","task_id":"task",
                "lane":"trend_following","principal":"research","build_sha256":"c".repeat(64),"accounts":bindings,
                "strategy_ref":strategy,"market_ref":market,"formation_ref":put(formation),"formation_contract":"trend_round",
                "clock":{"information_cutoff":days.last().unwrap(),"execution_phase":"open","timezone":"Asia/Shanghai"}});
            let sha = wire::hash(&admission).unwrap();
            let path = admissions.join(format!("{sha}.json"));
            let reference = write_json(&path, &admission);
            json!({"schema":"qr-backtest-plan-v1","trial_id":"shared-orders","task_id":"task","lane":"trend_following",
                "definition_sha256":"a".repeat(64),"plan_revision":"b".repeat(64),"build_sha256":"c".repeat(64),
                "principals":["research"],"runner":"historical","execution":{"schema":SCHEMA,"accounts":bindings,
                    "formation_contract":"trend_round","admission_ref":reference},"accounts":rows,"disclosure":"owner"})
        };
        let plan = make_plan(&bindings, &formation);
        let mut changed = plan.clone();
        changed["execution"]["accounts"][0]["orders_ref"] = put(&json!([{"trade_date":days[1],
            "ts_code":symbol,"side":"buy","quantity":101,"price":{"rule":"market_open"}}]));
        let mut changed_input = input(1, 25);
        changed_input["account"]["quotes"][days[1].as_str()][symbol]["volume"] = json!(1100.0);
        let mut changed_bindings = bindings.clone();
        changed_bindings[6]["input_ref"] = put(&changed_input);
        let input_differs = make_plan(&changed_bindings, &formation);
        changed_bindings = bindings.clone();
        changed_bindings[6]["orders_ref"] = put(&json!([{"trade_date":days[1],"ts_code":symbol,"side":"buy",
            "quantity":200,"price":{"rule":"market_open"}}]));
        let mut changed_orders = formation.clone();
        changed_orders["accounts"]["direct_control/continuous/normal"][days[0].as_str()]["decision"]["orders"][0]["shares"] = json!(200);
        let orders_differ = make_plan(&changed_bindings, &changed_orders);
        let mut changed_trace = formation.clone();
        changed_trace["accounts"]["direct_control/continuous/normal"][days[0].as_str()]["decision"]["decision_model"] = json!("changed");
        let trace_differs = make_plan(&bindings, &changed_trace);
        (plan, changed, vec![input_differs, orders_differ, trace_differs])
    }

    #[test]
    fn trend_order_aliases_share_one_audited_book_and_keep_every_role() {
        let prefix = "trend-order-aliases";
        let root = crate::worker_fixture::create(prefix);
        let release = root.join("release");
        let (plan, changed, invalid_aliases) = trend_alias_fixture(&root, 4, false);
        let origin = preflight(&plan, &release).unwrap();
        assert_eq!(orders_admission::load(&release, &changed).unwrap_err().code, "invalid_research_order_admission");
        for damage_receipt in [true, false] {
            let work = root.join(format!("audit-{damage_receipt}"));
            let source = work.join("accounts");
            fs::create_dir_all(&source).unwrap();
            let mut receipt = replay(&plan, &release, &origin, &source).unwrap();
            assert_eq!(source.read_dir().unwrap().count(), 6);
            assert_eq!(receipt["accounts"].as_array().unwrap().len(), 9);
            for i in 0..3 {
                assert_eq!(receipt["accounts"][i]["computation_id"], receipt["accounts"][i+6]["computation_id"]);
                assert_eq!(receipt["accounts"][i]["tables"], receipt["accounts"][i+6]["tables"]);
            }
            if damage_receipt {
                receipt["accounts"][6]["tables"]["daily_equity"]["sha256"] = json!("f".repeat(64));
            }
            let packet = json!({"plan":plan,"origin":origin,"replay_receipt":receipt});
            let audited = audit(&packet, &release, &source, &work);
            if damage_receipt {
                assert_eq!(audited.unwrap_err().code, "verified_evidence_changed");
                continue;
            }
            let (report, files) = audited.unwrap();
            check_delivery(&plan, &report, &files).unwrap();
            assert_eq!(report["evaluation"]["qualification"]["formation_authenticated"], true);
            assert_eq!(report["accounts"].as_array().unwrap().len(), 9);
            assert_eq!(report["account_audits"].as_array().unwrap().len(), 9);
            assert_eq!(report["evaluation"]["activity"].as_object().unwrap().len(), 9);
            for i in 0..3 {
                assert_eq!(report["accounts"][i]["evidence"], report["accounts"][i+6]["evidence"]);
                assert_eq!(report["account_audits"][i]["audit"], report["account_audits"][i+6]["audit"]);
            }
            assert_eq!(report["evaluation"]["comparisons"]["case"]["direct_control/normal"]["annual_return_gap"], 0.0);
        }
        for invalid in invalid_aliases {
            assert_eq!(preflight(&invalid, &release).unwrap_err().code, "trend_shared_account_inputs_differ");
        }
        crate::worker_fixture::cleanup(&root, prefix);
    }

    #[test]
    fn parallel_order_replay_and_audit_match_single_worker_exactly() {
        use std::{env, process::Command, time::Instant};
        const CASE: &str = "worker_orders::tests::parallel_order_replay_and_audit_match_single_worker_exactly";
        const WORK: &str = "QR_TEST_ABBA_OUTPUT";
        // Each child gets its own environment, including the actual production override.
        if let Some(path) = env::var_os(WORK) {
            let work = Path::new(&path);
            let root = work.parent().unwrap();
            let release = root.join("release");
            let plan = wire::parse(&fs::read(root.join("plan.json")).unwrap()).unwrap();
            let origin = preflight(&plan, &release).unwrap();
            resource_governor::apply_background_priority().unwrap();
            let source = work.join("accounts");
            fs::create_dir_all(&source).unwrap();
            resource_governor::CAPTURED_DECISIONS.set(Some(Vec::new()));
            let start = Instant::now();
            let mut markets = MarketCache::default();
            let before = crate::trend_replay::market_decode_count();
            let receipt = replay_cached(&plan, &release, &origin, &source, &mut markets).unwrap();
            let packet = json!({"plan":plan, "origin":origin, "replay_receipt":receipt});
            let (report, files) = audit_cached(&packet, &release, &source, work, &mut markets).unwrap();
            assert_eq!(crate::trend_replay::market_decode_count() - before, 1);
            let bindings = plan["execution"]["accounts"].as_array().unwrap();
            let budget = account_workspace_bytes(bindings);
            let host = resource_governor::HostResources {total_ram_bytes: 32 << 30, avail_ram_bytes: 12 << 30,
                memory_load_pct: 60, logical_cpus: 16, cpu_busy_pct: Some(20.0)};
            assert_eq!(resource_governor::decide_workers(host, bindings.len(), budget,
                &resource_governor::Config::default()).workers, 4);
            let elapsed = start.elapsed();
            for d in resource_governor::CAPTURED_DECISIONS.take().unwrap() {
                println!("map workers={} reason={} cpus={} free={} reserve={} load={} cpu_busy={:?}",
                    d.workers, d.reason, d.logical_cpus, d.avail_ram_bytes, d.reserve_ram_bytes,
                    d.memory_load_pct, d.cpu_busy_pct);
            }
            check_delivery(&plan, &report, &files).unwrap();
            assert_eq!(source.read_dir().unwrap().count(), 6);
            assert_eq!(report["account_audits"].as_array().unwrap().len(), 12);
            let bundle = native_sealing::bundle(&files).unwrap();
            let job = json!({"run_id":"a".repeat(32),"state":"sealing","trial_id": plan["trial_id"],
                "definition_sha256": plan["definition_sha256"], "disclosure": plan["disclosure"],
                "principal":"research", "plan_sha256":wire::hash(&plan).unwrap()});
            let saved = json!({"report":report, "files":files, "attested_at":"2024-07-01T00:00:00Z"});
            let bundle_ref = json!({"sha256":wire::sha256(&bundle),"bytes":bundle.len()});
            let manifest = native_sealing::receipt(&plan, &job, &saved, &bundle, &bundle_ref).unwrap();
            for (name, data) in [("manifest", manifest), ("saved", saved), ("replay", receipt)] {
                create(&work.join(format!("{name}.json")), wire::canonical(&data).unwrap().as_bytes()).unwrap();
            }
            println!("ABBA limit={} replay_audit_ms={:.3}", env::var("QR_BACKTEST_MAX_WORKERS").unwrap(),
                elapsed.as_secs_f64()*1000.0);
            return;
        }

        let prefix = "parallel-order-exact";
        let root = crate::worker_fixture::create(prefix);
        let (plan, _, _) = trend_alias_fixture(&root, 96, true);
        create(&root.join("plan.json"), wire::canonical(&plan).unwrap().as_bytes()).unwrap();
        let reference = root.join("case0");
        for (i, limit) in ["1","4","4","1"].iter().enumerate() {
            let output = root.join(format!("case{i}"));
            let run = Command::new(env::current_exe().unwrap()).args(["--exact", CASE, "--nocapture"])
                .env("QR_BACKTEST_MAX_WORKERS", limit).env(WORK, &output).output().unwrap();
            println!("{}", String::from_utf8_lossy(&run.stdout));
            assert!(run.status.success(), "{}", String::from_utf8_lossy(&run.stderr));
            let inventory = worker::evidence_files(&output).unwrap();
            assert_eq!(inventory, worker::evidence_files(&reference).unwrap());
            for file in inventory.as_object().unwrap().keys() {
                assert!(fs::read(output.join(file)).unwrap() == fs::read(reference.join(file)).unwrap(), "{file}");
            }
            println!("ABBA files={} inventory_sha256={}", inventory.as_object().unwrap().len(), wire::hash(&inventory).unwrap());
        }
        crate::worker_fixture::cleanup(&root, prefix);
    }

    #[test]
    fn new_admissions_require_formation_files_even_if_every_reference_is_dropped() {
        for (contract, lane, rule, scenarios, expected) in [
            ("dividend_search", "a_share_dividend_income", FORMED_STOCK_RULE, vec!["normal"],
             vec!["formation.parquet"]),
            ("trend_round", "trend_following", OBSERVED_TREND_RULE, vec!["normal", "cost", "delay"],
             vec!["candidate-targets.parquet", "candidate-receipt.parquet"]),
        ] {
            let accounts: Vec<_> = scenarios.into_iter().map(|s|
                json!({"role":"candidate","cohort":"continuous","scenario":s})).collect();
            let bindings: Vec<_> = accounts.iter().cloned().map(|mut row| {
                row["account_rule"] = json!(rule);
                row
            }).collect();
            let mut plan = json!({"lane":lane,"accounts":accounts,"execution":{
                "accounts":bindings,"admission_ref":{"sha256":"a".repeat(64),"bytes":1},
                "formation_contract":contract}});
            let names: BTreeSet<_> = expected.into_iter().map(str::to_owned).collect();
            let absent = BTreeSet::new();
            assert!(require_formation_evidence(&plan, &absent).is_err());
            for name in &names {
                let mut missing = names.clone();
                missing.remove(name);
                assert!(require_formation_evidence(&plan, &missing).is_err());
            }
            assert!(require_formation_evidence(&plan, &names).is_ok());
            plan["execution"].as_object_mut().unwrap().remove("formation_contract");
            assert!(require_formation_evidence(&plan, &absent).is_ok());
        }
    }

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
        let mut immutable_inputs = AccountInputs::default();
        let first = immutable_inputs.load(&archive, &input, false, true).unwrap();
        // A second disk read would now fail the digest check. This stage owns
        // validated bytes; the independent auditor must read and verify anew.
        let digest = input["sha256"].as_str().unwrap();
        let member = archive.join("quant_research/objects/sha256").join(&digest[..2]).join(&digest[2..4]).join(digest);
        fs::write(&member, vec![b' '; first.0.len()]).unwrap();
        let second = immutable_inputs.load(&archive, &input, false, true).unwrap();
        assert_eq!(AccountInputs::default().load(&archive,&input,false,true).err().unwrap().code,
                   "cash_orders_source_differs");
        fs::write(&member, first.0.as_slice()).unwrap();
        assert!(Arc::ptr_eq(&first.0,&second.0) && Arc::ptr_eq(&first.1,&second.1));
        assert_eq!(immutable_inputs.retained_bytes, first.0.len());
        let mut wrong_length = input.clone();
        wrong_length["bytes"] = json!(first.0.len() + 1);
        assert!(immutable_inputs.load(&archive, &wrong_length, false, true).is_err());
        assert!(immutable_inputs.load(&archive, &input, true, true).is_err());
        let stock = wire::parse(&first.0).unwrap();
        for (pointer, new_value) in [("/quotes/1/0/open", json!(10.1)), ("/end", json!("2024-01-03")),
                ("/cost_multiple", json!(2.)), ("/delay", json!(1)), ("/initial_cash", json!(9000.))] {
            let mut variant = stock.clone();
            *variant.pointer_mut(pointer).unwrap() = new_value;
            let reference = put(variant);
            let changed = immutable_inputs.load(&archive,&reference,false,true).unwrap();
            assert!(!Arc::ptr_eq(&first.1,&changed.1), "reused altered {pointer}");
            let hit = immutable_inputs.load(&archive,&reference,false,true).unwrap();
            assert!(Arc::ptr_eq(&hit.1,&changed.1));
        }
        for cash in 1..40 {
            let mut variant = stock.clone();
            variant["initial_cash"] = json!(10000 + cash);
            let reference = put(variant);
            immutable_inputs.load(&archive,&reference,false,true).unwrap();
        }
        assert_eq!(immutable_inputs.entries.len(), 32);
        let mut fresh_stage = AccountInputs::default();
        let uncached = fresh_stage.load(&archive, &input, false, false).unwrap();
        assert!(fresh_stage.entries.is_empty() && !Arc::ptr_eq(&uncached.1, &first.1));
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
        let observed = json!({"510300.SH":{"open":4.0,"close":4.0,"high":4.0,"low":4.0,
            "volume":0.0,"pre_close":4.0,"valuation_only":false,"opening_halt":false,"full_session_halt":false,
            "observed_open":4.0,"up_limit":4.4,"down_limit":3.6}});
        let mut at_band = observed.clone();
        at_band["510300.SH"]["up_limit"] = json!(4.005);
        let trend = put(json!({"schema":"qr-trend-orders-v1","account":{"schema":"qr-trend-v2-close-targets-v1",
            "sessions":["2024-01-02","2024-01-03","2024-01-04"],"initial_cash":100000.0,"delay":1,"slippage_bps":25,
            "quotes":{"2024-01-02":observed,"2024-01-03":observed,"2024-01-04":at_band},"targets":{},
            "opening_policy":OBSERVED_TREND_RULE}}));
        let trend_orders = put(json!([
            {"trade_date":"2024-01-03","ts_code":"510300.SH","side":"buy","quantity":100,"price":{"rule":"market_open"}},
            {"trade_date":"2024-01-04","ts_code":"510300.SH","side":"buy","quantity":100,"price":{"rule":"market_open"}}]));
        let roles = json!([{"role":"candidate","cohort":"continuous","scenario":"normal"},
            {"role":"base","cohort":"continuous","scenario":"normal"},
            {"role":"etf","cohort":"continuous","scenario":"normal"},
            {"role":"observed","cohort":"continuous","scenario":"normal"}]);
        let bindings = json!([{"role":"candidate","cohort":"continuous","scenario":"normal","input_ref":input,"orders_ref":candidate,"legacy_ref":legacy},
            {"role":"base","cohort":"continuous","scenario":"normal","input_ref":input,"orders_ref":base},
            {"role":"etf","cohort":"continuous","scenario":"normal","input_ref":etf,"orders_ref":etf_orders,"account_rule":ETF_RULE},
            {"role":"observed","cohort":"continuous","scenario":"normal","input_ref":trend,"orders_ref":trend_orders,
                "account_rule":OBSERVED_TREND_RULE}]);
        let mut plan = json!({"schema":"qr-backtest-plan-v1","trial_id":"orders-fixture","task_id":"task","lane":"custom_lane",
            "definition_sha256":"a".repeat(64),"plan_revision":"b".repeat(64),"build_sha256":"c".repeat(64),
            "principals":["research"],"runner":"historical","execution":{"schema":SCHEMA,"accounts":bindings},
            "accounts":roles,"disclosure":"owner"});
        // A raw submit can execute a modified request for engineering inspection.
        // Its independently reconciled ledger still carries the formation limitation.
        let mut manual = plan.clone();
        let mut binding = bindings[0].clone();
        let raw = read_object(&archive, &binding["orders_ref"]).unwrap();
        let mut changed_orders = wire::parse(&raw).unwrap();
        changed_orders[0]["quantity"] = json!(changed_orders[0]["quantity"].as_i64().unwrap() + 100);
        binding["orders_ref"] = put(changed_orders);
        manual["execution"]["accounts"] = json!([binding]);
        manual["accounts"] = json!([roles[0]]);
        let manual_dir = root.join("manual");
        fs::create_dir(&manual_dir).unwrap();
        let manual_origin = preflight(&manual, &release).unwrap();
        let manual_replay = replay(&manual, &release, &manual_origin, &manual_dir).unwrap();
        let packet = json!({"plan":manual,"origin":manual_origin,"replay_receipt":manual_replay});
        let (report, files) = audit(&packet, &release, &manual_dir, &manual_dir).unwrap();
        check_delivery(&manual, &report, &files).unwrap();
        assert_eq!(report["evaluation"]["qualification"]["formation_authenticated"], false);
        assert_eq!(report["evaluation"]["qualification"]["limitations"]["formation_unauthenticated"]["status"], "confirmed");
        let admission = json!({"schema":"qr-research-order-admission-v1","trial_id":plan["trial_id"],"task_id":plan["task_id"],
            "lane":plan["lane"],"principal":"research","build_sha256":plan["build_sha256"],"accounts":bindings,
            "strategy_ref":put(json!({"fixture":"strategy"})),"market_ref":put(json!({"fixture":"market"})),
            "formation_ref":put(json!({"schema":"qr-order-formation-v1","accounts":{
                "observed/continuous/normal":{"2024-01-02":{"target_order":["510300.SH"],"decision":{
                    "target_portfolio":{"target_positions":{"510300.SH":{"target_weight":0.2}}},
                    "orders":[{"symbol":"510300.SH","action":"buy","shares":100}]}},
                "2024-01-03":{"target_order":[],"decision":{"target_portfolio":{"target_positions":{}},
                    "orders":[{"symbol":"510300.SH","action":"buy","shares":100}]}}}}})),"clock":{"information_cutoff":"2024-01-04",
                "execution_phase":"open","timezone":"Asia/Shanghai"}});
        let admissions = release.join("order-admissions");
        fs::create_dir(&admissions).unwrap();
        let install = |admission: &Value| {
            let raw = wire::canonical(admission).unwrap();
            let sha = wire::sha256(raw.as_bytes());
            create(&admissions.join(format!("{sha}.json")),raw.as_bytes()).unwrap()
        };
        plan["execution"]["admission_ref"] = install(&admission);
        // Ref-only admission must never upload an order already in the target archive.
        struct NoUpload;
        impl crate::dividend_preparation::InputArchive for NoUpload {
            fn read(&self, _: &Value) -> Result<Vec<u8>> { panic!("unexpected client input read") }
            fn put_bytes(&self, _: &[u8]) -> Result<Value> { panic!("unexpected order upload") }
        }
        let registry = root.join("retry-registry");
        fs::create_dir(&registry).unwrap();
        let service = crate::orders_preparation::Service::new(&registry, &release, Arc::new(NoUpload),
            wire::text(&plan, "build_sha256")).unwrap();
        let accounts: Vec<_> = bindings.as_array().unwrap().iter().map(|row| json!({
            "role":row["role"],"cohort":row["cohort"],"scenario":row["scenario"],
            "input_sha256":row["input_ref"]["sha256"],"orders_ref":row["orders_ref"]})).collect();
        let mut spec = json!({"trial_id":plan["trial_id"],"task_id":plan["task_id"],"lane":plan["lane"],
            "admission_sha256":plan["execution"]["admission_ref"]["sha256"],"accounts":accounts});
        let register = |value: &Value| service.prepare(wire::canonical(value).unwrap().as_bytes(), "research");
        let registered = register(&spec).unwrap();
        assert_eq!(registered, register(&spec).unwrap());
        spec["accounts"][0]["orders_ref"]["bytes"] = json!(1);
        assert_eq!(register(&spec).unwrap_err().code, "invalid_research_order_admission");
        let origin = preflight(&plan,&release).unwrap();
        let unavailable = root.join("no-installed-inputs");
        let build = wire::text(&plan, "build_sha256");
        worker::validate_new_plan(&plan, build, &unavailable).unwrap();
        assert!(worker::validate_new_plan(&plan, "wrong-build", &unavailable).is_err());
        assert!(preflight(&plan, &unavailable).is_err());
        assert!(replay(&plan, &unavailable, &origin, &source).is_err());
        let mut observed_inputs = Vec::new();
        prepare(&plan,&release,false).unwrap().for_each_account(&plan, &mut MarketCache::default(), |account,_| {
            observed_inputs.push(account.input);
            Ok(())
        }).unwrap();
        assert!(Arc::ptr_eq(&observed_inputs[0], &observed_inputs[1]));
        assert!(!Arc::ptr_eq(&observed_inputs[0], &observed_inputs[2]));
        let receipt = replay(&plan,&release,&origin,&source).unwrap();
        // Reverse the bound roles and repeat real funded execution. Compare the
        // native table hashes by role (the new plan necessarily has new IDs).
        let reversed_dir = root.join("reversed");
        fs::create_dir(&reversed_dir).unwrap();
        let mut reordered = plan.clone();
        reordered["accounts"].as_array_mut().unwrap().reverse();
        reordered["execution"]["accounts"].as_array_mut().unwrap().reverse();
        let mut reordered_admission = admission.clone();
        reordered_admission["accounts"] = reordered["execution"]["accounts"].clone();
        reordered["execution"]["admission_ref"] = install(&reordered_admission);
        let reordered_origin = preflight(&reordered,&release).unwrap();
        let reordered_receipt = replay(&reordered,&release,&reordered_origin,&reversed_dir).unwrap();
        let accounts = receipt["accounts"].as_array().unwrap();
        assert_ne!(accounts[0]["tables"], accounts[1]["tables"]);
        for (before, after) in accounts.iter().zip(reordered_receipt["accounts"].as_array().unwrap().iter().rev()) {
            assert_eq!(before["account"], after["account"]);
            assert_eq!(before["tables"], after["tables"]);
        }
        // The byte budget is a retention limit. A full cache still returns the
        // correct independently decoded input for a new key without retaining it.
        let mut full_cache = AccountInputs { retained_bytes: 32 * 1024 * 1024, ..Default::default() };
        let one = full_cache.load(&archive, &input, false, true).unwrap();
        let two = full_cache.load(&archive, &input, false, true).unwrap();
        assert!(!Arc::ptr_eq(&one.1, &two.1) && one.0 == two.0 && full_cache.entries.is_empty());
        let packet = json!({"plan":plan,"origin":origin,"replay_receipt":receipt,"replay_files":worker::evidence_files(&source).unwrap()});
        let (report,files) = audit(&packet,&release,&source,&source).unwrap();
        assert_eq!(report["evaluation"]["qualification"]["limitations"]["formation_unauthenticated"]["status"], "confirmed");
        assert_eq!(report["accounts"].as_array().unwrap().len(),4);
        assert!(!source.join("inputs").exists());
        assert!(destination.read_dir().unwrap().next().is_none());
        assert!(files.as_object().unwrap().keys().any(|name| name.starts_with("inputs/")));
        let mut damaged_files = files.clone();
        let id = wire::text(&receipt["accounts"][0], "computation_id");
        damaged_files[format!("{id}/orders.parquet")]["sha256"] = json!("0".repeat(64));
        assert!(check_copied_tables(&receipt, &damaged_files, false).is_err());
        assert!(report["account_audits"].as_array().unwrap().iter().all(|v|v["audit"]["status"] == "passed"));
        let etf_id = report["accounts"][2]["computation_id"].as_str().unwrap();
        let etf_rows = aer_ledger_audit::table(&source.join(etf_id),&packet["replay_receipt"]["accounts"][2]["tables"],"order_ledger").unwrap();
        assert_eq!(etf_rows[0]["filled_shares"],100);
        assert!((etf_rows[0]["commission_cny"].as_f64().unwrap()-5.08).abs() < 1e-9);
        assert!((etf_rows[0]["cash_after"].as_f64().unwrap()-1594.92).abs() < 1e-9);
        let trend_id = report["accounts"][3]["computation_id"].as_str().unwrap();
        let trend_book = crate::trend_base_readback::decode_book_with_contract(|file|
            fs::read(source.join(trend_id).join(file)).map_err(|_| invalid()), true).unwrap();
        assert_eq!(trend_book["fills"][0]["fill_quantity"],100);
        assert_eq!(trend_book["fills"][1]["reason"],"opening_model_price_outside_band");
        let mut future = admission.clone();
        future["clock"]["information_cutoff"] = json!("2024-01-03");
        let mut changed = plan.clone();
        changed["execution"]["admission_ref"] = install(&future);
        assert_eq!(preflight(&changed,&release).err().unwrap().to_string(), "research_order_session_after_snapshot_cutoff");
        let mut changed = plan.clone();
        changed["accounts"].as_array_mut().unwrap().pop();
        changed["execution"]["accounts"].as_array_mut().unwrap().pop();
        assert!(preflight(&changed,&release).is_err());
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
        let damaged = source.join(id).join("daily_equity.parquet");
        fs::write(damaged, b"changed after replay").unwrap();
        let retry_output = root.join("damaged-audit");
        fs::create_dir(&retry_output).unwrap();
        assert!(audit(&packet, &release, &source, &retry_output).is_err());
        crate::worker_fixture::cleanup(&root,"cash-orders-worker");
    }
}
