//! AER reconstruction accounts from an approved plan and native signal rules.
//!
//! The service adapter independently audits these persisted tables and
//! completes the evaluation before any receipt is signed.
use crate::{aer_blas::AerBlas, aer_capacity::{self,Capacity}, aer_formation::{self,Formation}, aer_market,
    error::{Error,Result}, etf_account, etf_account_tables, plan, wire};
use bytes::Bytes;
use chrono::{DateTime,Utc};
use parquet::{file::reader::{FileReader,SerializedFileReader}, record::Field};
use serde_json::{json,Map,Value};
use std::{collections::{BTreeMap,BTreeSet},fs::{self,OpenOptions},io::Write,path::Path};

fn invalid() -> Error { Error::bad("unsupported_aer_reconstruction_contract") }
fn save(path:&Path, bytes:&[u8])->Result<Value> {
    let mut output=OpenOptions::new().write(true).create_new(true).open(path)
        .map_err(|_| Error::bad("aer_output_create_failed"))?;
    output.write_all(bytes).map_err(|_| Error::bad("aer_output_write_failed"))?;
    Ok(json!({"sha256":wire::sha256(bytes),"bytes":bytes.len()}))
}

struct Account {
    role:String,
    cohort:String,
    scenario:String,
    identity:Value,
    id:String,
}

pub struct Prepared {
    plan_hash:String,
    formation:Formation,
    contract:Value,
    market:etf_account::Input,
    capacity:Capacity,
    accounts:Vec<Account>,
}
impl Prepared {
    pub fn account_count(&self)->usize { self.accounts.len() }
    pub fn formation(&self)->&Formation { &self.formation }
}

/// Source and account definitions come from the registered plan. The two
/// supported AER selector mechanisms are identified by their frozen contract.
pub fn prepare(plan_value:&Value,blas:&AerBlas)->Result<Prepared> {
    plan::check_plan(plan_value)?;
    let (formation,contract)=aer_formation::from_plan(plan_value,blas).map_err(Error::bad)?;
    for role in formation.roles.keys() { validate_decisions(&formation,&contract,role)?; }
    // The duration contract forms target weights natively and reads its
    // program diagnostics from the approved formation receipt, as Python does.
    if formation.receipts.is_empty() {
        for role in formation.roles.keys() { frozen_receipt(&formation,&contract,role)?; }
    }
    let plan_hash=wire::hash(plan_value)?;
    let cohort=wire::text(&plan_value["execution"],"cohort");
    // The existing reconstruction contract funds all declared formation
    // roles in each of its three cost/delay scenarios.
    let expected=formation.roles.keys().flat_map(|role| ["normal","cost","delay"].into_iter()
        .map(move |scenario|(role.as_str(),cohort,scenario))).collect::<BTreeSet<_>>();
    let registered=plan::account_matrix(&plan_value["accounts"],true)?;
    let actual=registered.iter().map(|(role,cohort,scenario)|(role.as_str(),cohort.as_str(),scenario.as_str()))
        .collect::<BTreeSet<_>>();
    if actual!=expected { return Err(invalid()); }
    let mut accounts=Vec::new();
    for row in plan_value["accounts"].as_array().ok_or_else(invalid)? {
        let role=wire::text(row,"role");let scenario=wire::text(row,"scenario");
        if row["cohort"]!=cohort || !formation.roles.contains_key(role)
            || !matches!(scenario,"normal"|"cost"|"delay") { return Err(invalid()); }
        let identity=json!({"schema":"qr-aer-reconstruction-account-v1","plan_sha256":plan_hash,
            "build_sha256":plan_value["build_sha256"],"definition_sha256":plan_value["definition_sha256"],
            "cohort":cohort,"role":role,"scenario":scenario});
        let id=wire::hash(&identity)?;
        accounts.push(Account {role:role.to_owned(),cohort:cohort.to_owned(),scenario:scenario.to_owned(),identity,id});
    }
    let first=accounts.first().ok_or_else(invalid)?;
    let market=aer_market::account_input(plan_value,&contract,&formation,&first.role,&first.scenario,&first.id)
        .map_err(Error::bad)?;
    let capacity=aer_capacity::from_plan(plan_value).map_err(Error::bad)?;
    Ok(Prepared {plan_hash,formation,contract,market,capacity,accounts})
}

