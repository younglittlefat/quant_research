#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/plan.rs"] mod plan;
#[path = "../src/dividend_preparation.rs"] mod dividend_preparation;
#[path = "../src/dividend_definition.rs"] mod dividend_definition;

use serde_json::{json, Map, Value};
use std::{collections::BTreeMap, fs, path::PathBuf, sync::{Arc, Mutex}};
use dividend_preparation::InputArchive;

const OLD: &[u8] = include_bytes!("../../../reports/dividend-core-satellite-20261201/definition.json");
const BUILD: &str = "3333333333333333333333333333333333333333333333333333333333333333";
const TEMPLATE_SHA: &str = "11af172762c5c7ccce5c96eabc631dc0251b8684e0f18ad49ba30bb339b5e997";
const RAW: &[u8] = b"\n  {\"schema\":\"qr-dividend-core-satellite-v2\",\"study_id\":\"dividend-income-preparation-fixture\",\"core_weight\":\"0.75\",\"candidates\":{\"RANK01\":\"relative_total_return_126\",\"TREND02\":\"total_return_trend_10_months\"}}\r\n";

fn template() -> Value {
    let old = wire::parse(OLD).unwrap();
    let source_refs: Map<String, Value> = old["source_sha256"].as_object().unwrap().iter()
        .map(|(name, sha)| (name.clone(), json!({"sha256":sha,"bytes":1}))).collect();
    let reference = json!({"sha256":wire::sha256(OLD),"bytes":OLD.len()});
    let execution = json!({"definition_ref":reference,"candidate":"DCS01","sources":source_refs});
    let mut accounts = Vec::new();
    for cohort in old["cohorts"].as_object().unwrap().keys() {
        for scenario in old["scenarios"].as_object().unwrap().keys() {
            for role in ["candidate", "base", "control"] {
                accounts.push(json!({"role":role,"cohort":cohort,"scenario":scenario}));
            }
        }
    }
    json!({"schema":"qr-backtest-plan-v1","trial_id":"dividend-income-core-satellite-20261201:DCS01",
        "task_id":"dividend-income-core-satellite-20261201","lane":"a_share_dividend_income",
        "runner":"dividend_core_satellite","definition_sha256":wire::hash(&json!({
            "definition_sha256":reference["sha256"],"candidate":"DCS01"})).unwrap(),
        "plan_revision":wire::hash(&execution).unwrap(),"execution":execution,"build_sha256":BUILD,
        "disclosure":"restricted","principals":["research","other"],"accounts":accounts})
}

#[test]
fn derived_plans_match_python_and_preserve_raw_definition_bytes() {
    let template = template();
    assert_eq!(wire::hash(&template).unwrap(), TEMPLATE_SHA);
    let prepared = dividend_preparation::prepare(&template, TEMPLATE_SHA, OLD, RAW, BUILD).unwrap();
    // These hashes were produced by Python register_study using the same
    // frozen original definition, reference source map and exact request bytes.
    assert_eq!(prepared.response, json!({"study_id":"dividend-income-preparation-fixture",
        "definition_ref":{"bytes":210,"sha256":"4ac8de57a227befc7eae59c1766ce4bb46c4a17b650e92ea7dcc30d12e712d1b"},
        "template_plan_sha256":TEMPLATE_SHA,"plans":[
        {"accounts":96,"definition_sha256":"5f4c2532402e854ae61439df1b38a0af0651b78d9787c24891c9167896da88ae",
         "plan_revision":"1bd744ab3e94abfb113bfce7db77ad7270bfe9fe6ecc456baa2eadfe3c5459ee",
         "plan_sha256":"f34fc8d636e6f88ca71e304ae910bb4e9d12cdc4000d652c0a130c7eaea11d58",
         "trial_id":"dividend-income-preparation-fixture:RANK01"},
        {"accounts":96,"definition_sha256":"60c5353c4e0a2ad8ee85e40cbefd21d7ee3084ee56c38342b6c505f6bab59616",
         "plan_revision":"e4fd4b09980317a87fd80b0e6581aad7bd1ba74db1279276ffb0eb7d93ccf47b",
         "plan_sha256":"c33fa9329fc7ada4f16863800740c2111c927000c541bbb7b61951bfdcd76a9c",
         "trial_id":"dividend-income-preparation-fixture:TREND02"}]}));
    for plan in prepared.document["plans"].as_array().unwrap() {
        assert_eq!(plan["accounts"], template["accounts"]);
        assert_eq!(plan["execution"]["sources"], template["execution"]["sources"]);
        assert_eq!(plan["execution"]["template_plan_sha256"], TEMPLATE_SHA);
    }
}

