"""Freeze and compare one TREND62 native engineering account per invocation.

`freeze` verifies the original signed role matrices, freezes source and code
identities and creates a Rust input containing no prior orders or targets.
`run` executes one account into the isolated engineering archive and records
the exact available table comparisons. A Root reservation is required before
each `run`; this fixture does not control the production owner or queue.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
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
from trend_signal_csv_fixture import (
    ENGINEERING, PRODUCTION, PREFIX, WORKSPACE, PACKET, EXPECTED_PACKET, identity, write_json,
)

REFERENCES = {
    "continuous": ("b0ed9f7502be40fe8e68359e4abedb6f", "030138ee31c9c35bf0e6676f55f64f27407e8ecf19ab9c58ea06a866f61624f1"),
    "cash_start_2020": ("3c714631c89b4c9db920311dcaa09261", "2334c41daa0e8701319e6943c1d522113b35c7023c421f988ddae076164bb055"),
}
SCENARIOS = {"normal": (1, 5.0), "cost": (1, 10.0), "delay": (2, 5.0)}
ROLES = ("candidate", "control:cash", "control:direct_parent", "control:simple_transfer", "control:state_parent", "deployed")
OLD_RELEASE = Path(os.environ["LOCALAPPDATA"]) / "QuantResearch/BacktestEngineering/releases/live-cost-historical-originals-20261204-a46dcd1"


def engineering_store() -> CentralStore:
    root = ENGINEERING.resolve(strict=True)
    prod = PRODUCTION.resolve(strict=True)
    if root == prod or not root.is_relative_to(prod / "quant_research" / "tests"):
        raise RuntimeError("engineering archive root is not isolated")
    if (root / "quant_research" / "objects" / "sha256").resolve() == (prod / "quant_research" / "objects" / "sha256").resolve():
        raise RuntimeError("engineering objects overlap production")
    store = CentralStore(prefix=PREFIX, archive_root=root)
    with store.connection() as con, con.cursor() as cur:
        cur.execute("SHOW COLUMNS FROM qr_bt_eng_rust_mig_object")
        if [row[0] for row in cur.fetchall()] != ["sha256", "byte_size", "uri"]:
            raise RuntimeError("engineering object catalog schema differs")
    return store


def archive(store: CentralStore, refs: list[dict]) -> None:
    store.archive_evidence([{"path": item["path"], "sha256": item["sha256"]} for item in refs], WORKSPACE)
    for ref in refs:
        if identity(store.resolve(ref["sha256"]))["bytes"] != ref["bytes"]:
            raise RuntimeError("engineering CAS byte count differs")


def verify_originals():
    settings = json.loads((OLD_RELEASE / "installation.json").read_bytes())
    old_store = CentralStore(prefix=settings["store_prefix"], archive_root=settings["archive_root"])
    jobs = MySQLJobs(old_store, "engineering")
    registry = PlanRegistry([], plan_dir=OLD_RELEASE / "plans")
    signed = {}
    for cohort, (run_id, expected_sha) in REFERENCES.items():
        job = jobs.get(run_id)
        if job["state"] != "succeeded":
            raise RuntimeError("original reference is not succeeded")
        plan = registry.get(job["trial_id"], job["definition_sha256"], "research")
        if canonical_hash(plan) != job["plan_sha256"]:
            raise RuntimeError("original plan hash differs")
        receipt = verify_attestation(job["attestation"], {settings["key_id"]: settings["public_key_hex"]},
            environment="engineering", run_id=run_id, trial_id=plan["trial_id"], task_id=plan["task_id"],
            lane=plan["lane"], definition_sha256=plan["definition_sha256"], plan_revision=plan["plan_revision"],
            build_sha256=settings["build_sha256"], plan_sha256=job["plan_sha256"], expected_accounts=plan["accounts"],
            resolve_many=old_store.resolve_many,
            resolve_expected=lambda sizes: old_store.resolve_many(sizes, expected_sizes=sizes, io_workers=4))
        if receipt["artifact_ref"]["sha256"] != expected_sha or len(receipt["accounts"]) != 21:
            raise RuntimeError("signed original role matrix or artifact differs")
        for scenario in SCENARIOS:
            aliases = [a for a in receipt["accounts"] if a["role"] in ("deployed", "base:candidate")
                       and a["scenario"] == scenario]
            if len(aliases) != 2 or aliases[0]["computation_id"] != aliases[1]["computation_id"]:
                raise RuntimeError("deployed Base alias differs")
        signed[cohort] = {"run_id": run_id, "artifact": receipt["artifact_ref"],
                          "trial_id": job["trial_id"], "plan_sha256": job["plan_sha256"],
                          "build_sha256": settings["build_sha256"], "accounts": receipt["accounts"]}
    return old_store, signed


def build_info(store, manifest_path):
    path = Path(manifest_path).resolve(strict=True)
    if not path.is_relative_to(ENGINEERING.resolve(strict=True)):
        raise RuntimeError("build manifest outside engineering root")
    ref = identity(path)
    if identity(store.resolve(ref["sha256"]))["bytes"] != ref["bytes"]:
        raise RuntimeError("build manifest CAS differs")
    build = json.loads(path.read_bytes())
    if build.get("schema") != "qr-trend62-native-replay-build-v1" or build.get("environment") != "engineering":
        raise RuntimeError("unsupported native replay build")
    exe = Path(build["executable"]["path"]).resolve(strict=True)
    if not exe.is_relative_to(ENGINEERING.resolve(strict=True)):
        raise RuntimeError("replay executable outside engineering root")
    exe_ref = identity(exe)
    if exe_ref["sha256"] != build["executable"]["sha256"] or exe_ref["bytes"] != build["executable"]["bytes"]:
        raise RuntimeError("replay binary differs from frozen build")
    if identity(store.resolve(exe_ref["sha256"]))["bytes"] != exe_ref["bytes"]:
        raise RuntimeError("replay binary CAS differs")
    expected_files = {str(path.relative_to(WORKSPACE)).replace("\\", "/")
                      for path in (WORKSPACE / "rust/backtest-service/src").glob("*.rs")}
    expected_files.update(("rust/backtest-service/Cargo.toml", "rust/backtest-service/Cargo.lock"))
    if set(build["files"]) != expected_files:
        raise RuntimeError("native replay build source inventory differs")
    for name, wanted in build["files"].items():
        ref_file = identity(WORKSPACE / name)
        if ref_file["sha256"] != wanted or identity(store.resolve(wanted))["bytes"] != ref_file["bytes"]:
            raise RuntimeError(f"native replay build source changed: {name}")
    return build, ref, exe, exe_ref


def freeze(args):
    start = time.perf_counter()
    store = engineering_store()
    build, build_ref, exe, exe_ref = build_info(store, args.build_manifest)
    build_done = time.perf_counter()
    old_store, signed = verify_originals()
    reference_done = time.perf_counter()
    packet_ref = identity(PACKET)
    if packet_ref["sha256"] != EXPECTED_PACKET or packet_ref["bytes"] != 1354365:
        raise RuntimeError("frozen source packet differs")
    packet = json.loads(PACKET.read_bytes())
    cohort = packet["cohorts"][args.cohort]
    sources = {}
    for name in ("quotes", "events", "runtime"):
        declared = cohort["references"][name]
        ref = identity(Path(declared["path"]))
        if ref["sha256"] != declared["sha256"] or ref["bytes"] != declared["bytes"]:
            raise RuntimeError(f"frozen {name} changed")
        sources[name] = ref
    match = [a for a in signed[args.cohort]["accounts"] if a["role"] == args.role and a["scenario"] == args.scenario]
    if len(match) != 1:
        raise RuntimeError("signed requested account is missing or ambiguous")
    for ref in match[0]["evidence"]:
        obj = identity(old_store.resolve(ref["sha256"]))
        if obj["bytes"] != ref["bytes"]:
            raise RuntimeError("signed expected account reference size differs")
    source_done = time.perf_counter()
    run_id = uuid.uuid4().hex
    folder = ENGINEERING.resolve(strict=True) / "proofs" / f"trend62-account-{run_id}"
    folder.mkdir(parents=True, exist_ok=False)
    spec_path, input_path, manifest_path = folder / "spec.json", folder / "input.json", folder / "attempt.json"
    spec = {"schema": "qr-trend62-native-account-freeze-v1", "run_id": run_id, "environment": "engineering",
            "originals": signed, "chosen_cohort": args.cohort, "chosen_scenario": args.scenario,
            "chosen_role": args.role, "original_account": match[0], "source_packet": packet_ref,
            "sources": sources, "build_manifest": build_ref, "binary": exe_ref,
            "initial_cash": 100000.0, "start": cohort["window"]["start"], "end": cohort["window"]["end"],
            "comparison": ["daily_account", "daily_equity", "execution_contract", "fills", "positions",
                           "corporate_actions", "targets", "complete decisions",
                           "portfolio snapshot subset", "order subset"],
            "unimplemented": ["full parquet dtype and empty-table schema", "independent audit", "evaluation",
                              "signing", "service admission", "central current result_ref binding"],
            "reference_adoption": "original-cost signed engineering reference; central current result_ref not yet verified",
            "comparison_rule": "all represented numeric values by f64 bits, same row order and exact other values",
            "stop_rule": "retain errors or differences; no production write and no success claim",
            "measurement": {"wall_boundary": "Rust CLI process launch through exit; verification and archive are separate",
                            "concurrency": 1, "process_tree_rss_budget_bytes": 8589934592,
                            "cache_state": "new Rust process; OS and NAS caches not reset",
                            "resource_scope": "launched Rust process; no child worker expected"},
            "limitations": cohort["limitations"], "python": sys.version, "python_executable": sys.executable,
            "platform": platform.platform()}
    write_json(spec_path, spec)
    archive(store, [identity(spec_path), packet_ref, *sources.values(), identity(Path(__file__).resolve())])
    spec_archived = time.perf_counter()
    delay, slippage = SCENARIOS[args.scenario]
    input_value = {"schema": "qr-trend-v2-native-engineering-v1", "initial_cash": 100000.0,
                   "delay": delay, "slippage_bps": slippage,
                   "native_source": {"quotes_path": sources["quotes"]["path"], "events_path": sources["events"]["path"],
                                     "runtime_path": sources["runtime"]["path"], "cohort": args.cohort,
                                     "scenario": args.scenario, "role": "base" if args.role == "deployed" else args.role}}
    write_json(input_path, input_value)
    input_ref = identity(input_path)
    archive(store, [input_ref])
    input_archived = time.perf_counter()
    manifest = {"schema": "qr-trend62-native-account-attempt-v1", "run_id": run_id,
                "spec": identity(spec_path), "input": input_ref, "binary": exe_ref, "build": build_ref}
    write_json(manifest_path, manifest)
    archive(store, [identity(manifest_path)])
    attempt_archived = time.perf_counter()
    freeze_timing = folder / "freeze-timing.json"
    write_json(freeze_timing, {"schema": "qr-trend62-account-freeze-timing-v1", "run_id": run_id,
        "seconds": {"build_and_store_validation": build_done-start,
                    "signed_reference_verification": reference_done-build_done,
                    "source_and_account_reference_validation": source_done-reference_done,
                    "spec_write_archive_readback": spec_archived-source_done,
                    "input_write_archive_readback": input_archived-spec_archived,
                    "attempt_write_archive_readback": attempt_archived-input_archived,
                    "through_attempt_archive": attempt_archived-start}})
    archive(store, [identity(freeze_timing)])
    freeze_done = time.perf_counter()
    print(json.dumps({"status": "frozen_not_run", "run_id": run_id, "attempt": identity(manifest_path),
                      "spec": identity(spec_path), "input": input_ref, "binary": exe_ref,
                      "freeze_timing": identity(freeze_timing), "freeze_wall_seconds": freeze_done-start,
                      "timing_write_archive_readback_seconds": freeze_done-attempt_archived}, ensure_ascii=False))
    return 0


def same_scalar(actual, expected) -> bool:
    if pd.isna(expected):
        return actual is None
    if isinstance(expected, (bool, np.bool_)):
        return type(actual) is bool and actual == bool(expected)
    if isinstance(expected, (int, np.integer)):
        return type(actual) is int and actual == int(expected)
    if isinstance(expected, (float, np.floating)):
        return type(actual) in (int, float) and struct.pack("<d", float(actual)) == struct.pack("<d", float(expected))
    if isinstance(expected, pd.Timestamp):
        return expected.tzinfo is None and expected == expected.normalize() and actual == expected.strftime("%Y-%m-%d")
    return actual == expected


def compare_table(actual, expected) -> dict:
    result = {"actual_rows": len(actual), "expected_rows": len(expected), "mismatches": 0, "first": []}
    if len(actual) != len(expected):
        result["mismatches"] += 1
        result["first"].append({"field": "row_count", "actual": len(actual), "expected": len(expected)})
    for i, (observed, row) in enumerate(zip(actual, expected.itertuples(index=False, name=None))):
        if set(observed) != set(expected.columns):
            result["mismatches"] += 1
            if len(result["first"]) < 20:
                result["first"].append({"row": i, "field": "columns", "actual": sorted(observed),
                                        "expected": list(expected.columns)})
            continue
        for name, wanted in zip(expected.columns, row, strict=True):
            if not same_scalar(observed[name], wanted):
                result["mismatches"] += 1
                if len(result["first"]) < 20:
                    result["first"].append({"row": i, "field": name, "actual": observed[name],
                                            "expected": None if pd.isna(wanted) else str(wanted)})
    return result


def compare_snapshots(actual, expected) -> dict:
    result = {"actual_rows": len(actual), "expected_rows": len(expected), "mismatches": 0, "first": []}
    def fail(index, field):
        result["mismatches"] += 1
        if len(result["first"]) < 20:
            result["first"].append({"row": index, "field": field})
    if len(actual) != len(expected):
        fail(-1, "row_count")
    for i, (observed, old) in enumerate(zip(actual, expected.itertuples(index=False))):
        snap = json.loads(old.portfolio_json)
        if observed["formation_date"] != old.formation_date or observed["execution_in_window"] != old.execution_in_window:
            fail(i, "date_or_execution_window")
        for key in ("cash", "total_value"):
            if not same_scalar(observed[key], snap[key]):
                fail(i, key)
        holdings = {h["symbol"]: h for h in observed["holdings"]}
        if set(holdings) != set(snap["holdings"]):
            fail(i, "holding_symbols")
        for symbol in set(holdings) & set(snap["holdings"]):
            for key in ("shares", "cost_basis", "entry_date"):
                if not same_scalar(holdings[symbol][key], snap["holdings"][symbol][key]):
                    fail(i, f"holding.{symbol}.{key}")
        if observed["result"]["decision_mode"] == "stateful_native":
            old_orders = json.loads(old.result_json)["orders"]
            new_orders = observed["result"]["orders"]
            if len(new_orders) != len(old_orders):
                fail(i, "order_count")
            for new, previous in zip(new_orders, old_orders):
                for key in ("symbol", "action", "shares", "reason", "current_price", "signal_strength", "momentum_score", "target_weight"):
                    if not same_scalar(new[key], previous[key]):
                        fail(i, f"order.{key}")
    return result


def wait_measured(proc):
    """Observe only the launched process; this is not a process guard."""
    usage = {"cpu_seconds": None, "peak_working_set_bytes": None, "peak_commit_bytes": None,
             "samples": 0, "observation_error": None}
    if os.name != "nt":
        usage["observation_error"] = "Windows process counters unavailable"
        return proc.wait(), usage
    try:
        import ctypes
        from ctypes import wintypes

        class Memory(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
                        ("PrivateUsage", ctypes.c_size_t)]

        handle = wintypes.HANDLE(proc._handle)
        while True:
            mem = Memory()
            mem.cb = ctypes.sizeof(mem)
            if ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(mem), mem.cb):
                usage["peak_working_set_bytes"] = int(mem.PeakWorkingSetSize)
                usage["peak_commit_bytes"] = int(mem.PeakPagefileUsage)
                usage["samples"] += 1
            creation, exit_time, kernel, user = (wintypes.FILETIME() for _ in range(4))
            if ctypes.windll.kernel32.GetProcessTimes(handle, ctypes.byref(creation), ctypes.byref(exit_time),
                                                      ctypes.byref(kernel), ctypes.byref(user)):
                ticks = lambda value: (value.dwHighDateTime << 32) | value.dwLowDateTime
                usage["cpu_seconds"] = (ticks(kernel) + ticks(user)) / 10_000_000.0
            status = proc.poll()
            if status is not None:
                return status, usage
            time.sleep(0.25)
    except Exception as exc:
        usage["observation_error"] = repr(exc)
        return proc.wait(), usage


def run(args):
    run_start = time.perf_counter()
    store = engineering_store()
    attempt_path = Path(args.attempt).resolve(strict=True)
    if not attempt_path.is_relative_to(ENGINEERING.resolve(strict=True)):
        raise RuntimeError("attempt outside engineering root")
    attempt_ref = identity(attempt_path)
    if attempt_ref["sha256"] != args.attempt_sha256:
        raise RuntimeError("attempt SHA differs")
    if identity(store.resolve(attempt_ref["sha256"]))["bytes"] != attempt_ref["bytes"]:
        raise RuntimeError("attempt CAS readback differs")
    attempt = json.loads(attempt_path.read_bytes())
    spec_path = store.resolve(attempt["spec"]["sha256"])
    input_path = store.resolve(attempt["input"]["sha256"])
    binary_path = Path(attempt["binary"]["path"])
    if identity(binary_path)["sha256"] != attempt["binary"]["sha256"]:
        raise RuntimeError("replay executable changed after freeze")
    if identity(store.resolve(attempt["binary"]["sha256"]))["bytes"] != attempt["binary"]["bytes"]:
        raise RuntimeError("replay executable CAS differs")
    spec = json.loads(spec_path.read_bytes())
    input_check_done = time.perf_counter()
    old_store, current = verify_originals()
    if current != spec["originals"]:
        raise RuntimeError("signed reference changed after freeze")
    verification_done = time.perf_counter()
    folder = attempt_path.parent
    output, stderr, comp, proof = (folder / name for name in ("output.json", "stderr.log", "comparison.json", "proof.json"))
    started = time.perf_counter()
    try:
        with output.open("xb") as out, stderr.open("xb") as err:
            proc = subprocess.Popen([str(binary_path), "replay-trend", str(input_path), attempt["input"]["sha256"]],
                cwd=WORKSPACE, stdout=out, stderr=err, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            returncode, usage = wait_measured(proc)
        elapsed = time.perf_counter() - started
        comparisons = {}
        if returncode == 0:
            actual = json.loads(output.read_bytes())
            refs = {Path(ref["path"]).name: ref for ref in spec["original_account"]["evidence"]}
            for name, key in (("daily_account", "daily_account"), ("daily_equity", "daily_equity"),
                              ("execution_contract", "execution_contract"), ("fills", "fills"),
                              ("positions", "positions"), ("corporate_actions", "corporate_actions"),
                              ("targets", "native_targets")):
                original = pd.read_parquet(old_store.resolve(refs[name + ".parquet"]["sha256"]))
                comparisons[name] = compare_table(actual[key], original)
            original_decisions = pd.read_parquet(old_store.resolve(refs["decisions.parquet"]["sha256"]))
            comparisons["portfolio_and_order_subset"] = compare_snapshots(actual["native_decisions"], original_decisions)
            comparisons["complete_decisions"] = compare_table(actual["decisions"], original_decisions)
        compared = time.perf_counter()
        write_json(comp, {"schema": "qr-trend62-native-account-comparison-v1", "returncode": returncode,
                          "tables": comparisons, "unimplemented": spec["unimplemented"]})
        differences = sum(item["mismatches"] for item in comparisons.values())
        status = "partial_equal" if returncode == 0 and differences == 0 else "failed"
        summary = {"schema": "qr-trend62-native-account-proof-v1", "run_id": attempt["run_id"],
                   "status": status, "environment": "engineering", "attempt": attempt_ref,
                   "signed_reference": spec["originals"][spec["chosen_cohort"]]["artifact"],
                   "role": spec["chosen_role"], "scenario": spec["chosen_scenario"], "cohort": spec["chosen_cohort"],
                   "output": identity(output), "stderr": identity(stderr), "comparison": identity(comp),
                   "returncode": returncode, "differences": differences, "replay_wall_seconds": elapsed,
                   "process_resources": usage,
                   "stage_seconds": {"store_and_frozen_input_validation": input_check_done-run_start,
                                     "signed_reference_reverification": verification_done-input_check_done,
                                     "financial_replay": elapsed,
                                     "comparison": compared-(started+elapsed)},
                   "limitations": spec["limitations"], "unimplemented": spec["unimplemented"]}
        write_json(proof, summary)
        archive(store, [identity(output), identity(stderr), identity(comp), identity(proof)])
        archive_done = time.perf_counter()
        timing = folder / "run-timing.json"
        write_json(timing, {"schema": "qr-trend62-account-run-timing-v1", "run_id": attempt["run_id"],
            "seconds": {**summary["stage_seconds"],
                        "comparison_proof_write_archive_readback": archive_done-compared,
                        "through_proof_archive": archive_done-run_start}})
        archive(store, [identity(timing)])
        run_done = time.perf_counter()
        print(json.dumps({"run_id": attempt["run_id"], "status": status, "returncode": returncode,
                          "differences": differences, "comparison": identity(comp), "proof": identity(proof),
                          "timing": identity(timing), "run_wall_seconds": run_done-run_start,
                          "timing_write_archive_readback_seconds": run_done-archive_done,
                          "archive_readback": True}, ensure_ascii=False))
        return 0 if status == "partial_equal" else 1
    except Exception:
        if not proof.exists():
            failure = folder / "exception.log"
            failure.write_text(traceback.format_exc(), encoding="utf-8")
            archive(store, [identity(failure)])
        raise


def audit(args):
    """Audit a completed frozen account without rerunning any financial path."""
    started = time.perf_counter()
    store = engineering_store()
    root = ENGINEERING.resolve(strict=True)
    proof_path = Path(args.proof).resolve(strict=True)
    build_path = Path(args.audit_build_manifest).resolve(strict=True)
    if not proof_path.is_relative_to(root) or not build_path.is_relative_to(root):
        raise RuntimeError("audit proof or build manifest is outside engineering root")
    proof_ref, build_ref = identity(proof_path), identity(build_path)
    if proof_ref["sha256"] != args.proof_sha256:
        raise RuntimeError("account proof SHA differs")
    for ref in (proof_ref, build_ref):
        if identity(store.resolve(ref["sha256"]))["bytes"] != ref["bytes"]:
            raise RuntimeError("audit prerequisite CAS bytes differ")
    account_proof = json.loads(proof_path.read_bytes())
    if account_proof.get("schema") != "qr-trend62-native-account-proof-v1":
        raise RuntimeError("unknown account proof")
    attempt = json.loads(store.resolve(account_proof["attempt"]["sha256"]).read_bytes())
    spec = json.loads(store.resolve(attempt["spec"]["sha256"]).read_bytes())
    if (attempt["run_id"] != account_proof["run_id"] or spec["run_id"] != attempt["run_id"]
            or account_proof["returncode"] != 0):
        raise RuntimeError("account proof and frozen attempt differ")
    output_ref = account_proof["output"]
    account_path = store.resolve(output_ref["sha256"])
    if identity(account_path)["bytes"] != output_ref["bytes"]:
        raise RuntimeError("account output CAS bytes differ")
    build = json.loads(build_path.read_bytes())
    if build.get("schema") != "qr-trend62-native-audit-build-v1" or build.get("environment") != "engineering":
        raise RuntimeError("unsupported audit executable build")
    binary = Path(build["executable"]["path"]).resolve(strict=True)
    if not binary.is_relative_to(root):
        raise RuntimeError("audit executable outside engineering root")
    binary_ref = identity(binary)
    if (binary_ref["sha256"] != build["executable"]["sha256"]
            or binary_ref["bytes"] != build["executable"]["bytes"]
            or identity(store.resolve(binary_ref["sha256"]))["bytes"] != binary_ref["bytes"]):
        raise RuntimeError("audit executable identity or CAS bytes differ")
    expected_files = {str(path.relative_to(WORKSPACE)).replace("\\", "/")
                      for path in (WORKSPACE / "rust/backtest-service/src").glob("*.rs")}
    expected_files.update(("rust/backtest-service/Cargo.toml", "rust/backtest-service/Cargo.lock",
                           "rust/backtest-service/tests/trend_base_audit_check.rs"))
    if set(build["files"]) != expected_files:
        raise RuntimeError("audit build source inventory differs")
    for name, digest in build["files"].items():
        source_ref = identity(WORKSPACE / name)
        if source_ref["sha256"] != digest or identity(store.resolve(digest))["bytes"] != source_ref["bytes"]:
            raise RuntimeError(f"audit build source changed: {name}")
    old_store, originals = verify_originals()
    if originals != spec["originals"]:
        raise RuntimeError("signed references differ from frozen account")
    for source in spec["sources"].values():
        present = identity(Path(source["path"]))
        if present["sha256"] != source["sha256"] or present["bytes"] != source["bytes"]:
            raise RuntimeError("frozen audit source differs")
    verified = time.perf_counter()
    audit_id = uuid.uuid4().hex
    folder = proof_path.parent / f"independent-audit-{audit_id}"
    folder.mkdir(exist_ok=False)
    frozen, output, stdout, stderr, result, timing = (folder / name for name in
        ("spec.json", "audit.json", "stdout.log", "stderr.log", "proof.json", "timing.json"))
    write_json(frozen, {"schema":"qr-trend62-native-account-audit-freeze-v1", "run_id":audit_id,
        "environment":"engineering", "account_proof":proof_ref, "account_output":output_ref,
        "account_attempt":account_proof["attempt"], "account_spec":attempt["spec"], "sources":spec["sources"],
        "binary":binary_ref, "build_manifest":build_ref, "cohort":spec["chosen_cohort"],
        "scenario":spec["chosen_scenario"], "python":sys.version, "python_executable":sys.executable,
        "scope":"independent account reconciliation; no signal recomputation, signing or service admission",
        "stop_rule":"record and retain every audit failure; never repair a financial result"})
    archive(store, [identity(frozen), identity(Path(__file__).resolve())])
    freeze_done = time.perf_counter()
    environment = dict(os.environ)
    environment.update({"QR_TREND_AUDIT_INPUT":str(account_path), "QR_TREND_AUDIT_INPUT_SHA":output_ref["sha256"],
        "QR_TREND_AUDIT_OUTPUT":str(output), "QR_TREND_AUDIT_QUOTES":spec["sources"]["quotes"]["path"],
        "QR_TREND_AUDIT_EVENTS":spec["sources"]["events"]["path"],
        "QR_TREND_AUDIT_RUNTIME":spec["sources"]["runtime"]["path"],
        "QR_TREND_AUDIT_COHORT":spec["chosen_cohort"], "QR_TREND_AUDIT_SCENARIO":spec["chosen_scenario"]})
    try:
        process_start = time.perf_counter()
        with stdout.open("xb") as out, stderr.open("xb") as err:
            proc = subprocess.Popen([str(binary), "audit_one_frozen_account", "--exact", "--ignored", "--nocapture"],
                cwd=WORKSPACE, env=environment, stdout=out, stderr=err,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            returncode, usage = wait_measured(proc)
        process_done = time.perf_counter()
        status = "failed"
        output_ref_audit = None
        if output.exists():
            output_ref_audit = identity(output)
            body = json.loads(output.read_bytes())
            if (returncode == 0 and body.get("account_sha256") == output_ref["sha256"]
                    and body.get("account_bytes") == output_ref["bytes"]
                    and body.get("audit", {}).get("status") == "passed"):
                status = "passed"
        write_json(result, {"schema":"qr-trend62-native-account-audit-proof-v1", "run_id":audit_id,
            "status":status, "returncode":returncode, "account_proof":proof_ref, "freeze":identity(frozen),
            "audit_output":output_ref_audit, "stdout":identity(stdout), "stderr":identity(stderr),
            "process_resources":usage, "audit_wall_seconds":process_done-process_start,
            "scope":"account reconciliation only; no signal qualification, signature or service admission"})
        archived = [identity(stdout), identity(stderr), identity(result)]
        if output_ref_audit is not None:
            archived.append(output_ref_audit)
        archive(store, archived)
        archive_done = time.perf_counter()
        write_json(timing, {"schema":"qr-trend62-native-account-audit-timing-v1", "run_id":audit_id,
            "seconds":{"prerequisite_validation":verified-started, "freeze_and_readback":freeze_done-verified,
                       "audit_process":process_done-process_start,
                       "proof_and_evidence_archive_readback":archive_done-process_done,
                       "through_proof_archive":archive_done-started}})
        archive(store, [identity(timing)])
        done = time.perf_counter()
        print(json.dumps({"run_id":audit_id,"status":status,"returncode":returncode,
            "proof":identity(result),"timing":identity(timing),"wall_seconds":done-started,
            "timing_write_archive_readback_seconds":done-archive_done}, ensure_ascii=False))
        return 0 if status == "passed" else 1
    except Exception:
        failure = folder / "exception.log"
        failure.write_text(traceback.format_exc(), encoding="utf-8")
        archive(store, [identity(failure)])
        raise


def main():
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest="command", required=True)
    frozen = subs.add_parser("freeze")
    frozen.add_argument("--build-manifest", required=True)
    frozen.add_argument("--cohort", choices=REFERENCES, required=True)
    frozen.add_argument("--scenario", choices=SCENARIOS, required=True)
    frozen.add_argument("--role", choices=ROLES, required=True)
    execution = subs.add_parser("run")
    execution.add_argument("--attempt", required=True)
    execution.add_argument("--attempt-sha256", required=True)
    checker = subs.add_parser("audit")
    checker.add_argument("--proof", required=True)
    checker.add_argument("--proof-sha256", required=True)
    checker.add_argument("--audit-build-manifest", required=True)
    args = parser.parse_args()
    if args.command == "freeze":
        return freeze(args)
    return run(args) if args.command == "run" else audit(args)


if __name__ == "__main__":
    raise SystemExit(main())