fn validate_decisions(formed:&Formation,contract:&Value,role:&str)->Result<()> {
    let details=wire::parse(&aer_formation::pinned(&contract["roles"][role]["details_ref"]).map_err(Error::bad)?)?;
    let decisions=details["decisions"].as_array().filter(|rows| rows.len()==formed.dates().len()).ok_or_else(invalid)?;
    for (decision,stamp) in decisions.iter().zip(formed.dates()) {
        let day=DateTime::<Utc>::from_timestamp(stamp/1_000_000_000,0).ok_or_else(invalid)?.date_naive().to_string();
        if decision!=&day { return Err(invalid()); }
    }
    Ok(())
}

fn frozen_receipt(formed:&Formation,contract:&Value,role:&str)->Result<Vec<u8>> {
    let refs=&contract["roles"][role];
    let raw=aer_formation::pinned(&refs["receipt_ref"]).map_err(Error::bad)?;
    let reader=SerializedFileReader::new(Bytes::copy_from_slice(&raw)).map_err(|_| invalid())?;
    if reader.metadata().file_metadata().num_rows() != formed.dates().len() as i64 { return Err(invalid()); }
    for (i,row) in reader.get_row_iter(None).map_err(|_| invalid())?.enumerate() {
        let row=row.map_err(|_| invalid())?;
        let stamp=formed.dates()[i];
        let get=|key|row.get_column_iter().find_map(|(name,value)|(name==key).then_some(value));
        if get("formation_date")!=Some(&Field::Long(stamp))
            || role!="deployed" && get("risk_ready")!=Some(&Field::Bool(formed.ready[i])) { return Err(invalid()); }
    }
    Ok(raw)
}

fn formation_tables(formed:&Formation,contract:&Value)->Result<BTreeMap<String,(Vec<u8>,Vec<u8>)>> {
    let mut output=BTreeMap::new();
    for (role,values) in &formed.roles {
        let mut rows=Vec::with_capacity(formed.dates().len());
        for (day,weights) in formed.dates().iter().zip(values) {
            let date=DateTime::<Utc>::from_timestamp(day/1_000_000_000,0).ok_or_else(invalid)?
                .date_naive().format("%Y-%m-%d").to_string();
            let mut row=Map::new();row.insert("formation_date".to_owned(),json!(date));
            for (code,weight) in formed.codes().iter().zip(weights) { row.insert(code.clone(),json!(weight)); }
            rows.push(Value::Object(row));
        }
        let targets=etf_account_tables::encode_frozen_targets(formed.codes(),&rows)
            .map_err(|_| Error::bad("aer_parquet_encoding_failed"))?;
        let receipt=if formed.receipts.is_empty() { frozen_receipt(formed,contract,role)? } else { match role.as_str() {
            "deployed" => aer_formation::pinned(&contract["roles"][role]["receipt_ref"]).map_err(Error::bad)?,
            "fixed_dividend" => etf_account_tables::encode_aer232_fixed_receipt(&formed.receipts[role])
                .map_err(|_| Error::bad("aer_parquet_encoding_failed"))?,
            "candidate"|"matched" => etf_account_tables::encode_aer232_formation(&formed.receipts[role])
                .map_err(|_| Error::bad("aer_parquet_encoding_failed"))?,
            _ => return Err(invalid()),
        }};
        output.insert(role.clone(),(targets,receipt));
    }
    Ok(output)
}