#[test]
fn rejects_untrusted_template_and_invalid_or_duplicate_variants() {
    let template = template();
    assert_eq!(dividend_preparation::prepare(&template, &"0".repeat(64), OLD, RAW, BUILD).err().unwrap().code,
        "dividend_prepare_template_differs");
    let mut changed = template.clone();
    changed["execution"]["sources"]["unknown"] = json!({"sha256":null,"bytes":1});
    changed["execution"]["sources"].as_object_mut().unwrap().remove("input/calendar.parquet");
    changed["plan_revision"] = json!(wire::hash(&changed["execution"]).unwrap());
    let changed_sha = wire::hash(&changed).unwrap();
    assert_eq!(dividend_preparation::prepare(&changed, &changed_sha, OLD, RAW, BUILD).err().unwrap().code,
        "dividend_prepare_template_differs");
    let duplicate = br#"{"schema":"qr-dividend-core-satellite-v2","study_id":"dividend-income-a","core_weight":"0.5","core_weight":"0.7","candidates":{"A":"relative_total_return_126"}}"#;
    assert_eq!(dividend_preparation::prepare(&template, TEMPLATE_SHA, OLD, duplicate, BUILD).err().unwrap().code,
        "duplicate_json_field");
    let invalid = br#"{"schema":"qr-dividend-core-satellite-v2","study_id":"dividend-income-a","core_weight":"0.000","candidates":{"A":"relative_total_return_126"}}"#;
    assert_eq!(dividend_preparation::prepare(&template, TEMPLATE_SHA, OLD, invalid, BUILD).err().unwrap().code,
        "invalid_dividend_variant_core_weight");
    let invalid = br#"{"schema":"qr-dividend-core-satellite-v2","study_id":"dividend-income-a","core_weight":"0.5","candidates":{"A":"relative_total_return_126","B":"relative_total_return_126"}}"#;
    assert_eq!(dividend_preparation::prepare(&template, TEMPLATE_SHA, OLD, invalid, BUILD).err().unwrap().code,
        "invalid_dividend_variant_candidates");
}

#[test]
fn frozen_profile_accepts_python_numeric_equivalence_without_changing_raw_hash() {
    let mut old = wire::parse(OLD).unwrap();
    old["scenarios"]["normal"] = json!([1000000.0, 1.0, 1.0]);
    let old_raw = serde_json::to_vec(&old).unwrap();
    let mut template = template();
    let reference = json!({"sha256":wire::sha256(&old_raw),"bytes":old_raw.len()});
    template["execution"]["definition_ref"] = reference.clone();
    template["definition_sha256"] = json!(wire::hash(&json!({
        "definition_sha256":reference["sha256"],"candidate":"DCS01"})).unwrap());
    template["plan_revision"] = json!(wire::hash(&template["execution"]).unwrap());
    let template_sha = wire::hash(&template).unwrap();
    let prepared = dividend_preparation::prepare(&template, &template_sha, &old_raw, RAW, BUILD).unwrap();
    assert_eq!(prepared.response["definition_ref"]["sha256"], wire::sha256(RAW));
}

#[test]
fn encoded_variant_uses_the_original_bytes_as_its_definition_identity() {
    let template = template();
    let mut raw = b"\xff\xfe".to_vec();
    raw.extend(std::str::from_utf8(RAW).unwrap().encode_utf16().flat_map(u16::to_le_bytes));
    let prepared = dividend_preparation::prepare(&template, TEMPLATE_SHA, OLD, &raw, BUILD).unwrap();
    assert_eq!(prepared.response["definition_ref"], json!({"sha256":wire::sha256(&raw),"bytes":raw.len()}));
    assert_ne!(wire::sha256(&raw), wire::sha256(RAW));
}

#[derive(Default)]
struct ArchiveFixture(Mutex<BTreeMap<String, Vec<u8>>>);

impl InputArchive for ArchiveFixture {
    fn read(&self, reference: &Value) -> error::Result<Vec<u8>> {
        let objects = self.0.lock().unwrap();
        let raw = objects.get(wire::text(reference, "sha256")).ok_or_else(error::Error::unavailable)?;
        if reference["bytes"].as_u64() != Some(raw.len() as u64) || wire::sha256(raw) != reference["sha256"] {
            return Err(error::Error::unavailable());
        }
        Ok(raw.clone())
    }

    fn put_bytes(&self, bytes: &[u8]) -> error::Result<Value> {
        let sha = wire::sha256(bytes);
        self.0.lock().unwrap().insert(sha.clone(), bytes.to_vec());
        Ok(json!({"sha256":sha,"bytes":bytes.len()}))
    }
}

