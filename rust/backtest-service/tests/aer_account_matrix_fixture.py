"""Freeze and compare one full AER232 engineering account matrix.

One already checked candidate account is reused; eleven accounts start from
cash independently. The script executes once and never resumes or signs work.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid

import pyarrow.parquet as pq

from aer_account_fixture import old_receipt, ref, archive
from trend_base_tables_fixture import compare
from quant_research.adapters.central import CentralStore
from quant_research.core.experiment import canonical_hash

ROOT = Path(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")
SNAPSHOT = Path(os.environ["QR_AER_MATRIX_BUILD_ROOT"])
PLAN_SHA = "f585d0f05e025ecef1a8ec712cf693fddf96a788bd2ff9603d90ce09bc4baa3e"
PRIOR_PROOF = ROOT / "proofs/aer-account-b0d2a2ccd70246c2adf4290963ccfc0e/proof.json"
PRIOR_TABLES = ROOT / "proofs/aer-real-tables-f0ffa29826ca44598b825f43291fa638/tables"
NAMES = ("daily_equity", "order_ledger", "holding_ledger", "corporate_action_ledger",
         "dividend_entitlements", "frozen_targets", "formation_receipt")


def save(path, value):
    with Path(path).open("x", encoding="utf8", newline="\n") as out:
        json.dump(value, out, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        out.write("\n")


def main():
    started = time.monotonic()
    old, plan, signed, _ = old_receipt()
    accounts = signed["accounts"]
    expected = {(r,s) for r in ("candidate","deployed","fixed_dividend","matched") for s in ("normal","cost","delay")}
    if {(a["role"],a["scenario"]) for a in accounts} != expected or len({a["computation_id"] for a in accounts}) != 12:
        raise ValueError("original matrix differs")
    engine = CentralStore(prefix="qr_bt_eng_rust_mig_", archive_root=ROOT)
    old_proof = ref(PRIOR_PROOF)
    if old_proof["sha256"] != "a52a1c1e26fb8f58b9c15a44567a7e66bd87014290fdee93d5dedb5b0e9efe8d":
        raise ValueError("previous account proof differs")
    previous = json.loads(PRIOR_PROOF.read_bytes())
    if previous["status"] != "passed_engineering" or previous["original_run_id"] != signed["run_id"]:
        raise ValueError("previous account is not verified")
    previous_book = previous["book"]
    if ref(Path(previous_book["path"])) != previous_book:
        raise ValueError("previous book bytes differ")
    table_receipt = ref(PRIOR_TABLES / "receipt.json")
    if table_receipt["sha256"] != "05ddf4fae1b97c656c705ec43c36f9f3e4f41de869e55a909427e4df563e5aa0":
        raise ValueError("previous table receipt differs")
    table_data = json.loads((PRIOR_TABLES / "receipt.json").read_bytes())["tables"]
    prior_tables = {}
    for name in NAMES[:5]:
        item = ref(PRIOR_TABLES / (name + ".parquet"))
        if (item["sha256"],item["bytes"]) != (table_data[name]["sha256"],table_data[name]["bytes"]):
            raise ValueError("previous account table differs")
        prior_tables[name] = item
    for item in [old_proof, previous_book, table_receipt, *prior_tables.values()]:
        checked = ref(engine.resolve(item["sha256"]))
        if checked["sha256"] != item["sha256"] or checked["bytes"] != item["bytes"]:
            raise ValueError("previous engineering evidence is not archived")
    files = json.loads((SNAPSHOT / "source-manifest.json").read_bytes())
    workspace = SNAPSHOT / "rust/backtest-service"
    sources = []
    for name,digest in files.items():
        item = ref(workspace / name)
        if item["sha256"] != digest:
            raise ValueError("frozen Rust source changed")
        sources.append(item)
    run = uuid.uuid4().hex
    folder = ROOT / "proofs" / ("aer232-matrix-" + run)
    folder.mkdir(exist_ok=False)
    binary = folder / "aer_account_matrix_run.exe"
    shutil.copyfile(os.environ["QR_AER_MATRIX_BINARY"], binary)
    library = ref(Path(os.environ["QR_AER_BLAS_LIBRARY"]))
    if library["sha256"] != "6547e9fb966e9773caee2755e91a8bf4d6f3a2f0eebf9646b0158f8675ea4ab5":
        raise ValueError("OpenBLAS differs")
    plan_path = Path(os.environ["QR_AER_ACCOUNT_PLAN"])
    if canonical_hash(json.loads(plan_path.read_bytes())) != PLAN_SHA:
        raise ValueError("plan file differs")
    archive(engine, sources + [ref(binary), library, ref(plan_path), ref(Path(__file__).resolve())])
    spec = {"schema":"qr-aer232-matrix-freeze-v1", "environment":"engineering", "run_id":run,
        "plan":ref(plan_path), "binary":ref(binary), "library":library, "sources":sources,
        "original_run_id":signed["run_id"], "original_artifact_sha256":signed["artifact_ref"]["sha256"],
        "accounts":accounts, "prior":{"proof":old_proof,"book":previous_book,"table_receipt":table_receipt,"tables":prior_tables},
        "scope":"11 independent funded books plus one verified candidate/normal reuse; no old decisions or orders used",
        "limitations":["one strategy, not 12 strategies", "no independent signal reimplementation", "no capacity or stress evaluation", "not signed"]}
    spec_path = folder / "spec.json"
    save(spec_path,spec)
    archive(engine,[ref(spec_path)])
    freeze_at = time.monotonic()
    output = folder / "books"
    output.mkdir()
    env = dict(os.environ)
    env.update(QR_AER_MATRIX_SPEC=str(spec_path), QR_AER_MATRIX_SPEC_SHA=ref(spec_path)["sha256"], QR_AER_MATRIX_OUTPUT=str(output))
    stdout, stderr = folder / "stdout.log", folder / "stderr.log"
    with stdout.open("xb") as out, stderr.open("xb") as err:
        proc = subprocess.run([str(binary),"run_aer232_account_matrix","--ignored","--exact","--nocapture"],
            env=env, cwd=SNAPSHOT, stdout=out, stderr=err, creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    executed = time.monotonic()
    if proc.returncode:
        failure = folder / "failure.json"
        save(failure,{"schema":"qr-aer232-matrix-failure-v1","stage":"matrix","returncode":proc.returncode,
            "spec":ref(spec_path),"stdout":ref(stdout),"stderr":ref(stderr),"seconds":executed-freeze_at})
        archive(engine,[ref(p) for p in folder.rglob("*") if p.is_file()])
        print(json.dumps({"status":"failed","run_id":run,"failure":ref(failure)}))
        return 1
    actual = json.loads((output / "receipt.json").read_bytes())
    if (actual["status"] != "formed_and_ledger_audited" or actual["new_accounts"] != 11
            or actual["reused_verified_accounts"] != 1 or len(actual["accounts"]) != 12):
        raise ValueError("native matrix receipt differs")
    by_name = {(a["role"],a["scenario"]):a for a in accounts}
    comparisons = {}
    for item in actual["accounts"]:
        key = (item["role"],item["scenario"])
        original = by_name[key]
        if item["computation_id"] != original["computation_id"] or item["ledger_audit"]["status"] != "passed":
            raise ValueError("account identity or audit differs")
        prior = {Path(e["path"]).name:e for e in original["evidence"]}
        directory = output / f"account-{item['index']:02}"
        if ref(directory / "book.json")["sha256"] != item["book"]["sha256"]:
            raise ValueError("account bytes differ from native receipt")
        rows = {}
        for name in NAMES:
            actual_path = directory / (name + ".parquet")
            identity = ref(actual_path)
            if (identity["sha256"],identity["bytes"]) != (item["tables"][name]["sha256"],item["tables"][name]["bytes"]):
                raise ValueError("table bytes differ from native receipt")
            original_path = old.resolve(prior[name + ".parquet"]["sha256"])
            result = compare(actual_path,original_path)
            a, e = pq.ParquetFile(actual_path).schema, pq.ParquetFile(original_path).schema
            desc = lambda s:[(s.column(i).name,s.column(i).physical_type,str(s.column(i).logical_type),s.column(i).max_definition_level)
                            for i in range(len(s))]
            if desc(a) != desc(e):
                result["mismatches"].append({"field":"parquet_physical_schema","actual":str(desc(a)),"expected":str(desc(e))})
            rows[name] = result
        comparisons["/".join(key)] = rows
    compared = time.monotonic()
    passed = len(comparisons)==12 and all(not table["mismatches"] for account in comparisons.values() for table in account.values())
    report = folder / "comparison.json"
    save(report,{"schema":"qr-aer232-matrix-comparison-v1","status":"passed" if passed else "different", "accounts":comparisons})
    proof = folder / "proof.json"
    save(proof,{"schema":"qr-aer232-matrix-proof-v1","environment":"engineering","run_id":run,
        "status":"passed_engineering" if passed else "different", "spec":ref(spec_path),"receipt":ref(output / "receipt.json"),
        "comparison":ref(report),"original_run_id":signed["run_id"],"original_artifact_sha256":signed["artifact_ref"]["sha256"],
        "new_accounts":11,"reused_verified_accounts":1,"limitations":spec["limitations"],
        "seconds":{"freeze":freeze_at-started,"native_process":executed-freeze_at,"compare":compared-executed}})
    archive(engine,[ref(p) for p in folder.rglob("*") if p.is_file()])
    print(json.dumps({"status":"passed_engineering" if passed else "different","run_id":run,"proof":ref(proof),
        "accounts":len(comparisons),"tables":sum(len(v) for v in comparisons.values()),
        "mismatches":sum(len(t["mismatches"]) for v in comparisons.values() for t in v.values()),
        "cells":sum(t["cells_checked"] for v in comparisons.values() for t in v.values()),
        "total_seconds":time.monotonic()-started}))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