/// Persist all approved logical accounts. Every account starts from its own
/// cash; market data is loaded once and no previous orders or balances enter.
pub fn replay(prepared:&Prepared,output:&Path)->Result<Value> {
    let tables=formation_tables(&prepared.formation,&prepared.contract)?;
    let mut accounts=Vec::new();
    for account in &prepared.accounts {
        let input=aer_market::account_from_market(&prepared.market,&prepared.formation,&account.role,&account.scenario,&account.id)
            .map_err(Error::bad)?;
        let book=etf_account::replay(&input).map_err(|_| Error::bad("aer_account_replay_failed"))?;
        let directory=output.join(&account.id);
        fs::create_dir(&directory).map_err(|_| Error::bad("aer_output_create_failed"))?;
        let mut refs=Map::new();
        for (name,data) in etf_account_tables::encode_book(&book).map_err(|_| Error::bad("aer_parquet_encoding_failed"))? {
            refs.insert(name.to_owned(),save(&directory.join(format!("{name}.parquet")),&data)?);
        }
        let (targets,receipt)=tables.get(&account.role).ok_or_else(invalid)?;
        refs.insert("frozen_targets".to_owned(),save(&directory.join("frozen_targets.parquet"),targets)?);
        refs.insert("formation_receipt".to_owned(),save(&directory.join("formation_receipt.parquet"),receipt)?);
        accounts.push(json!({"role":account.role,"cohort":account.cohort,"scenario":account.scenario,
            "computation_id":account.id,"identity":account.identity,"tables":refs}));
    }
    let receipt=json!({"schema":"qr-aer-reconstruction-replay-v1","plan_sha256":prepared.plan_hash,
        "accounts":accounts,"status":"awaiting_independent_audit"});
    save(&output.join("receipt.json"),wire::canonical(&receipt)?.as_bytes())?;
    Ok(receipt)
}

/// Freeze the existing reconstruction formation and the strategy's pre-match
/// requests for the common order submission interface.
pub(crate) fn freeze_orders(plan: &Value, release: &Path, output: &Path) -> Result<()> {
    let blas = AerBlas::load(&release.join("openblas64.dll")).map_err(Error::bad)?;
    let prepared = prepare(plan, &blas)?;
    let mut formation_refs = Map::new();
    let mut formation_members = Map::new();
    fs::create_dir(output).map_err(|_| invalid())?;
    for (role, (targets, receipt)) in formation_tables(&prepared.formation, &prepared.contract)? {
        let mut files = Map::new();
        for (table, bytes) in [("frozen_targets", targets), ("formation_receipt", receipt)] {
            let name = format!("{role}-{table}.parquet");
            let reference = save(&output.join(&name), &bytes)?;
            files.insert(table.to_owned(), json!({"file":name,"ref":reference}));
            formation_members.insert(name, reference);
        }
        formation_refs.insert(role, Value::Object(files));
    }
    let mut rows = Vec::new();
    let mut bindings = Vec::new();
    for account in &prepared.accounts {
        let input = aer_market::account_from_market(&prepared.market, &prepared.formation,
            &account.role, &account.scenario, &account.id).map_err(Error::bad)?;
        let orders = etf_account::form_orders(&input).map_err(|_| Error::bad("aer_order_formation_failed"))?;
        let orders = serde_json::to_value(orders).map_err(|_| invalid())?;
        let value = json!({"schema":"qr-etf-formed-orders-v1","account":input});
        let raw = wire::canonical(&value)?;
        let filename = format!("input-{}.json", account.id);
        let reference = save(&output.join(&filename), raw.as_bytes())?;
        let raw_orders = wire::canonical(&orders)?;
        rows.push(json!({"role":account.role,"cohort":account.cohort,"scenario":account.scenario,
            "input_file":filename,"input_sha256":reference["sha256"],"orders":orders}));
        bindings.push(json!({"role":account.role,"cohort":account.cohort,"scenario":account.scenario,
            "input_ref":reference,"orders_ref":{"sha256":wire::sha256(raw_orders.as_bytes()),"bytes":raw_orders.len()},
            "account_rule":"etf_formed_cash_v1"}));
    }
    for (file, value) in [
        ("formation.json", json!({"schema":"qr-order-aer-formation-v1","source_plan_sha256":prepared.plan_hash,
            "source_formation_ref":plan["execution"]["formation_ref"],"roles":formation_refs,"members":formation_members})),
        ("bindings.json", json!(bindings)),
        ("spec.json", json!({"trial_id":plan["trial_id"],"task_id":plan["task_id"],"lane":plan["lane"],"accounts":rows})),
    ] {
        save(&output.join(file), wire::canonical(&value)?.as_bytes())?;
    }
    Ok(())
}

