//! Read-only verification against an operator-supplied release and its CAS catalog.
use crate::{
    error::{Error, Result},
    plan::{self, Registry},
    queue::Store,
    wire,
};
use ed25519_dalek::{Signature, VerifyingKey};
use mysql::{prelude::Queryable, Params};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs::{self, File},
    io::Read,
    path::{Path, PathBuf},
};

fn bad(code: &'static str) -> Error {
    Error::bad(code)
}

pub fn verify(
    release: &Path,
    envelope: Value,
    run_id: &str,
    trial: &str,
    definition: &str,
    reconcile_trend: bool,
) -> Result<Value> {
    let settings = wire::parse(
        &fs::read(release.join("installation.json"))
            .map_err(|_| bad("installation_unavailable"))?,
    )?;
    let registry = Registry::new(&json!([]), Some(&release.join("plans")))?;
    let plan = registry.get(trial, definition, "research")?;
    let manifest = verify_manifest(&envelope, &settings, &plan, run_id)?;
    let archive = PathBuf::from(wire::text(&settings, "archive_root"));
    if !archive.is_absolute() {
        return Err(bad("missing_archive_root"));
    }
    let store = Store::new(
        wire::text(&settings, "store_prefix"),
        wire::text(&settings, "environment"),
    )?;
    verify_members(manifest, &archive, &store)?;
    let evaluation = &manifest["evaluation"];
    let mut proof = json!({
        "run_id":run_id,"trial_id":trial,"scope":manifest["environment"],"build_sha256":manifest["build_sha256"],
        "artifact":manifest["artifact_ref"],"verified_accounts":manifest["accounts"].as_array().unwrap().len(),
        "qualification":evaluation["qualification"],"qualification_source":if evaluation.get("qualification").is_some_and(|x|!x.is_null()) {
             "signed_manifest"
        } else {"absent_from_older_manifest"},
        "stress_reference":evaluation.get("stress_reference").cloned().unwrap_or_else(||json!({"status":"not_recorded"}))
    });
    if reconcile_trend {
        let repriced = match wire::text(&plan, "runner") {
            "historical" if plan["execution"].get("cost_policy").is_none() => false,
            "trend_historical_native_cost"
                if plan["execution"]["cost_policy"] == "trend_live_daily_20261204"
                    && evaluation["cost_policy"] == "trend_live_daily_20261204" =>
            {
                true
            }
            _ => return Err(bad("unsupported_trend_reconciliation_plan")),
        };
        if plan["lane"] != "trend_following" {
            return Err(bad("unsupported_trend_reconciliation_plan"));
        }
        proof["trend_ledger_reconciliation"] =
            crate::trend_ledger::reconcile(manifest, repriced, |member| {
                read_member(&archive, member)
            })?;
    }
    Ok(proof)
}

fn read_member(root: &Path, reference: &Value) -> Result<Vec<u8>> {
    let sha = wire::text(reference, "sha256");
    if !wire::digest(sha) {
        return Err(bad("invalid_account_ref"));
    }
    let raw =
        fs::read(coordinates(root, sha).0).map_err(|_| bad("bundle_member_readback_failed"))?;
    if reference["bytes"].as_u64() != Some(raw.len() as u64) || wire::sha256(&raw) != sha {
        return Err(bad("bundle_member_readback_failed"));
    }
    Ok(raw)
}

