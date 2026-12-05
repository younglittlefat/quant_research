#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/plan.rs"] mod plan;
#[path = "../src/native_sealing.rs"] mod native_sealing;

use ed25519_dalek::{Signature, SigningKey, Verifier};
use serde_json::{json, Value};

fn fixture() -> (Value, Value, Value) {
    let roles = json!([{"role":"candidate","cohort":"continuous","scenario":"normal"},
                       {"role":"base","cohort":"continuous","scenario":"normal"}]);
    let plan = json!({"schema":"qr-backtest-plan-v1","trial_id":"trial-1","task_id":"task-1",
        "lane":"trend_following","definition_sha256":"a".repeat(64),"plan_revision":"b".repeat(64),
        "build_sha256":"c".repeat(64),"principals":["research"],"runner":"historical","execution":{},
        "accounts":roles,"disclosure":"owner"});
    let job = json!({"run_id":"0123456789abcdef0123456789abcdef","state":"sealing",
        "trial_id":plan["trial_id"],"definition_sha256":plan["definition_sha256"],
        "principal":"research","disclosure":"owner","plan_sha256":wire::hash(&plan).unwrap()});
    let name = "accounts/账.parquet";
    let sha = wire::sha256(b"abcde");
    let saved = json!({"attested_at":"2026-12-05T00:00:00.000000+00:00",
        "files":{(name):{"sha256":sha,"bytes":5}},"report":{"audit_version":"audit-fixture",
        "evaluation":{"stress_reference":{"schema":"qr-advisory-stress-v1", "purpose":"research_reference_only",
            "status":"unavailable", "reason":"fixture diagnostic unavailable"},"annualized":1.2e-5,
            "delivery_compatibility":{"status":"verified","scope":"engineering_fixture"}},
        "accounts":[{"role":"candidate","cohort":"continuous","scenario":"normal",
                     "computation_id":"d".repeat(64),"evidence":[name]},
                    {"role":"base","cohort":"continuous","scenario":"normal",
                     "computation_id":"e".repeat(64),"evidence":[name]}]}});
    (plan, job, saved)
}

fn make(plan: &Value, job: &Value, saved: &Value) -> error::Result<Value> {
    let raw = native_sealing::bundle(&saved["files"])?;
    let reference = json!({"sha256":wire::sha256(&raw),"bytes":raw.len()});
    native_sealing::sign(plan, job, saved, &raw, &reference, "eng-fixture", &SigningKey::from_bytes(&[9;32]))
}

#[test]
fn python_golden_bundle_and_attestation_match() {
    let (plan, job, saved) = fixture();
    assert_eq!(wire::hash(&plan).unwrap(), "cac0c122d8ac974ee2792d6425245e08195361d0c121a95d85676e3e1ebebd0c");
    let raw = native_sealing::bundle(&saved["files"]).unwrap();
    assert_eq!(raw.len(), 251);
    assert_eq!(wire::sha256(&raw), "5cf8a4c5fcaa79b120fdc8c37d0e5c15774b90599bb5a2e4e3e5a401d937cf0a");
    let envelope = make(&plan, &job, &saved).unwrap();
    assert_eq!(envelope["signature"], "3c498e923f423f332e9b2370ca62733b039bd4ae5e9242d74fd3ba7d2795fb1e9a0aa4061303f132f69f60548204c3c786933e2eaf68bbbee81a894598432306");
    let mut bytes = [0u8;64];
    hex::decode_to_slice(envelope["signature"].as_str().unwrap(), &mut bytes).unwrap();
    SigningKey::from_bytes(&[9;32]).verifying_key().verify(
        wire::canonical(&envelope["manifest"]).unwrap().as_bytes(), &Signature::from_bytes(&bytes)).unwrap();
    assert_eq!(envelope["manifest"]["accounts"][0]["evidence"][0]["sha256"], wire::sha256(b"abcde"));
    if let Some(path) = std::env::var_os("QR_SEAL_FIXTURE_OUT") {
        use std::io::Write;
        let mut output = std::fs::OpenOptions::new().write(true).create_new(true).open(path).unwrap();
        let data = json!({"plan":plan,"bundle_utf8":std::str::from_utf8(&raw).unwrap(),"envelope":envelope});
        output.write_all(wire::canonical(&data).unwrap().as_bytes()).unwrap();
    }
}

