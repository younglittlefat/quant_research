//! Normal worker adapter for the implemented AER reconstruction contract.
use crate::{aer_blas::AerBlas, aer_evaluation, aer_execution, aer_formation,
    error::{Error, Result}, native_sealing, plan, wire, worker};
use bytes::Bytes;
use parquet::file::reader::{FileReader, SerializedFileReader};
use serde_json::{json, Map, Value};
use std::{collections::BTreeSet, fs::{self, OpenOptions}, io::Write, path::Path};

#[path = "aer_original.rs"]
mod original;

pub(crate) const SCHEMA: &str = "aer_reconstruction_v1";
const AUDIT: &str = "aer-reconstruction-v1";
use original::TABLES;

fn invalid() -> Error { Error::bad("invalid_aer_delivery") }

pub(crate) fn supports(value: &Value) -> bool {
    value["runner"] == "aer_reconstruction" && value["lane"] == "adaptive_etf_rotation"
        && value["execution"]["schema"] == SCHEMA && value["execution"]["original_comparison"].is_boolean()
}

pub(crate) fn prepare(value: &Value, release: &Path) -> Result<aer_execution::Prepared> {
    if !supports(value) { return Err(Error::new("unsupported_aer_reconstruction_contract", 503)); }
    let blas = AerBlas::load(&release.join("openblas64.dll")).map_err(Error::bad)?;
    aer_execution::prepare(value, &blas)
}

pub(crate) fn origin(value: &Value) -> Result<Value> {
    Ok(json!({"schema":"qr-aer-worker-origin-v1", "plan_sha256":wire::hash(value)?}))
}

pub(crate) fn preflight(plan: &Value, release: &Path) -> Result<Value> {
    let prepared = prepare(plan,release)?;
    let mut input = origin(plan)?;
    input["calendar"] = original::calendar_preflight(plan,prepared.formation().dates())?;
    if plan["execution"]["original_comparison"] == true {
        input["original"] = original::preflight(plan)?;
    }
    Ok(input)
}

fn checked_origin(plan: &Value, value: &Value) -> Result<()> {
    let fields = if plan["execution"]["original_comparison"] == false {
        &["schema","plan_sha256","calendar"][..]
    } else { &["schema","plan_sha256","calendar","original"][..] };
    if !wire::fields(value,fields) || value["schema"] != "qr-aer-worker-origin-v1"
        || value["plan_sha256"] != wire::hash(plan)? || value["calendar"]["schema"] != "qr-aer-market-calendar-v1"
        || plan["execution"]["original_comparison"] == true && value["original"]["schema"] != "qr-aer-original-reference-v1" {
        return Err(invalid());
    }
    Ok(())
}

pub(crate) fn replay(plan: &Value, release: &Path, evidence: &Value, output: &Path) -> Result<Value> {
    checked_origin(plan,evidence)?;
    let prepared = prepare(plan,release)?;
    original::check_calendar(plan,&evidence["calendar"],prepared.formation().dates())?;
    aer_execution::replay(&prepared,output)
}

fn create(path: &Path, bytes: &[u8]) -> Result<()> {
    let mut out = OpenOptions::new().write(true).create_new(true).open(path).map_err(|_| invalid())?;
    out.write_all(bytes).map_err(|_| invalid())
}

fn names(id: &str) -> Vec<String> {
    let stem = format!("accounts/{id}/");
    let mut names = vec![format!("{stem}manifest.json"), "formation.json".to_owned(), "independent-audit.json".to_owned()];
    names.extend(TABLES.iter().map(|name| format!("{stem}{name}.parquet")));
    names
}

fn formation_provenance(audit: &Value) -> Result<Value> {
    let formation = &audit["formation_comparison"];
    let sessions = formation["sessions"].as_u64().ok_or_else(invalid)?;
    let ready = formation["ready_sessions"].as_u64().filter(|n| *n <= sessions).ok_or_else(invalid)?;
    let mut value = json!({"candidate_signal":"native_formed", "deployed_base":"frozen_targets_input",
        "deployed_receipt":"frozen_receipt_input", "sessions":sessions, "ready_sessions":ready,
        "fallback_sessions":sessions-ready});
    let roles = formation["roles"].as_object().ok_or_else(invalid)?;
    value["role_receipts"] = Value::Object(roles.keys().map(|role| {
        let source = if role == "deployed" || audit["receipt_comparison"][role]["source"] == "frozen_receipt_input" {
            "frozen_receipt_input"
        } else { "native_formed" };
        (role.clone(),json!(source))
    }).collect());
    Ok(value)
}