pub(crate) fn verify_manifest<'a>(
    envelope: &'a Value,
    settings: &Value,
    plan: &Value,
    run_id: &str,
) -> Result<&'a Value> {
    if !wire::fields(envelope, &["manifest", "signature"]) {
        return Err(bad("invalid_attestation_fields"));
    }
    let m = &envelope["manifest"];
    if !wire::fields(
        m,
        &[
            "schema",
            "environment",
            "key_id",
            "run_id",
            "trial_id",
            "task_id",
            "lane",
            "definition_sha256",
            "plan_revision",
            "plan_sha256",
            "build_sha256",
            "audit_version",
            "attested_at",
            "accounts",
            "evaluation",
            "artifact_ref",
        ],
    ) {
        return Err(bad("invalid_manifest_fields"));
    }
    let id = wire::text(m, "key_id");
    if !wire::token(id) || m["key_id"] != settings["key_id"] {
        return Err(bad("untrusted_signing_key"));
    }
    let sig = wire::text(envelope, "signature");
    if sig.len() != 128
        || !sig
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err(bad("invalid_attestation_signature"));
    }
    let mut public = [0; 32];
    hex::decode_to_slice(wire::text(settings, "public_key_hex"), &mut public)
        .map_err(|_| bad("invalid_public_key"))?;
    let public = VerifyingKey::from_bytes(&public).map_err(|_| bad("invalid_public_key"))?;
    let mut raw_signature = [0; 64];
    hex::decode_to_slice(sig, &mut raw_signature)
        .map_err(|_| bad("invalid_attestation_signature"))?;
    public
        .verify_strict(
            wire::canonical(m)?.as_bytes(),
            &Signature::from_bytes(&raw_signature),
        )
        .map_err(|_| bad("invalid_attestation_signature"))?;
    if m["schema"] != "qr-backtest-attestation-v1"
        || m["environment"] != "engineering"
        || m["environment"] != settings["environment"]
        || m["run_id"] != run_id
        || !wire::run_id(run_id)
        || ![
            "trial_id",
            "task_id",
            "lane",
            "definition_sha256",
            "plan_revision",
            "build_sha256",
        ]
        .iter()
        .all(|k| m[k] == plan[k])
        || m["build_sha256"] != settings["build_sha256"]
        || m["plan_sha256"] != wire::hash(plan)?
        || !wire::token(wire::text(m, "audit_version"))
        || !m["attested_at"].is_string()
        || !m["evaluation"].as_object().is_some_and(|e| !e.is_empty())
    {
        return Err(bad("attestation_scope_differs"));
    }
    if plan::account_matrix(&m["accounts"], false)?
        != plan::account_matrix(&plan["accounts"], true)?
    {
        return Err(bad("attestation_account_matrix_differs"));
    }
    if !m["accounts"]
        .as_array()
        .unwrap()
        .iter()
        .all(|a| wire::digest(wire::text(a, "computation_id")))
    {
        return Err(bad("invalid_computation_identity"));
    }
    Ok(m)
}

fn coordinates(archive: &Path, sha: &str) -> (PathBuf, String) {
    let [a, b] = [&sha[..2], &sha[2..4]];
    let path = archive
        .join("quant_research")
        .join("objects")
        .join("sha256")
        .join(a)
        .join(b)
        .join(sha);
    (
        path,
        format!("bt-archive://quant_research/sha256/{a}/{b}/{sha}"),
    )
}

fn add_size(wanted: &mut BTreeMap<String, u64>, sha: &str, size: u64) -> Result<()> {
    if wanted
        .insert(sha.into(), size)
        .is_some_and(|prev| prev != size)
    {
        Err(bad("inconsistent_artifact_size"))
    } else {
        Ok(())
    }
}

pub(crate) fn verify_members(manifest: &Value, root: &Path, store: &Store) -> Result<()> {
    let bundle = &manifest["artifact_ref"];
    let sha = wire::text(bundle, "sha256");
    if !wire::fields(bundle, &["sha256", "bytes"]) || !wire::digest(sha) {
        return Err(bad("invalid_artifact_ref"));
    }
    let bundle_size = bundle["bytes"]
        .as_u64()
        .filter(|size| *size > 0)
        .ok_or_else(|| bad("invalid_artifact_ref"))?;
    let raw = fs::read(coordinates(root, sha).0).map_err(|_| bad("artifact_ref_changed"))?;
    if raw.len() as u64 != bundle_size || wire::sha256(&raw) != sha {
        return Err(bad("artifact_ref_changed"));
    }
    let archive = wire::parse(&raw)?;
    let files = archive["files"]
        .as_object()
        .filter(|map| !map.is_empty() && archive["schema"] == 1)
        .ok_or_else(|| bad("invalid_bundle_manifest"))?;
    let mut wanted = BTreeMap::new();
    for (name, entry) in files {
        let artifact = wire::text(entry, "sha256");
        if !wire::member_name(name) || !wire::digest(artifact) {
            return Err(bad("invalid_bundle_member"));
        }
        add_size(
            &mut wanted,
            artifact,
            entry["byte_size"]
                .as_u64()
                .ok_or_else(|| bad("invalid_bundle_member"))?,
        )?;
    }
    for account in manifest["accounts"].as_array().unwrap() {
        let refs = account["evidence"]
            .as_array()
            .filter(|a| !a.is_empty())
            .ok_or_else(|| bad("missing_account_evidence"))?;
        let mut seen = BTreeSet::new();
        for r in refs {
            let name = wire::text(r, "path");
            if !wire::fields(r, &["path", "sha256", "bytes"])
                || !wire::member_name(name)
                || !seen.insert(name)
                || r["bytes"].as_u64().is_none()
            {
                return Err(bad("invalid_account_ref"));
            }
            let member = files.get(name).ok_or_else(|| bad("invalid_account_ref"))?;
            if r["sha256"] != member["sha256"] || r["bytes"] != member["byte_size"] {
                return Err(bad("account_ref_differs_from_bundle"));
            }
        }
    }
    add_size(&mut wanted, sha, bundle_size)?;
    let mut conn = store.connection()?;
    let ids = wanted.keys().collect::<Vec<_>>();
    for chunk in ids.chunks(200) {
        let placeholders = vec!["?"; chunk.len()].join(",");
        let params = Params::Positional(chunk.iter().map(|s| s.as_str().into()).collect());
        let found: Vec<(String, u64, String)> = conn.exec(
            format!(
                "SELECT sha256,byte_size,uri FROM {} WHERE sha256 IN ({placeholders})",
                store.table("object")
            ),
            params,
        )?;
        if found.len() != chunk.len() {
            return Err(bad("bundle_member_readback_failed"));
        }
        for (id, size, uri) in found {
            if !wire::digest(&id) {
                return Err(bad("bundle_member_readback_failed"));
            }
            let (path, expect_uri) = coordinates(root, &id);
            if wanted.get(&id) != Some(&size) || uri != expect_uri {
                return Err(bad("bundle_member_readback_failed"));
            }
            if id != sha {
                verify_file(&path, &id, size)?;
            }
        }
    }
    Ok(())
}

