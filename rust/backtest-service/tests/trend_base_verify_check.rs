//! Read-only, explicitly frozen historical receipt and persisted matrix check.
//! This never executes a financial account or issues a signature.
#[path = "../src/error.rs"] mod error;
#[path = "../src/wire.rs"] mod wire;
#[path = "../src/metrics.rs"] mod metrics;
#[path = "../src/plan.rs"] mod plan;
#[path = "../src/attestation.rs"] mod attestation;
#[path = "../src/trend_ledger.rs"] mod trend_ledger;
#[path = "../src/trend_base.rs"] mod trend_base;
#[path = "../src/trend_signal.rs"] mod trend_signal;
#[path = "../src/trend_signal_cluster.rs"] mod trend_signal_cluster;
#[path = "../src/trend_signal_components.rs"] mod trend_signal_components;
#[path = "../src/trend_signal_csv.rs"] mod trend_signal_csv;
#[path = "../src/trend_signal_formation.rs"] mod trend_signal_formation;
#[path = "../src/trend_signal_momentum.rs"] mod trend_signal_momentum;
#[path = "../src/trend_signal_rolling.rs"] mod trend_signal_rolling;
#[path = "../src/trend_signal_source.rs"] mod trend_signal_source;
#[path = "../src/trend_signal_volatility.rs"] mod trend_signal_volatility;
#[path = "../src/strategy_order.rs"] mod strategy_order;
#[path = "../src/trend_replay.rs"] mod trend_replay;
#[path = "../src/trend_base_readback.rs"] mod trend_base_readback;
#[path = "../src/trend_base_evaluation.rs"] mod trend_base_evaluation;
#[path = "../src/trend_base_verify.rs"] mod trend_base_verify;
#[path = "../src/parquet_output.rs"] mod parquet_output;
#[path = "../src/trend_base_tables.rs"] mod trend_base_tables;

use std::{fs, path::PathBuf};

// `attestation::verify_manifest` is the actual service signature verifier.
// Its separate full-service entrypoint references queue; this tiny harness
// cannot call that entrypoint, and never substitutes a mock for a successful
// catalog lookup. The fixture checks the real original CAS/catalog itself.
mod queue {
    use crate::error::{Error, Result};
    pub struct Store;
    impl Store {
        pub fn new(_: &str, _: &str) -> Result<Self> { Err(Error::bad("queue_unavailable_in_read_only_harness")) }
        pub fn get(&self, _: &str) -> Result<Option<serde_json::Value>> { Err(Error::bad("queue_unavailable_in_read_only_harness")) }
        pub fn connection(&self) -> Result<mysql::PooledConn> { Err(Error::bad("queue_unavailable_in_read_only_harness")) }
        pub fn table(&self, _: &str) -> String { unreachable!("queue is unavailable in this harness") }
    }
}

fn env(name: &str) -> String { std::env::var(name).unwrap_or_else(|_| panic!("missing {name}")) }