#[test]
fn rejects_changes_to_audit_scope_inventory_and_bundle() {
    let (plan, job, saved) = fixture();
    let raw = native_sealing::bundle(&saved["files"]).unwrap();
    let reference = json!({"sha256":wire::sha256(&raw),"bytes":raw.len()});
    let key = SigningKey::from_bytes(&[9;32]);
    let mut changed = reference.clone(); changed["bytes"] = json!(raw.len()+1);
    assert_eq!(native_sealing::sign(&plan,&job,&saved,&raw,&changed,"eng-fixture",&key).unwrap_err().code,
               "verified_evidence_changed");
    let mut changed = job.clone(); changed["plan_sha256"] = json!("0".repeat(64));
    assert_eq!(make(&plan,&changed,&saved).unwrap_err().code,"sealing_scope_differs");
    let mut changed = job.clone(); changed["principal"] = json!("unauthorized");
    assert_eq!(make(&plan,&changed,&saved).unwrap_err().code,"sealing_scope_differs");
    let mut changed = job.clone(); changed["disclosure"] = json!("restricted");
    assert_eq!(make(&plan,&changed,&saved).unwrap_err().code,"sealing_scope_differs");
    let mut changed = saved.clone(); changed["report"]["accounts"][0]["evidence"] = json!(["missing"]);
    assert_eq!(make(&plan,&job,&changed).unwrap_err().code,"account_evidence_not_archived");
    let mut changed = saved.clone(); changed["report"]["accounts"][0]["evidence"] = json!(["accounts/账.parquet","accounts/账.parquet"]);
    assert_eq!(make(&plan,&job,&changed).unwrap_err().code,"invalid_account_evidence");
    let mut changed = saved.clone(); changed["report"]["accounts"].as_array_mut().unwrap().pop();
    assert_eq!(make(&plan,&job,&changed).unwrap_err().code,"invalid_verification_receipt");
    let mut changed = saved.clone(); changed["report"]["evaluation"]["stress_reference"] = Value::Null;
    assert_eq!(make(&plan,&job,&changed).unwrap_err().code,"invalid_stress_reference");
    let mut changed = saved.clone(); changed["report"]["evaluation"]["delivery_compatibility"] = json!({"status":"unavailable","reason":"fixture delivery incomplete"});
    assert_eq!(make(&plan,&job,&changed).unwrap_err().code,"audit_not_publishable");
    let mut changed = saved.clone(); changed["report"]["evaluation"].as_object_mut().unwrap().remove("delivery_compatibility");
    assert!(make(&plan,&job,&changed).is_ok());
    changed["report"]["audit_version"] = json!("historical_exact_native_v1");
    assert_eq!(make(&plan,&job,&changed).unwrap_err().code,"audit_not_publishable");
    let mut historical_plan = plan.clone();
    historical_plan["execution"]["schema"] = json!("qr-trend62-rust-historical-v1");
    let mut historical_job = job.clone(); historical_job["plan_sha256"] = json!(wire::hash(&historical_plan).unwrap());
    let mut changed = saved.clone(); changed["report"]["evaluation"].as_object_mut().unwrap().remove("delivery_compatibility");
    assert_eq!(make(&historical_plan,&historical_job,&changed).unwrap_err().code,"audit_not_publishable");
    let mut changed = saved.clone(); changed["report"]["evaluation"]["delivery_compatibility"] = json!({"status":"unknown"});
    assert_eq!(make(&plan,&job,&changed).unwrap_err().code,"audit_not_publishable");
    let mut changed = saved.clone(); changed["report"]["audit_version"] = json!("historical_exact_native_v1");
    assert_eq!(make(&plan,&job,&changed).unwrap_err().code,"audit_not_publishable");
    let mut changed = saved.clone(); changed["files"]["../escape"] = json!({"sha256":"a".repeat(64),"bytes":1});
    assert_eq!(make(&plan,&job,&changed).unwrap_err().code,"invalid_verified_inventory");
}