/// Read the replayed ledgers, independently reconstruct their inputs and
/// evaluation, and create the existing Python consumer's account layout.
pub(crate) fn audit(packet: &Value, release: &Path, source: &Path, destination: &Path) -> Result<(Value, Value)> {
    let plan = &packet["plan"];
    let receipt = &packet["replay_receipt"];
    let source_files = &packet["replay_files"];
    checked_origin(plan,&packet["origin"])?;
    if !supports(plan) || worker::evidence_files(source)? != *source_files {
        return Err(invalid());
    }
    let prepared = prepare(plan, release)?;
    original::check_calendar(plan,&packet["origin"]["calendar"],prepared.formation().dates())?;
    let mut audited = aer_execution::audit(&prepared, source, receipt)?;
    let computed = aer_evaluation::evaluate(plan, prepared.formation(), source, receipt, &audited).map_err(Error::bad)?;
    let compare_original = plan["execution"]["original_comparison"] == true;
    let exact = if compare_original {
        let report = original::compare(plan,&packet["origin"]["original"],&receipt["accounts"],source)?;
        let exact = original::exact(&report)?;
        audited["original_comparison"] = report;
        exact
    } else { json!({}) };
    let rows = receipt["accounts"].as_array().ok_or_else(invalid)?;
    let audits = audited["accounts"].as_array().filter(|a| a.len() == rows.len()).ok_or_else(invalid)?;
    if rows.len() != plan["accounts"].as_array().ok_or_else(invalid)?.len()
        || source_files.as_object().is_none_or(|m| m.len() != rows.len() * TABLES.len() + 1)
        || fs::read_dir(destination).map_err(|_| invalid())?.next().is_some() {
        return Err(invalid());
    }
    let formed = aer_formation::pinned(&plan["execution"]["formation_ref"]).map_err(Error::bad)?;
    create(&destination.join("formation.json"), &formed)?;
    create(&destination.join("independent-audit.json"), wire::canonical(&audited)?.as_bytes())?;
    let root = destination.join("accounts");
    fs::create_dir(&root).map_err(|_| invalid())?;
    let mut accounts = Vec::with_capacity(rows.len());
    let mut ids = BTreeSet::new();
    for (row, checked) in rows.iter().zip(audits) {
        let id = wire::text(row, "computation_id");
        if !wire::digest(id) || !ids.insert(id) || wire::hash(&row["identity"])? != id
            || checked["computation_id"] != id || checked["audit"]["status"] != "passed" {
            return Err(invalid());
        }
        let folder = root.join(id);
        fs::create_dir(&folder).map_err(|_| invalid())?;
        let mut schemas = Map::new();
        for name in TABLES {
            let filename = format!("{name}.parquet");
            let source_name = format!("{id}/{filename}");
            let reference = &row["tables"][name];
            let raw = fs::read(source.join(&source_name)).map_err(|_| invalid())?;
            if source_files[source_name.as_str()] != *reference || reference["sha256"] != wire::sha256(&raw)
                || reference["bytes"].as_u64() != Some(raw.len() as u64) { return Err(invalid()); }
            let reader = SerializedFileReader::new(Bytes::copy_from_slice(&raw)).map_err(|_| invalid())?;
            let meta = reader.metadata().file_metadata();
            let count = u64::try_from(meta.num_rows()).map_err(|_| invalid())?;
            let columns: Vec<_> = meta.schema_descr().columns().iter().map(|c| c.name().to_owned()).collect();
            create(&folder.join(&filename), &raw)?;
            schemas.insert(name.to_owned(), json!({"file":filename,"sha256":reference["sha256"],"rows":count,"columns":columns}));
        }
        let manifest = json!({"identity":row["identity"],"audit":checked["audit"],"tables":schemas});
        create(&folder.join("manifest.json"), wire::canonical(&manifest)?.as_bytes())?;
        accounts.push(json!({"role":row["role"],"cohort":row["cohort"],"scenario":row["scenario"],
            "computation_id":id,"evidence":names(id)}));
    }
    if worker::evidence_files(source)? != *source_files { return Err(Error::bad("verified_evidence_changed")); }
    let mut evaluation = json!({"original_table_exact":exact,"comparisons":computed["comparisons"],"activity":computed["activity"],
        "stress_reference":computed["stress_reference"],"initial_cash":50000,"cohort":plan["execution"]["cohort"],
        "item":plan["execution"]["item"],"original_comparison":compare_original,"formation_ref":plan["execution"]["formation_ref"],
        "formation_provenance":formation_provenance(&audited)?,
        "qualification":"historical diagnostic; exposed window; engineering signature; first vintage and actual opening depth unverified"});
    if compare_original {
        evaluation["original_comparison_limitations"] = audited["original_comparison"]["limitations"].clone();
    }
    let report = json!({"audit_version":AUDIT,"accounts":accounts,"evaluation":evaluation,
        "ledger_audit":audited,"input_files":source_files});
    let files = worker::evidence_files(destination)?;
    check_delivery(plan, &report, &files)?;
    Ok((report, files))
}