#[test]
#[ignore = "read-only check of a frozen original receipt and existing matrix output"]
fn audit_frozen_matrix() {
    let plan = wire::parse(&fs::read(env("QR_TREND_VERIFY_PLAN")).unwrap()).unwrap();
    let packet = fs::read(env("QR_TREND_VERIFY_PACKET")).unwrap();
    let workload = fs::read(plan["execution"]["workload_ref"]["path"].as_str().unwrap()).unwrap();
    let review = fs::read(plan["execution"]["economic_review_ref"]["path"].as_str().unwrap()).unwrap();
    let settings = wire::parse(&fs::read(env("QR_TREND_VERIFY_SETTINGS")).unwrap()).unwrap();
    let envelope_bytes = fs::read(env("QR_TREND_VERIFY_ENVELOPE")).unwrap();
    assert_eq!(wire::sha256(&envelope_bytes),env("QR_TREND_VERIFY_ENVELOPE_SHA"));
    let envelope = wire::parse(&envelope_bytes).unwrap();
    let root = PathBuf::from(env("QR_TREND_VERIFY_BOOKS"));
    let receipt_bytes = fs::read(root.join("receipt.json")).unwrap();
    assert_eq!(wire::sha256(&receipt_bytes),env("QR_TREND_VERIFY_RECEIPT_SHA"));
    let receipt = wire::parse(&receipt_bytes).unwrap();
    let accounts = receipt["accounts"].as_array().unwrap();
    let old_root = PathBuf::from(settings["archive_root"].as_str().unwrap());
    let result = trend_base_verify::audit_historical(&plan,&packet,&workload,&review,&envelope,&settings,
        &env("QR_TREND_VERIFY_RUN"),
        |reference| {
            let sha = wire::text(reference,"sha256");
            if !wire::digest(sha) { return Err(error::Error::bad("invalid_digest")); }
            let path = old_root.join("quant_research").join("objects").join("sha256")
                .join(&sha[..2]).join(&sha[2..4]).join(sha);
            fs::read(path).map_err(|_| error::Error::bad("missing_original"))
        },
        |index,name| {
            let account = accounts.get(index).ok_or_else(|| error::Error::bad("missing_account"))?;
            if account["index"].as_u64() != Some(index as u64) { return Err(error::Error::bad("wrong_account")); }
            let bytes = fs::read(root.join(format!("account-{index:02}")).join(name))
                .map_err(|_| error::Error::bad("missing_output"))?;
            if account["tables"][name]["bytes"].as_u64() != Some(bytes.len() as u64)
                || account["tables"][name]["sha256"].as_str() != Some(wire::sha256(&bytes).as_str()) {
                return Err(error::Error::bad("output_changed"));
            }
            Ok(bytes)
        }).expect("historical verifier rejected inputs");
    println!("{}",serde_json::to_string(&result).unwrap());
    assert_eq!(result["status"],"passed","see the complete audit and difference report above");
    if std::env::var("QR_TREND_VERIFY_ADVERSARIAL").as_deref() == Ok("1") {
        let read_original = |reference: &serde_json::Value| -> error::Result<Vec<u8>> {
            let sha = wire::text(reference,"sha256");
            if !wire::digest(sha) { return Err(error::Error::bad("invalid_digest")); }
            fs::read(old_root.join("quant_research").join("objects").join("sha256")
                .join(&sha[..2]).join(&sha[2..4]).join(sha))
                .map_err(|_| error::Error::bad("missing_original"))
        };
        let read_output = |index: usize,name: &str| -> error::Result<Vec<u8>> {
            fs::read(root.join(format!("account-{index:02}")).join(name))
                .map_err(|_| error::Error::bad("missing_output"))
        };
        let mut altered_envelope = envelope.clone();
        let sig = altered_envelope["signature"].as_str().unwrap();
        let prefix = if sig.starts_with('0') {'1'} else {'0'};
        altered_envelope["signature"] = serde_json::json!(format!("{prefix}{}",&sig[1..]));
        assert!(trend_base_verify::audit_historical(&plan,&packet,&workload,&review,&altered_envelope,&settings,
            &env("QR_TREND_VERIFY_RUN"),read_original,read_output).is_err());
        let mut altered_packet = packet.clone();
        altered_packet[0] ^= 1;
        assert!(trend_base_verify::audit_historical(&plan,&altered_packet,&workload,&review,&envelope,&settings,
            &env("QR_TREND_VERIFY_RUN"),read_original,read_output).is_err());
        assert!(trend_base_verify::audit_historical(&plan,&packet,&workload,&review,&envelope,&settings,
            &env("QR_TREND_VERIFY_RUN"),|reference| {
                let mut data=read_original(reference)?;
                if reference["sha256"] == envelope["manifest"]["artifact_ref"]["sha256"] { data[0] ^= 1; }
                Ok(data)
            },read_output).is_err());
        let mut changed = wire::parse(&fs::read(root.join("account-00").join("book.json")).unwrap()).unwrap();
        changed["daily_account"][1]["reported_nav"] = serde_json::json!(
            changed["daily_account"][1]["reported_nav"].as_f64().unwrap()+0.01);
        let encoded = trend_base_tables::encode_native_book(&changed).unwrap();
        let tampered = trend_base_verify::audit_historical(&plan,&packet,&workload,&review,&envelope,&settings,
            &env("QR_TREND_VERIFY_RUN"),read_original,|index,name| {
                if index == 0 && name == "daily_account.parquet" { Ok(encoded[name].clone()) }
                else { read_output(index,name) }
            }).unwrap();
        assert_eq!(tampered["status"],"failed");
        assert!(!tampered["accounts"][0]["differences"].as_array().unwrap().is_empty());
        assert!(!tampered["accounts"][0]["audit_failure"].is_null());
        println!("{}",serde_json::json!({"adversarial":{"modified_signature":"rejected",
            "modified_packet":"rejected","modified_signed_artifact":"rejected",
            "valid_parquet_modified_nav":"rejected"},"tampered_report":tampered}));
    }
}