#[test]
fn historical_schemas_bind_review_to_their_registered_source() {
    for schema in ["qr-trend62-rust-historical-v1", "qr-fire-rust-historical-v1"] {
        let (mut plan, mut job, mut saved) = fixture();
        let review = "7".repeat(64);
        plan["execution"]["schema"] = json!(schema);
        if schema == "qr-fire-rust-historical-v1" {
            saved["report"]["original_attestation"] = json!({"manifest":{"evaluation":{"original_review_sha256":review}}});
        } else {
            plan["execution"]["economic_review_ref"] = json!({"sha256":review});
        }
        job["plan_sha256"] = json!(wire::hash(&plan).unwrap());
        saved["report"]["audit_version"] = json!("historical_exact_native_v1");
        saved["report"]["evaluation"]["original_review_sha256"] = json!(review);
        saved["report"]["evaluation"]["delivery_compatibility"] = json!({
            "status":"verified", "scope":"historical_fixture", "plan_sha256":job["plan_sha256"],
            "evidence_sha256":wire::hash(&saved["files"]).unwrap(),
            "original_attestation_sha256":"a".repeat(64), "original_review_sha256":review});
        assert!(make(&plan, &job, &saved).is_ok());
        let mut changed = saved.clone();
        changed["report"]["audit_version"] = json!("audit-fixture");
        assert_eq!(make(&plan, &job, &changed).unwrap_err().code, "audit_not_publishable");
        if schema == "qr-fire-rust-historical-v1" {
            changed = saved.clone();
            changed["report"]["original_attestation"]["manifest"]["evaluation"]["original_review_sha256"] = json!("0".repeat(64));
            assert_eq!(make(&plan, &job, &changed).unwrap_err().code, "audit_not_publishable");
        }
    }
}