fn verify_file(path: &Path, sha: &str, expected: u64) -> Result<()> {
    let mut f = File::open(path).map_err(|_| bad("bundle_member_readback_failed"))?;
    let mut hash = Sha256::new();
    let mut size = 0;
    let mut buf = [0; 65536];
    loop {
        let n = f
            .read(&mut buf)
            .map_err(|_| bad("bundle_member_readback_failed"))?;
        if n == 0 {
            break;
        }
        hash.update(&buf[..n]);
        size += n as u64;
    }
    if size != expected || hex::encode(hash.finalize()) != sha {
        return Err(bad("bundle_member_readback_failed"));
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use ed25519_dalek::{Signer, SigningKey};

    #[test]
    fn signature_cannot_substitute_another_trial_or_incomplete_roles() {
        let key = SigningKey::from_bytes(&[9; 32]);
        let plan = json!({
            "trial_id":"trial-1","task_id":"task-1","lane":"trend_following",
            "definition_sha256":"a".repeat(64),"plan_revision":"b".repeat(64),"build_sha256":"c".repeat(64),
            "accounts":[{"role":"candidate","cohort":"continuous","scenario":"normal"}]
        });
        let settings = json!({"key_id":"eng-fixture","public_key_hex":hex::encode(key.verifying_key().as_bytes()),
                            "build_sha256":plan["build_sha256"],"environment":"engineering"});
        let run = "0123456789abcdef0123456789abcdef";
        let mut claims = json!({
            "schema":"qr-backtest-attestation-v1","environment":"engineering","key_id":"eng-fixture","run_id":run,
            "trial_id":plan["trial_id"],"task_id":plan["task_id"],"lane":plan["lane"],
            "definition_sha256":plan["definition_sha256"],"plan_revision":plan["plan_revision"],
            "plan_sha256":wire::hash(&plan).unwrap(),"build_sha256":plan["build_sha256"],
            "audit_version":"audit-test","attested_at":"2026-12-05T00:00:00.000000+00:00",
            "accounts":[{"role":"candidate","cohort":"continuous","scenario":"normal","computation_id":"d".repeat(64)}],
            "evaluation":{"annualized":1.2e-5},"artifact_ref":{"sha256":"0".repeat(64),"bytes":1}
        });
        let sign = |claims: &Value| {
            json!({"manifest":claims,
            "signature":hex::encode(key.sign(wire::canonical(claims).unwrap().as_bytes()).to_bytes())})
        };
        let mut envelope = sign(&claims);
        assert!(verify_manifest(&envelope, &settings, &plan, run).is_ok());
        envelope["manifest"]["evaluation"]["annualized"] = json!(0.0);
        assert_eq!(
            verify_manifest(&envelope, &settings, &plan, run)
                .unwrap_err()
                .code,
            "invalid_attestation_signature"
        );
        claims["trial_id"] = json!("trial-2");
        assert_eq!(
            verify_manifest(&sign(&claims), &settings, &plan, run)
                .unwrap_err()
                .code,
            "attestation_scope_differs"
        );
        claims["trial_id"] = plan["trial_id"].clone();
        claims["accounts"][0]["role"] = json!("base");
        assert_eq!(
            verify_manifest(&sign(&claims), &settings, &plan, run)
                .unwrap_err()
                .code,
            "attestation_account_matrix_differs"
        );
    }
}