fn service_fixture() -> (PathBuf, Arc<dividend_preparation::Service>) {
    let root = std::env::temp_dir().join(format!("qr-dividend-preparation-{}", uuid::Uuid::new_v4().simple()));
    fs::create_dir(&root).unwrap();
    let archive = Arc::new(ArchiveFixture::default());
    archive.put_bytes(OLD).unwrap();
    let template = template();
    let settings = json!({"environment":"engineering","store_prefix":"qr_bt_eng_rust_fixture_",
        "plan_dir":root.to_str().unwrap(),"tokens":{"research":"a".repeat(64),"other":"b".repeat(64)},
        "dividend_prepare":{"trial_id":template["trial_id"],"definition_sha256":template["definition_sha256"],
                            "plan_sha256":TEMPLATE_SHA,"principals":["research"]}});
    let registry = plan::Registry::new(&json!([template]), Some(&root)).unwrap();
    let service = dividend_preparation::Service::new(&settings, &registry, archive, BUILD).unwrap();
    (root, Arc::new(service))
}

fn cleanup_fixture(root: &PathBuf) {
    let directory = root.join("prepared-dividend");
    if directory.exists() {
        for entry in fs::read_dir(&directory).unwrap() {
            let path = entry.unwrap().path();
            assert_eq!(path.parent(), Some(directory.as_path()));
            assert!(path.is_file());
            fs::remove_file(path).unwrap();
        }
        fs::remove_dir(directory).unwrap();
    }
    fs::remove_dir(root).unwrap();
}

#[test]
fn publishes_once_and_rejects_unauthorized_or_changed_bytes() {
    let (root, service) = service_fixture();
    assert_eq!(service.prepare(RAW, "other").unwrap_err().status, 404);
    let first = service.prepare(RAW, "research").unwrap();
    assert_eq!(service.prepare(RAW, "research").unwrap(), first);
    let mut changed = RAW.to_vec(); changed.push(b'\n');
    assert_eq!(service.prepare(&changed, "research").unwrap_err().status, 409);
    cleanup_fixture(&root);
}

#[test]
fn conflicting_concurrent_studies_cannot_replace_each_other() {
    let (root, service) = service_fixture();
    let a = service.clone();
    let b = service.clone();
    let first = std::thread::spawn(move || a.prepare(RAW, "research"));
    let second = std::thread::spawn(move || {
        let mut changed = RAW.to_vec(); changed.push(b'\n');
        b.prepare(&changed, "research")
    });
    let (first, second) = (first.join().unwrap(), second.join().unwrap());
    assert_eq!([first.is_ok(), second.is_ok()].iter().filter(|x| **x).count(), 1);
    assert_eq!(first.err().or_else(|| second.err()).unwrap().status, 409);
    cleanup_fixture(&root);
}

#[cfg(windows)]
#[test]
fn registry_rejects_windows_junction_for_prepared_studies() {
    use std::os::windows::fs::MetadataExt;
    let suffix = uuid::Uuid::new_v4().simple().to_string();
    let root = std::env::temp_dir().join(format!("qr-plan-root-{suffix}"));
    let outside = std::env::temp_dir().join(format!("qr-plan-outside-{suffix}"));
    fs::create_dir(&root).unwrap();
    fs::create_dir(&outside).unwrap();
    let template = template();
    let prepared = dividend_preparation::prepare(&template, TEMPLATE_SHA, OLD, RAW, BUILD).unwrap();
    let study = prepared.document["study_id"].as_str().unwrap();
    let study_file = outside.join(format!("{}.json", wire::sha256(study.as_bytes())));
    fs::write(&study_file, wire::canonical(&prepared.document).unwrap()).unwrap();
    let junction = root.join("prepared-dividend");
    let output = std::process::Command::new("cmd.exe")
        .args(["/d", "/c", "mklink", "/J"])
        .arg(&junction).arg(&outside).output().unwrap();
    assert!(output.status.success(), "junction creation failed: {}", String::from_utf8_lossy(&output.stderr));
    assert_ne!(fs::symlink_metadata(&junction).unwrap().file_attributes() & 0x400, 0);
    assert!(plan::Registry::new(&json!([]), Some(&junction)).is_err());
    let registry = plan::Registry::new(&json!([]), Some(&root)).unwrap();
    let plan = &prepared.document["plans"][0];
    assert_eq!(registry.get(plan["trial_id"].as_str().unwrap(),
        plan["definition_sha256"].as_str().unwrap(), "research").unwrap_err().code,
        "unsafe_dividend_study_file");
    fs::remove_dir(&junction).unwrap();
    fs::remove_file(&study_file).unwrap();
    fs::remove_dir(&outside).unwrap();
    fs::remove_dir(&root).unwrap();
}