#[test]
fn stress_roles_cohorts_scenarios_and_unavailable_reasons_are_checked() {
    let accounts = json!([
        {"role":"candidate","cohort":"continuous","scenario":"normal"},
        {"role":"candidate","cohort":"continuous","scenario":"cost"},
        {"role":"candidate","cohort":"cash_start_2026","scenario":"normal"},
        {"role":"base","cohort":"continuous","scenario":"normal"},
        {"role":"base","cohort":"continuous","scenario":"late"},
        {"role":"control","cohort":"continuous","scenario":"cost"}
    ]);
    let risk = json!({"annual_return":0.1,"annual_volatility":0.2,"max_drawdown":-0.1,"total_return":0.1,"sessions":252});
    let delta = json!({"annual_return":-0.01,"annual_volatility":0.01,"max_drawdown":-0.01});
    let unavailable = json!({"status":"unavailable","reason":"fixture has no diagnostic input"});
    let common = json!({"cohort":"continuous","normal":risk,
        "worst_realized_20_sessions":unavailable,"sector_concentration":unavailable,
        "concentration":{"status":"available","years":{"2026":{}}},
        "execution_cohort":"continuous","execution":{"status":"no_fills","normal":risk,"samples":[]},
        "verified_scenarios":{}});
    let mut candidate = common.clone();
    candidate["execution_cohort"] = json!("cash_start_2026");
    candidate["verified_scenarios"] = json!({"cost":{"metrics":risk,"delta":delta}});
    let mut base = common;
    base["verified_scenarios"] = json!({"late":unavailable});
    let stress = json!({"schema":"qr-advisory-stress-v1","purpose":"research_reference_only",
        "approved_accounts":6,"attribution_unit":"traded_instrument_no_fund_lookthrough",
        "risk_basis":"fixture","sample_basis":"fixture","concentration_basis":"fixture",
        "roles":{"candidate":candidate,"base":base,"control":unavailable}});
    assert!(native_sealing::validate_stress_reference(&accounts, &stress).is_ok());
    let mut changed = stress.clone(); changed["roles"].as_object_mut().unwrap().remove("base");
    assert_eq!(native_sealing::validate_stress_reference(&accounts, &changed).unwrap_err().code, "invalid_stress_reference");
    let mut changed = stress.clone(); changed["roles"]["candidate"]["verified_scenarios"] = json!({});
    assert_eq!(native_sealing::validate_stress_reference(&accounts, &changed).unwrap_err().code, "invalid_stress_reference");
    let mut changed = stress.clone(); changed["roles"]["base"]["verified_scenarios"]["late"]["reason"] = json!("");
    assert_eq!(native_sealing::validate_stress_reference(&accounts, &changed).unwrap_err().code, "invalid_stress_reference");
    let mut changed = stress.clone(); changed["roles"]["candidate"]["execution_cohort"] = json!("continuous");
    assert_eq!(native_sealing::validate_stress_reference(&accounts, &changed).unwrap_err().code, "invalid_stress_reference");
    let mut changed = stress.clone(); changed["roles"]["control"] = json!({"status":"unavailable"});
    assert_eq!(native_sealing::validate_stress_reference(&accounts, &changed).unwrap_err().code, "invalid_stress_reference");
    let mut partial = stress.clone();
    partial["roles"]["candidate"]["execution"] = json!({"status":"partial","normal":risk,"samples":[
        {"case":"miss_rebalances","selection":["2026-01-05"],"status":"unavailable","reason":"fixture calendar unavailable"}]});
    assert!(native_sealing::validate_stress_reference(&accounts, &partial).is_ok());
    partial["roles"]["candidate"]["execution"]["samples"][0]["reason"] = json!("");
    assert_eq!(native_sealing::validate_stress_reference(&accounts, &partial).unwrap_err().code, "invalid_stress_reference");
    let global = json!({"schema":"qr-advisory-stress-v1","purpose":"research_reference_only",
        "status":"unavailable","reason":"fixture overall failure"});
    assert!(native_sealing::validate_stress_reference(&accounts, &global).is_ok());
    let mut changed = global; changed["reason"] = json!("");
    assert_eq!(native_sealing::validate_stress_reference(&accounts, &changed).unwrap_err().code, "invalid_stress_reference");
    let (plan, job, mut saved) = fixture();
    let qualification = json!({"schema":"qr-backtest-qualification-v1","basis":"fixture",
        "production_adoption_certified":false,"live_opening_tradability_certified":false});
    saved["report"]["evaluation"]["qualification"] = qualification.clone();
    assert_eq!(make(&plan, &job, &saved).unwrap()["manifest"]["evaluation"]["qualification"], qualification);
}

#[test]
#[ignore = "requires the separately verified signed stress sample"]
fn signed_dividend_stress_sample_compatibility() {
    let path = std::env::var_os("QR_STRESS_VERIFIED_SAMPLE").expect("verified sample path required");
    let raw = std::fs::read(path).unwrap();
    assert_eq!(wire::sha256(&raw), "ff06acf482f39b22d27a51ac591c8aa64bcfbe6e5e1ab20b177b9be23fffa7d2");
    let sample = wire::parse(&raw).unwrap();
    assert_eq!(sample["accounts"].as_array().unwrap().len(), 352);
    native_sealing::validate_stress_reference(&sample["accounts"], &sample["stress_reference"]).unwrap();
    println!("signed_stress_fixture_accounts=352 roles=11");
}
