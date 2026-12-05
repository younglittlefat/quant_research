"""Freeze and run a read-only TREND62 historical verifier on existing books.

This script never starts an account and never publishes a service result. It
uses the original instance's signature/catalog and a separate engineering CAS.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import uuid

import numpy as np
import pandas as pd
import pyarrow
import quant_research

from quant_research_backtest_service.jobs import MySQLJobs
from trend_replay_fixture import OLD_RELEASE, REFERENCES, archive, engineering_store, verify_originals
from trend_signal_csv_fixture import ENGINEERING, PACKET, WORKSPACE, identity, write_json


def frozen_files(manifest_path):
    manifest_path = Path(manifest_path).resolve(strict=True)
    root = WORKSPACE.resolve(strict=True)
    if manifest_path.parent != root:
        raise RuntimeError("snapshot manifest is outside its frozen root")
    manifest = json.loads(manifest_path.read_bytes())
    if manifest.get("schema") != "qr-trend62-verifier-source-snapshot-v1":
        raise RuntimeError("unsupported source snapshot")
    result = []
    for name, expected in manifest["files"].items():
        path = (root / name).resolve(strict=True)
        if not path.is_relative_to(root):
            raise RuntimeError("snapshot member escapes root")
        actual = identity(path)
        if actual["sha256"] != expected["sha256"] or actual["bytes"] != expected["bytes"]:
            raise RuntimeError("snapshot member changed: " + name)
        result.append(actual)
    required = {
        "rust/backtest-service/src/trend_base_verify.rs",
        "rust/backtest-service/src/trend_base_evaluation.rs",
        "rust/backtest-service/src/trend_base_readback.rs",
        "rust/backtest-service/tests/trend_base_verify_check.rs",
        "rust/backtest-service/tests/trend_base_verify_fixture.py",
        "rust/backtest-service/Cargo.toml", "rust/backtest-service/Cargo.lock",
    }
    if not required <= manifest["files"].keys():
        raise RuntimeError("incomplete source snapshot")
    return identity(manifest_path), result


def main(args):
    started = time.perf_counter()
    store = engineering_store()
    snapshot, sources = frozen_files(args.snapshot_manifest)
    binary = identity(Path(args.binary).resolve(strict=True))
    compile_log = identity(Path(args.compile_log).resolve(strict=True))
    failures = [identity(Path(p).resolve(strict=True)) for p in args.prior_compile_failure]
    extra = [identity(Path(p).resolve(strict=True)) for p in args.extra_evidence]
    actual_import = Path(quant_research.__file__).resolve(strict=True)
    if not actual_import.is_relative_to(Path(r"D:\git\quant-research\src").resolve(strict=True)):
        raise RuntimeError("Python imported an unexpected source checkout")
    old_store, originals = verify_originals()
    original = originals["cash_start_2020"]
    settings = json.loads((OLD_RELEASE / "installation.json").read_bytes())
    job = MySQLJobs(old_store, "engineering").get(REFERENCES["cash_start_2020"][0])
    if job["state"] != "succeeded" or job["plan_sha256"] != original["plan_sha256"]:
        raise RuntimeError("original verified job changed")
    original_refs = {}
    for account in original["accounts"]:
        for ref in account["evidence"]:
            prior = original_refs.setdefault(ref["sha256"], ref["bytes"])
            if prior != ref["bytes"]:
                raise RuntimeError("original evidence digest has inconsistent sizes")
    for sha, size in original_refs.items():
        actual = identity(old_store.resolve(sha))
        if actual["sha256"] != sha or actual["bytes"] != size:
            raise RuntimeError("original signed CAS member changed")
    root = ENGINEERING.resolve(strict=True)
    existing = root / "proofs" / "trend62-matrix-22e80e8a5fe143dbb2348d4945163b8e"
    spec_path, receipt_path, matrix_proof = existing / "spec.json", existing / "books" / "receipt.json", existing / "proof.json"
    spec = json.loads(spec_path.read_bytes())
    receipt = json.loads(receipt_path.read_bytes())
    if receipt.get("cohort") != "cash_start_2020" or len(receipt.get("accounts", [])) != 18:
        raise RuntimeError("existing matrix scope changed")
    plan_path = Path(spec["plan"]["path"]).resolve(strict=True)
    plan = json.loads(plan_path.read_bytes())
    input_refs = [identity(plan_path), identity(PACKET), identity(spec_path), identity(receipt_path), identity(matrix_proof)]
    for ref in (plan["execution"]["workload_ref"], plan["execution"]["economic_review_ref"], *spec["sources"].values()):
        actual = identity(Path(ref["path"]).resolve(strict=True))
        if (actual["sha256"], actual["bytes"]) != (ref["sha256"], ref["bytes"]):
            raise RuntimeError("frozen historical input changed")
        input_refs.append(actual)
    new_books = []
    for account in receipt["accounts"]:
        index = account["index"]
        if not 0 <= index < 18 or len(account["tables"]) != 8:
            raise RuntimeError("invalid persisted account inventory")
        directory = existing / "books" / f"account-{index:02}"
        for name, ref in account["tables"].items():
            if Path(name).name != name or not name.endswith(".parquet"):
                raise RuntimeError("invalid persisted table name")
            actual = identity(directory / name)
            if (actual["sha256"], actual["bytes"]) != (ref["sha256"], ref["bytes"]):
                raise RuntimeError("persisted account table changed")
            archived = identity(store.resolve(ref["sha256"]))
            if archived["sha256"] != ref["sha256"] or archived["bytes"] != ref["bytes"]:
                raise RuntimeError("persisted account CAS changed")
            new_books.append(actual)
        book = identity(directory / "book.json")
        if (book["sha256"], book["bytes"]) != (account["book"]["sha256"], account["book"]["bytes"]):
            raise RuntimeError("frozen diagnostic book changed")
        new_books.append(book)
    if len(new_books) != 162:
        raise RuntimeError("incomplete persisted matrix")
    prepared = time.perf_counter()
    run_id = uuid.uuid4().hex
    folder = root / "proofs" / f"trend62-verification-{run_id}"
    folder.mkdir(parents=True, exist_ok=False)
    envelope_path, trust_path, freeze_path = folder / "original-envelope.json", folder / "original-trust.json", folder / "freeze.json"
    write_json(envelope_path, job["attestation"])
    # Only the original public trust anchor and archive identity are included.
    trust = {k:settings[k] for k in ("environment","store_prefix","archive_root","key_id","public_key_hex","build_sha256")}
    write_json(trust_path, trust)
    freeze = {"schema":"qr-trend62-verifier-freeze-v1","run_id":run_id,"environment":"engineering",
        "snapshot":snapshot,"binary":binary,"compile_log":compile_log,"prior_compile_failures":failures,
        "extra_evidence":extra,"python_import":str(actual_import),
        "original_envelope":identity(envelope_path),"original_trust":identity(trust_path),
        "original_run_id":original["run_id"],"original_artifact":original["artifact"],
        "original_signed_accounts":original["accounts"],"original_reference_count":len(original_refs),
        "historical_inputs":input_refs,"new_book_files":new_books,
        "scope":"18 existing physical accounts; 21 logical roles; original signed source and advisory stress",
        "limitations":["signed historical signal parity, not an independently reimplemented signal",
                       "historical opening uses full-session bars", "not a new financial account or service signature",
                       "test-only queue stub always rejects; unused by the real signature verifier; original CAS catalog checked by fixture"],
        "python":sys.version,"python_executable":sys.executable,"platform":platform.platform(),
        "numpy":np.__version__,"pandas":pd.__version__,"pyarrow":pyarrow.__version__}
    write_json(freeze_path, freeze)
    archive(store,[snapshot,*sources,binary,compile_log,*failures,*extra,identity(envelope_path),identity(trust_path),
                   *input_refs,*new_books,identity(freeze_path)])
    frozen = time.perf_counter()
    env = dict(os.environ)
    env.update({"QR_TREND_VERIFY_PLAN":str(plan_path), "QR_TREND_VERIFY_PACKET":str(PACKET),
        "QR_TREND_VERIFY_BOOKS":str(existing / "books"), "QR_TREND_VERIFY_RECEIPT_SHA":identity(receipt_path)["sha256"],
        "QR_TREND_VERIFY_SETTINGS":str(trust_path), "QR_TREND_VERIFY_ENVELOPE":str(envelope_path),
        "QR_TREND_VERIFY_ENVELOPE_SHA":identity(envelope_path)["sha256"],
        "QR_TREND_VERIFY_RUN":original["run_id"], "QR_TREND_VERIFY_ADVERSARIAL":"1"})
    stdout, stderr = folder / "verification.stdout.log", folder / "verification.stderr.log"
    with stdout.open("xb") as out, stderr.open("xb") as err:
        proc = subprocess.run([binary["path"],"audit_frozen_matrix","--exact","--ignored","--nocapture"],
            cwd=WORKSPACE / "rust/backtest-service",env=env,stdout=out,stderr=err,
            creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),check=False)
    executed = time.perf_counter()
    reports = [json.loads(line) for line in stdout.read_text(encoding="utf8").splitlines() if line.startswith("{")]
    if proc.returncode or len(reports) != 2:
        archive(store,[identity(stdout),identity(stderr)])
        raise RuntimeError(f"verifier failed; retained logs in {folder}")
    result, adversarial = reports
    if (result["status"] != "passed" or len(result["accounts"]) != 18
            or result["evaluation_differences"] or result["evaluation"]["differences"]
            or adversarial["tampered_report"]["status"] != "failed"
            or any(v != "rejected" for v in adversarial["adversarial"].values())):
        archive(store,[identity(stdout),identity(stderr)])
        raise RuntimeError(f"verification comparison failed; retained logs in {folder}")
    report_path, tamper_path, proof_path = folder / "audit-report.json", folder / "tamper-report.json", folder / "proof.json"
    write_json(report_path,result)
    write_json(tamper_path,adversarial)
    proof = {"schema":"qr-trend62-verifier-proof-v1","status":"passed","run_id":run_id,
        "freeze":identity(freeze_path),"report":identity(report_path),"tamper_report":identity(tamper_path),
        "stdout":identity(stdout),"stderr":identity(stderr),"physical_accounts":18,"logical_accounts":21,
        "compared_cells":sum(sum(a["compared_cells"].values()) for a in result["accounts"]),
        "table_differences":sum(len(a["differences"]) for a in result["accounts"]),
        "evaluation_differences":len(result["evaluation_differences"]),
        "wall_seconds":{"input_and_signature":prepared-started,"freeze_archive_readback":frozen-prepared,
                        "read_only_verifier_and_adversarial":executed-frozen},
        "limitations":freeze["limitations"]}
    write_json(proof_path,proof)
    archive(store,[identity(stdout),identity(stderr),identity(report_path),identity(tamper_path),identity(proof_path)])
    print(json.dumps({"proof":identity(proof_path),"report":identity(report_path),"tamper":identity(tamper_path),
                      "freeze":identity(freeze_path),"wall_seconds_total":time.perf_counter()-started},ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot-manifest",required=True)
    parser.add_argument("--binary",required=True)
    parser.add_argument("--compile-log",required=True)
    parser.add_argument("--prior-compile-failure",action="append",default=[])
    parser.add_argument("--extra-evidence",action="append",default=[])
    main(parser.parse_args())