pub(crate) fn check_delivery(plan: &Value, report: &Value, files: &Value) -> Result<()> {
    worker::checked_audit(plan, report)?;
    worker::checked_audit_files(report, files)?;
    native_sealing::validate_stress_reference(&plan["accounts"], &report["evaluation"]["stress_reference"])?;
    let audited = &report["ledger_audit"];
    let accounts = report["accounts"].as_array().ok_or_else(invalid)?;
    let audits = audited["accounts"].as_array().filter(|a| a.len() == accounts.len()).ok_or_else(invalid)?;
    let evaluation = &report["evaluation"];
    let mut ids = BTreeSet::new();
    for (account, checked) in accounts.iter().zip(audits) {
        let id = wire::text(account, "computation_id");
        if !ids.insert(id) || account["evidence"] != json!(names(id)) || checked["computation_id"] != id
            || checked["role"] != account["role"] || checked["cohort"] != account["cohort"]
            || checked["scenario"] != account["scenario"] || checked["audit"]["status"] != "passed" {
            return Err(invalid());
        }
    }
    let exact = if plan["execution"]["original_comparison"] == true {
        original::check_delivery(plan,&audited["original_comparison"],accounts)?;
        if evaluation["original_comparison_limitations"] != audited["original_comparison"]["limitations"] { return Err(invalid()); }
        original::exact(&audited["original_comparison"])?
    } else { json!({}) };
    let audit_bytes = wire::canonical(audited)?;
    if !supports(plan) || report["audit_version"] != AUDIT || audited["status"] != "passed"
        || audited["plan_sha256"] != wire::hash(plan)? || evaluation["cohort"] != plan["execution"]["cohort"]
        || evaluation["item"] != plan["execution"]["item"] || evaluation["original_comparison"] != plan["execution"]["original_comparison"]
        || evaluation["formation_ref"] != plan["execution"]["formation_ref"] || evaluation["original_table_exact"] != exact
        || evaluation["formation_provenance"] != formation_provenance(audited)?
        || files["formation.json"]["sha256"] != plan["execution"]["formation_ref"]["sha256"]
        || files["formation.json"]["bytes"] != plan["execution"]["formation_ref"]["bytes"]
        || files["independent-audit.json"]["sha256"] != wire::sha256(audit_bytes.as_bytes())
        || files["independent-audit.json"]["bytes"].as_u64() != Some(audit_bytes.len() as u64)
        || files.as_object().is_none_or(|m| m.len() != accounts.len() * (TABLES.len() + 1) + 2) {
        return Err(invalid());
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::path::PathBuf;

    #[test]
    #[ignore = "requires the operator-frozen AER original plan and central source catalog; no account is funded"]
    fn resolves_original_aer_handoff_without_funding() {
        let plan = wire::parse(&fs::read(std::env::var_os("QR_AER_WORKER_PLAN").unwrap()).unwrap()).unwrap();
        let release = PathBuf::from(std::env::var_os("QR_AER_WORKER_RELEASE").unwrap());
        let origin = preflight(&plan,&release).unwrap();
        assert!(!origin["original"]["relocated"].as_object().unwrap().is_empty());
        create(&PathBuf::from(std::env::var_os("QR_AER_ORIGINAL_HANDOFF").unwrap()),wire::canonical(&origin).unwrap().as_bytes()).unwrap();
    }

    #[test]
    #[ignore = "requires the persisted completed AER ledger fixture and authenticated handoff; no account is funded"]
    fn compares_original_aer_persisted_ledgers_without_mysql() {
        assert!(std::env::var_os("MYSQL_HOST").is_none() && std::env::var_os("MYSQL_PASSWORD").is_none());
        let input = |name| PathBuf::from(std::env::var_os(name).unwrap());
        let read = |path| wire::parse(&fs::read(path).unwrap()).unwrap();
        let plan = read(input("QR_AER_WORKER_PLAN"));
        let origin = read(input("QR_AER_ORIGINAL_HANDOFF"));
        let expected = read(input("QR_AER_ORIGINAL_EXPECTED"));
        let source = input("QR_AER_ORIGINAL_LEDGER");
        let receipt = read(source.join("receipt.json"));
        let destination = input("QR_AER_ORIGINAL_OUTPUT");
        let release = input("QR_AER_WORKER_RELEASE");
        fs::create_dir(&destination).unwrap();
        let packet = json!({"plan":plan,"origin":origin,"replay_receipt":receipt,"replay_files":worker::evidence_files(&source).unwrap()});
        let comparison = original::compare(&plan,&origin["original"],&receipt["accounts"],&source).unwrap();
        assert_eq!(original::exact(&comparison).unwrap(),expected);
        let (report,files)=audit(&packet,&release,&source,&destination).unwrap();
        assert_eq!(report["evaluation"]["original_table_exact"],expected);
        assert_eq!(report["accounts"].as_array().unwrap().len(),12);
        let response = wire::parse(wire::canonical(&report).unwrap().as_bytes()).unwrap();
        check_delivery(&plan,&response,&files).unwrap();
        let evidence=destination.with_extension("json");
        create(&evidence,wire::canonical(&json!({"report":response,"files":files})).unwrap().as_bytes()).unwrap();
    }

    #[test]
    #[ignore = "requires retained AER ledgers and frozen market; no account is funded"]
    fn reaudits_all_retained_ledgers_without_funding() {
        assert!(std::env::var_os("MYSQL_HOST").is_none() && std::env::var_os("MYSQL_PASSWORD").is_none());
        let input = |name| PathBuf::from(std::env::var_os(name).unwrap());
        let read = |path| wire::parse(&fs::read(path).unwrap()).unwrap();
        let plan = read(input("QR_AER_WORKER_PLAN"));
        let origin = read(input("QR_AER_ORIGINAL_HANDOFF"));
        let source = input("QR_AER_ORIGINAL_LEDGER");
        let receipt = read(source.join("receipt.json"));
        let blas = AerBlas::load(&input("QR_AER_WORKER_RELEASE").join("openblas64.dll")).unwrap();
        let (formation,contract) = aer_formation::from_plan(&plan,&blas).unwrap();
        original::check_calendar(&plan,&origin["calendar"],formation.dates()).unwrap();
        let rows = receipt["accounts"].as_array().unwrap();
        let first = rows.first().unwrap();
        let market = crate::aer_market::account_input(&plan,&contract,&formation,wire::text(first,"role"),
            wire::text(first,"scenario"),wire::text(first,"computation_id")).unwrap();
        for row in rows {
            let id = wire::text(row,"computation_id");
            let account = crate::aer_market::account_from_market(&market,&formation,wire::text(row,"role"),
                wire::text(row,"scenario"),id).unwrap();
            let audit = crate::aer_ledger_audit::audit(&account,&source.join(id),&row["tables"]).unwrap();
            assert_eq!(audit["status"],"passed");
        }
        assert_eq!(rows.len(),plan["accounts"].as_array().unwrap().len());
    }

    #[test]
    #[ignore = "requires the registered duration plan and retained candidate ledger; no account is funded"]
    fn prepares_duration_and_checks_retained_ledger_without_funding() {
        let input = |name| PathBuf::from(std::env::var_os(name).unwrap());
        let read = |path| wire::parse(&fs::read(path).unwrap()).unwrap();
        let plan = read(input("QR_AER_DURATION_PLAN"));
        let release = input("QR_AER_WORKER_RELEASE");
        let source = input("QR_AER_DURATION_LEDGER");
        let prepared = prepare(&plan,&release).unwrap();
        assert_eq!(prepared.account_count(),15);
        assert!(prepared.formation().receipts.is_empty());
        let formation = wire::parse(&aer_formation::pinned(&plan["execution"]["formation_ref"]).unwrap()).unwrap();
        let targets = aer_formation::compare_targets(prepared.formation(),&formation).unwrap();
        assert!(targets["roles"].as_object().unwrap().values().all(|r|r["bit_differences"]==0));
        let origin = original::preflight(&plan).unwrap();
        let receipt = read(source.join("receipt.json"));
        let spec = read(source.parent().unwrap().join("spec.json"));
        let id = wire::text(&spec["original_account"],"computation_id");
        let account = crate::aer_market::account_input(&plan,&formation,prepared.formation(),"candidate","normal",id).unwrap();
        let ledger = crate::aer_ledger_audit::audit(&account,&source,&receipt["tables"]).unwrap();
        assert_eq!(ledger["status"],"passed");
        let capacity = crate::aer_capacity::from_plan(&plan).unwrap();
        let capacity = crate::aer_capacity::audit(&capacity,&source,&receipt["tables"]).unwrap();
        assert_eq!(capacity["daily_adv_passed"],true);
        let evidence = input("QR_AER_DURATION_OUTPUT");
        create(&evidence,wire::canonical(&json!({"plan_sha256":wire::hash(&plan).unwrap(),"target_comparison":targets,
            "ledger":ledger,"capacity":capacity,"original":origin})).unwrap().as_bytes()).unwrap();
    }

    #[test]
    #[ignore = "requires a registered AER plan and its pinned market; no account is funded"]
    fn prepares_registered_unpaired_aer_without_funding() {
        let plan = wire::parse(&fs::read(std::env::var_os("QR_AER_WORKER_PLAN").unwrap()).unwrap()).unwrap();
        let release = PathBuf::from(std::env::var_os("QR_AER_WORKER_RELEASE").unwrap());
        let prepared = prepare(&plan, &release).unwrap();
        assert_eq!(prepared.account_count(), plan["accounts"].as_array().unwrap().len());
        let source = preflight(&plan,&release).unwrap();
        checked_origin(&plan,&source).unwrap();
        original::check_calendar(&plan,&source["calendar"],prepared.formation().dates()).unwrap();
        let formation = wire::parse(&aer_formation::pinned(&plan["execution"]["formation_ref"]).unwrap()).unwrap();
        let targets = aer_formation::compare_targets(prepared.formation(), &formation).unwrap();
        assert!(targets["roles"].as_object().unwrap().values().all(|x| x["bit_differences"] == 0));
        let receipts = aer_formation::compare_style_receipts(prepared.formation(), &formation).unwrap();
        assert!(receipts.as_object().unwrap().values().all(|x| x["differences"] == 0));
        for (role, rows) in &prepared.formation().receipts {
            let original = aer_formation::pinned(&formation["roles"][role]["receipt_ref"]).unwrap();
            let encoded = if role == "fixed_dividend" {
                crate::etf_account_tables::encode_aer232_fixed_receipt(rows).unwrap()
            } else {
                crate::etf_account_tables::encode_aer232_formation(rows).unwrap()
            };
            let old = SerializedFileReader::new(Bytes::from(original)).unwrap();
            let new = SerializedFileReader::new(Bytes::from(encoded)).unwrap();
            let schema = |reader: &SerializedFileReader<Bytes>| reader.metadata().file_metadata().schema_descr()
                .columns().iter().map(|c| (c.name().to_owned(), c.physical_type(), c.logical_type())).collect::<Vec<_>>();
            assert_eq!(schema(&old), schema(&new));
            assert_eq!(old.metadata().file_metadata().num_rows(), new.metadata().file_metadata().num_rows());
            for (a, b) in old.get_row_iter(None).unwrap().zip(new.get_row_iter(None).unwrap()) {
                let a = a.unwrap(); let b = b.unwrap();
                assert!(a.get_column_iter().zip(b.get_column_iter()).all(|((an,av),(bn,bv))| an == bn && av == bv));
            }
        }
        let mut incomplete = plan.clone();
        incomplete["accounts"].as_array_mut().unwrap().pop();
        assert!(prepare(&incomplete, &release).is_err());
    }

    #[test]
    #[ignore = "requires a retained, independently audited engineering AER receipt"]
    fn binds_formation_provenance_to_retained_audit() {
        let plan = wire::parse(&fs::read(std::env::var_os("QR_AER_WORKER_PLAN").unwrap()).unwrap()).unwrap();
        let saved = wire::parse(&fs::read(std::env::var_os("QR_AER_WORKER_SAVED_AUDIT").unwrap()).unwrap()).unwrap();
        let mut report = saved["report"].clone();
        report["evaluation"]["formation_provenance"] = formation_provenance(&report["ledger_audit"]).unwrap();
        assert!(check_delivery(&plan, &report, &saved["files"]).is_ok());
        report["evaluation"]["formation_provenance"]["role_receipts"]["deployed"] = json!("native_formed");
        assert!(check_delivery(&plan, &report, &saved["files"]).is_err());
    }
}
