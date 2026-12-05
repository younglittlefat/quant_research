"""Freeze, execute once and compare one signed-reference AER engineering book.

No account data from the old book is passed into Rust. There is no resume,
retry, signing or production write. The original signed result is reference
evidence and is not adopted as the current central research result here.
"""
from __future__ import annotations

from datetime import date, datetime
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time
import traceback
import uuid

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.jobs import MySQLJobs
from quant_research_backtest_service.protocol import PlanRegistry, verify_attestation

ROOT = Path(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")
SOURCE = Path(os.environ["QR_AER_FROZEN_ROOT"])
DLL = Path(os.environ["QR_AER_BLAS_LIBRARY"])
TABLES = ("daily_equity", "order_ledger", "holding_ledger", "corporate_action_ledger", "dividend_entitlements")
REFERENCE = os.environ.get("QR_AER_REFERENCE", "AER232")
REFERENCES = {
    "AER232": ("aer-reconstruction-02", "b6127b04957746dab2d999dcf69525ee",
               "f585d0f05e025ecef1a8ec712cf693fddf96a788bd2ff9603d90ce09bc4baa3e",
               "5ff1395d443783b8510f3c798cc16a1ed668aba411990285ba9281857be85402"),
    "AER235": ("aer-reconstruction-03", "3c0f1afcde9d4a09bf8c1d53f48cf7c3",
               "3e46a36b9b668faf3223f6eda369ecee428ad3d1586e5cc7087a18703f98b92d",
               "ab0d432a6682f39b213d9cd0b31aeac291b1afa20322d1532eabe2234c9308c4"),
}
RELEASE, RUN_ID, PLAN_SHA, ARTIFACT_SHA = REFERENCES[REFERENCE]


def ref(path):
    raw = Path(path).read_bytes()
    return {"path": str(path), "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}


def save(path, obj):
    with Path(path).open("x", encoding="utf8", newline="\n") as out:
        json.dump(obj, out, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        out.write("\n")


def archive(store, refs):
    store.archive_evidence([{"path": item["path"], "sha256": item["sha256"]} for item in refs], SOURCE)
    for item in refs:
        checked = ref(store.resolve(item["sha256"]))
        if checked["sha256"] != item["sha256"] or checked["bytes"] != item["bytes"]:
            raise ValueError("engineering CAS readback differs")


def old_receipt():
    release = Path(os.environ["LOCALAPPDATA"]) / "QuantResearch/BacktestEngineering/releases" / RELEASE
    settings = json.loads((release / "installation.json").read_bytes())
    store = CentralStore(prefix=settings["store_prefix"], archive_root=settings["archive_root"])
    job = MySQLJobs(store, "engineering").get(RUN_ID)
    plan = PlanRegistry([], plan_dir=release / "plans").get(job["trial_id"], job["definition_sha256"], "research")
    if job["state"] != "succeeded" or canonical_hash(plan) != PLAN_SHA or job["plan_sha256"] != PLAN_SHA:
        raise ValueError("signed AER plan differs")
    receipt = verify_attestation(job["attestation"], {settings["key_id"]: settings["public_key_hex"]},
        environment="engineering", run_id=RUN_ID, trial_id=plan["trial_id"], task_id=plan["task_id"],
        lane=plan["lane"], definition_sha256=plan["definition_sha256"], plan_revision=plan["plan_revision"],
        build_sha256=settings["build_sha256"], plan_sha256=PLAN_SHA, expected_accounts=plan["accounts"],
        resolve_many=store.resolve_many,
        resolve_expected=lambda sizes: store.resolve_many(sizes, expected_sizes=sizes, io_workers=4))
    if receipt["artifact_ref"]["sha256"] != ARTIFACT_SHA:
        raise ValueError("signed AER artifact differs")
    account, = [a for a in receipt["accounts"] if a["role"] == "candidate" and a["scenario"] == "normal"]
    return store, plan, receipt, account


def scalar(value):
    if value is None or value is pd.NA:
        return None
    if isinstance(value, (pd.Timestamp, datetime, date)):
        value = pd.Timestamp(value)
        if value.tz is not None or value != value.normalize():
            raise ValueError("non-midnight account date")
        return str(value.date())
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, (np.integer, int)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        value = float(value)
        return value if math.isfinite(value) else None
    if isinstance(value, str):
        return value
    if pd.isna(value):
        return None
    raise TypeError("unsupported reference cell " + type(value).__name__)


def equal(actual, expected, column):
    expected = scalar(expected)
    if column == "split_ratio" and actual is not None:
        actual = str(actual)
    if expected is None or actual is None:
        return expected is None and actual is None
    if isinstance(expected, float) and isinstance(actual, (float, int)) and not isinstance(actual, bool):
        return struct.pack(">d", float(actual)) == struct.pack(">d", expected)
    return type(actual) is type(expected) and actual == expected


def compare(actual, expected):
    differences = []
    count = 0
    if len(actual) != len(expected):
        differences.append({"issue": "row_count", "rust": len(actual), "reference": len(expected)})
    columns = list(expected.columns)
    for number, (observed, wanted) in enumerate(zip(actual, expected.itertuples(index=False, name=None))):
        extra = set(observed) - set(columns)
        if extra and len(differences) < 30:
            differences.append({"row": number, "issue": "extra_columns", "columns": sorted(extra)})
        for column, value in zip(columns, wanted):
            count += 1
            if not equal(observed.get(column), value, column):
                if len(differences) < 30:
                    differences.append({"row": number, "column": column, "rust": repr(observed.get(column)),
                                        "reference": repr(scalar(value))})
                else:
                    differences.append(None)
    return {"rows": len(expected), "cells": count, "differences": len(differences),
            "first_differences": [v for v in differences if v is not None]}


def main():
    start = time.monotonic()
    old_store, plan, receipt, account = old_receipt()
    engine = CentralStore(prefix="qr_bt_eng_rust_mig_", archive_root=ROOT)
    files = json.loads((SOURCE / "source-manifest.json").read_bytes())
    workspace = SOURCE / "rust/backtest-service"
    refs = []
    for name, digest in files.items():
        identity = ref(workspace / name)
        if identity["sha256"] != digest:
            raise ValueError("frozen Rust source changed")
        refs.append(identity)
    binary = Path(os.environ["QR_AER_ACCOUNT_BINARY"])
    library = ref(DLL)
    if library["sha256"] != "6547e9fb966e9773caee2755e91a8bf4d6f3a2f0eebf9646b0158f8675ea4ab5":
        raise ValueError("native BLAS changed")
    run = uuid.uuid4().hex
    folder = ROOT / "proofs" / ("aer-account-" + run)
    folder.mkdir(exist_ok=False)
    exe = folder / "aer_account_once.exe"
    shutil.copyfile(binary, exe)
    plan_path = Path(os.environ["QR_AER_ACCOUNT_PLAN"])
    if canonical_hash(json.loads(plan_path.read_bytes())) != PLAN_SHA:
        raise ValueError("AER plan file differs")
    source_refs = refs + [ref(exe), library, ref(plan_path), ref(Path(__file__).resolve())]
    archive(engine, source_refs)
    evidence = {Path(e["path"]).name: e for e in account["evidence"]}
    if any(name + ".parquet" not in evidence for name in TABLES):
        raise ValueError("signed AER account is missing a ledger")
    spec = {"schema":"qr-aer-account-freeze-v1", "environment":"engineering", "run_id":run,
        "plan":ref(plan_path), "binary":ref(exe), "library":library, "source_files":refs,
        "original_run_id":RUN_ID, "original_artifact_sha256":ARTIFACT_SHA,
        "original_account":account, "role":"candidate", "scenario":"normal", "cohort":"continuous",
        "scope":"one funded account; targets formed from pinned market, no old orders or ledgers supplied",
        "limitations":["engineering only", "not independently audited", "not signed", "Parquet schema not yet compared"]}
    spec_path = folder / "spec.json"
    save(spec_path, spec)
    archive(engine, [ref(spec_path)])
    freeze_at = time.monotonic()
    env = dict(os.environ)
    env.update(QR_AER_ACCOUNT_PLAN=str(plan_path), QR_AER_ACCOUNT_PLAN_FILE_SHA=ref(plan_path)["sha256"],
        QR_AER_ACCOUNT_ID=account["computation_id"], QR_AER_ACCOUNT_OUTPUT=str(folder / "book.json"))
    out_path, err_path = folder / "stdout.log", folder / "stderr.log"
    with out_path.open("xb") as out, err_path.open("xb") as err:
        proc = subprocess.run([str(exe), "replay_one_frozen_aer_account", "--ignored", "--exact", "--nocapture"],
            env=env, cwd=SOURCE, stdout=out, stderr=err, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    replay_at = time.monotonic()
    captured = [ref(out_path), ref(err_path)]
    if proc.returncode != 0:
        failure = folder / "failure.json"
        save(failure, {"stage":"account", "returncode":proc.returncode, "spec":ref(spec_path),
                       "stdout":ref(out_path), "stderr":ref(err_path), "seconds":replay_at-freeze_at})
        archive(engine, captured + [ref(failure)])
        print(json.dumps({"status":"failed", "run_id":run, "failure":ref(failure)}))
        return 1
    book_path = folder / "book.json"
    book = json.loads(book_path.read_bytes())
    captured.append(ref(book_path))
    comparisons = {}
    for name in TABLES:
        previous = evidence[name + ".parquet"]
        expected = pd.read_parquet(old_store.resolve(previous["sha256"]))
        comparisons[name] = compare(book[name], expected)
    compared_at = time.monotonic()
    passed = all(item["differences"] == 0 for item in comparisons.values())
    result = {"schema":"qr-aer-account-comparison-v1", "environment":"engineering", "run_id":run,
        "status":"passed_engineering" if passed else "different", "spec":ref(spec_path),
        "original_run_id":RUN_ID, "original_artifact_sha256":ARTIFACT_SHA, "book":ref(book_path),
        "comparisons":comparisons, "seconds":{"freeze":freeze_at-start,"native_process":replay_at-freeze_at,
            "comparison":compared_at-replay_at}, "limitations":spec["limitations"]}
    proof = folder / "proof.json"
    save(proof, result)
    archive(engine, captured + [ref(proof)])
    print(json.dumps({"status":result["status"], "run_id":run, "proof":ref(proof),
        "rows":{k:v["rows"] for k,v in comparisons.items()},
        "differences":{k:v["differences"] for k,v in comparisons.items()},
        "total_seconds":time.monotonic()-start}))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