/// Recreate inputs and independently check the five persisted account ledgers.
pub fn audit(prepared:&Prepared,output:&Path,receipt:&Value)->Result<Value> {
    if receipt["schema"]!="qr-aer-reconstruction-replay-v1" || receipt["plan_sha256"]!=prepared.plan_hash
        || receipt["status"]!="awaiting_independent_audit" { return Err(Error::bad("aer_replay_receipt_differs")); }
    let rows=receipt["accounts"].as_array().filter(|rows| rows.len()==prepared.accounts.len())
        .ok_or_else(|| Error::bad("aer_replay_matrix_differs"))?;
    let targets=aer_formation::compare_targets(&prepared.formation,&prepared.contract).map_err(Error::bad)?;
    let receipts=if prepared.formation.receipts.is_empty() {
        json!(prepared.formation.roles.keys().map(|role|(role,json!({"source":"frozen_receipt_input",
            "rows":prepared.formation.dates().len(),"differences":0}))).collect::<BTreeMap<_,_>>())
    } else { aer_formation::compare_style_receipts(&prepared.formation,&prepared.contract).map_err(Error::bad)? };
    if targets["roles"].as_object().ok_or_else(invalid)?.values().any(|row|row["bit_differences"]!=0)
        || receipts.as_object().ok_or_else(invalid)?.values().any(|row|row["differences"]!=0) {
        return Err(Error::bad("aer_formation_differs"));
    }
    let formations=formation_tables(&prepared.formation,&prepared.contract)?;
    let mut audits=Vec::new();
    for (row,account) in rows.iter().zip(&prepared.accounts) {
        if row["role"]!=account.role || row["cohort"]!=account.cohort || row["scenario"]!=account.scenario
            || row["computation_id"]!=account.id || row["identity"]!=account.identity {
            return Err(Error::bad("aer_replay_account_identity_differs"));
        }
        let directory=output.join(&account.id);
        let (target,formation)=formations.get(&account.role).ok_or_else(invalid)?;
        for (name,expected) in [("frozen_targets",target),("formation_receipt",formation)] {
            let data=fs::read(directory.join(format!("{name}.parquet")))
                .map_err(|_| Error::bad("aer_replay_formation_table_missing"))?;
            if data!=*expected || row["tables"][name]["sha256"]!=wire::sha256(&data)
                || row["tables"][name]["bytes"]!=data.len() { return Err(Error::bad("aer_replay_formation_table_differs")); }
        }
        let input=aer_market::account_from_market(&prepared.market,&prepared.formation,&account.role,&account.scenario,&account.id)
            .map_err(Error::bad)?;
        let mut audit=crate::aer_ledger_audit::audit(&input,&directory,&row["tables"]).map_err(Error::bad)?;
        audit["capacity"]=aer_capacity::audit(&prepared.capacity,&directory,&row["tables"]).map_err(Error::bad)?;
        audits.push(json!({"role":account.role,"cohort":account.cohort,"scenario":account.scenario,
            "computation_id":account.id,"audit":audit}));
    }
    Ok(json!({"schema":"qr-aer-reconstruction-ledger-audit-v1","status":"passed",
        "plan_sha256":prepared.plan_hash,"accounts":audits,"formation_comparison":targets,"receipt_comparison":receipts,
        "limitations":["evaluation, stress and service signing remain separate", "frozen deployed Base is an input"]}))
}
