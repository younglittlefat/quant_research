"""Isolated native-engine A/B; never claims, registers, or publishes research.

All experiment data lives on NAS. A cell always computes all three scenarios
into a fresh RunStore. The oracle uses the original native adapters, before
the frozen-input transport used by either measured implementation.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from copy import copy
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ["QR_STORAGE_BACKEND"] = "offline"
os.environ["QR_RESEARCH_CONTEXT"] = "{}"
sys.dont_write_bytecode = True

import numpy as np
import pandas as pd

from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.adapters.central import CentralStore
from quant_research.adapters.market_inputs import load_fire_market
from quant_research.core.admission import DecisionClock
from quant_research.core.experiment import canonical_hash
from quant_research.lanes.adapters import Context, ETFResearch, StockResearch
from quant_research.runner import account_identity, code_identity, execute_account


def no_central(*args, **kwargs):
    raise RuntimeError("Engineering A/B cannot instantiate CentralStore")


CentralStore.__init__ = no_central
SCENARIOS = (("ordinary", 1.0, 1), ("cost", 2.0, 1), ("delay", 1.0, 2))
LANES = ("adaptive_etf_rotation", "bank_fire_cashflow", "trend_following")
_CACHE = {}


def ref(path):
    path = Path(path).resolve()
    return {"path": str(path), "sha256": file_hash(path), "bytes": path.stat().st_size}


def nas(path):
    path = Path(path).resolve()
    if not str(path).startswith("\\\\"):
        raise ValueError("All benchmark outputs and input copies must be NAS UNC paths")
    return path


def checked(r):
    p = Path(r["path"])
    if p.stat().st_size != r["bytes"] or file_hash(p) != r["sha256"]:
        raise ValueError("Benchmark input SHA/size changed: " + str(p))
    return p


def memory():
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes
    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (n, ctypes.c_size_t) for n in ("peak_working_set", "working_set",
                "peak_paged", "paged", "peak_nonpaged", "nonpaged", "pagefile", "peak_pagefile")]
    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
        raise ctypes.WinError(ctypes.get_last_error())
    return {"working_set_bytes": counters.working_set, "peak_working_set_bytes": counters.peak_working_set}


def freeze_market(market, directory):
    directory.mkdir(parents=True)
    np.savez_compressed(directory / "quotes.npz", **market.arrays)
    write_json(directory / "market.json", {
        "calendar": list(market.calendar), "codes": market.codes, "stocks": sorted(market.stocks),
        "actions": market.actions, "action_issues": market.action_issues,
        "suspensions": sorted(market.suspensions), "delisted": market.delisted, "pauses": market.pauses,
    })


def subset(adapter, key, year):
    target, details = adapter.targets(key, 1)
    begin, end = pd.Timestamp(year, 1, 1), pd.Timestamp(year, 12, 31)
    if adapter.is_fire:
        target = target[pd.to_datetime(target.formation_date).between(begin, end)].copy()
    else:
        target = target.loc[begin:end].copy()
    details = dict(details)
    details["decisions"] = details["decisions"][details["decisions"].to_series().between(begin, end).to_numpy()]
    # Start this engineering slice at an existing formation, rather than invent
    # a January rebalance or carry a funded position into a fresh cash account.
    if not adapter.is_fire and len(details["decisions"]):
        target = target.loc[details["decisions"][0]:].copy()
    receipt = details["receipt"]
    details["receipt"] = receipt[pd.to_datetime(receipt.formation_date).between(begin, end)].copy()
    if target.empty or not len(details["decisions"]):
        raise ValueError("Empty frozen benchmark case")
    return target, details


def configure(adapter, case, input_sha):
    adapter.initial_cash = case["initial_cash"]
    adapter.computation_dependencies = tuple(case["computation_dependencies"])
    adapter.account_window = case["window"]
    adapter.sources = {**case["original_sources"], "engineering_benchmark_inputs": input_sha,
                       "engineering_benchmark_harness": file_hash(__file__)}
    if adapter.is_fire:
        adapter.start, adapter.end = case["window"]["start"], case["window"]["end"]
        adapter.clock = DecisionClock(**case["decision_clock"])
    return adapter


def execute_cell(adapter, case, target, details, out):
    out = nas(out)
    if out.exists():
        raise ValueError("Cell output must be absent: " + str(out))
    out.mkdir(parents=True)
    store = RunStore(out)
    accounts = []
    for label, cost, delay in SCENARIOS:
        identity = account_identity(adapter, target, details, cost=cost, delay=delay,
                                    withdrawal=adapter.is_fire)
        aid = canonical_hash(identity)
        _, result = execute_account(adapter, store, store, aid, identity, target, details,
            cost=cost, delay=delay, withdrawal=adapter.is_fire, shared_cache=None)
        if result["reused"] or result["cache_origin"] != "computed":
            raise ValueError("A/B must compute every account, without account reuse")
        accounts.append({"scenario": label, **result})
    result = {"case": case["name"], "lane": case["lane"], "accounts": accounts,
              "benchmark_computed_accounts": 3, "benchmark_reused_accounts": 0,
              "authoritative_account_registrations": 0}
    write_json(out / "result.json", result)
    return result


def prepare(args):
    out = nas(args.out)
    if out.exists():
        raise ValueError("Preparation needs a new directory")
    out.mkdir(parents=True)
    (out / "benchmark_source.py").write_bytes(Path(__file__).read_bytes())
    context = Context(args.snapshots)
    adapters = {lane: (StockResearch if lane == "bank_fire_cashflow" else ETFResearch)(lane, context)
                for lane in LANES}
    inputs = out / "inputs"
    etfdir = inputs / "etf"
    etfdir.mkdir(parents=True)
    etf = adapters[LANES[0]]
    for name, frame in etf.inputs["quotes"].items():
        frame.to_parquet(etfdir / (name + ".parquet"), index=True)
    for name in ("actions_cash_events.json", "actions_share_actions.json", "post_split_dividend_basis.json"):
        (etfdir / name).write_bytes((etf.snapshot.root / name).read_bytes())
    freeze_market(adapters[LANES[1]].market, inputs / "fire")
    common = {"etf": [ref(p) for p in sorted(etfdir.iterdir())],
              "fire": [ref(p) for p in sorted((inputs / "fire").iterdir())]}
    cases, originals = [], {}
    for year in (2024, 2023):
        for lane, adapter in adapters.items():
            for key in adapter.keys[:3]:
                target, details = subset(adapter, key, year)
                name = f"{year}-{lane}-{key}"
                directory = inputs / "cases" / name
                directory.mkdir(parents=True)
                target.to_parquet(directory / "targets.parquet", index=True)
                details["receipt"].to_parquet(directory / "receipt.parquet", index=True)
                write_json(directory / "details.json", {k: v for k, v in details.items() if k != "receipt"})
                case = {"name": name, "lane": lane, "key": key, "year": year,
                        "window": {"start": str(pd.to_datetime(target.formation_date).min().date()) if adapter.is_fire else str(target.index[0].date()),
                                   "end": str(pd.Timestamp(year, 12, 31).date())},
                        "initial_cash": adapter.initial_cash, "original_sources": adapter.sources,
                        "decision_clock": asdict(adapter.clock) if adapter.is_fire else None,
                        "computation_dependencies": list(adapter.computation_dependencies),
                        "files": [ref(p) for p in sorted(directory.iterdir())]}
                cases.append(case)
                originals[name] = (adapter, target, details)
    manifest = {"schema": "isolated_native_efficiency_inputs_v3", "cases": cases, "common": common,
                "code_identity": code_identity(), "harness_sha256": file_hash(__file__),
                "source_snapshot_manifests": [ref(Path(args.snapshots) / k / "manifest.json")
                    for k in ("etf", "stocks", "fire")],
                "financial_research_authority": False, "full_scale_research_authority": False}
    write_json(out / "inputs.json", manifest)
    protocol = {"schema": "isolated_native_efficiency_AB_v3", "created_at": datetime.now(timezone.utc).isoformat(),
        "inputs_ref": ref(out / "inputs.json"), "harness_ref": ref(__file__),
        "A": "Fresh process per cell; all three scenarios in that cell share its input preparation",
        "candidates": {"persistent1": 1, "persistent2": 2, "persistent3": 3},
        "discovery": {"year": 2024, "paired_blocks_per_candidate": 2},
        "confirmation": {"year": 2023, "paired_blocks_for_selected_candidate": 6},
        "schedule": "Alternating AB/BA, fixed case order, fresh arm output and fresh worker pool per arm",
        "correctness": "Every complete table exact, including dtype/index/order/NA and all financial values; audit and complete identity exact; all accounts computed, no account reuse",
        "acceptance": {"median_full_wall_speedup_min": 1.20, "bootstrap95_paired_speedup_lower_gt": 1.0,
                       "candidate_p90_wall_max_multiple_of_A": 1.05, "allowed_mismatches": 0},
        "scope": "Measured pipeline includes process startup, fresh full input/code SHA checks, replay/audit, save/readback, exact oracle comparison and worker shutdown. Common preparation/oracle creation excluded from both arms and separately recorded. No claims or publication; no human review, online CP, SQL, Source admission, or public binding timing is simulated.",
        "resource_control": "Same thread settings in all arms; only this benchmark runs; Windows/NAS filesystem caches uncontrolled and order interleaved, not claimed cold",
        "PYTHONHASHSEED": "20261020",
        "determinism": "Original legacy cash valuation iterates a set. All oracle/arm processes start with the same fixed Python hash seed; no table sorting, rounding, tolerance relaxation, or financial-code change is allowed to hide differences",
        "storage": "All inputs, accounts, full logs on NAS; no D fallback",
        "CPU_scope": "Sum of per-worker CPU samples at the end of its last cell; excludes last measurement write/return/IPC/teardown and parent oracle comparison, so it is not full pipeline CPU",
        "computed_accounts_per_arm": 27, "native_completion_count_delta": 0,
        "rejected_candidate_policy": "Reject mismatches immediately; if timing threshold fails, inspect phase times and test a new narrow hypothesis before any full-scale resume"}
    write_json(out / "protocol.json", protocol)
    for case in cases:
        adapter, target, details = originals[case["name"]]
        original = copy(adapter)
        configure(original, case, protocol["inputs_ref"]["sha256"])
        execute_cell(original, case, target, details, out / "oracle" / case["name"])
        print(json.dumps({"oracle_completed": case["name"]}), flush=True)
    write_json(out / "preparation-completed.json", {"status": "passed", "cases": len(cases),
        "benchmark_oracle_accounts": len(cases)*3, "protocol_ref": ref(out / "protocol.json"),
        "authoritative_registrations": 0, "native_completed_cells": 0})


def load_adapter(manifest, case, input_sha):
    global _CACHE
    # A fresh full byte verification is required even when decoded data is reused.
    if manifest["harness_sha256"] != file_hash(__file__) or code_identity() != manifest["code_identity"]:
        raise ValueError("Measured runtime differs from frozen protocol")
    kind = "fire" if case["lane"] == "bank_fire_cashflow" else "etf"
    for r in manifest["common"][kind] + case["files"]:
        checked(r)
    if _CACHE.get("identity") != input_sha:
        _CACHE = {"identity": input_sha}
    cache_used = kind in _CACHE
    directory = Path(manifest["common"][kind][0]["path"]).parent
    if kind not in _CACHE:
        if kind == "fire":
            market = load_fire_market(SimpleNamespace(root=directory))
            for values in market.arrays.values():
                values.setflags(write=False)
            _CACHE[kind] = market
        else:
            _CACHE[kind] = {p.stem: pd.read_parquet(p) for p in sorted(directory.glob("*.parquet"))}
    cls = StockResearch if kind == "fire" else ETFResearch
    adapter = object.__new__(cls)
    adapter.lane, adapter.is_fire = case["lane"], kind == "fire"
    if kind == "fire":
        adapter.market = _CACHE[kind]
    else:
        adapter.inputs = {"quotes": _CACHE[kind]}
        adapter.snapshot = SimpleNamespace(root=directory)
    configure(adapter, case, input_sha)
    files = {Path(r["path"]).name: Path(r["path"]) for r in case["files"]}
    target = pd.read_parquet(files["targets.parquet"])
    details = read_json(files["details.json"])
    details["decisions"] = pd.DatetimeIndex(details["decisions"])
    details["receipt"] = pd.read_parquet(files["receipt.parquet"])
    return adapter, target, details, cache_used


def cell_task(inputs_ref, case_name, out):
    start, cpu = time.perf_counter(), time.process_time()
    manifest = read_json(checked(inputs_ref))
    case = next(c for c in manifest["cases"] if c["name"] == case_name)
    adapter, target, details, reused_inputs = load_adapter(manifest, case, inputs_ref["sha256"])
    ready = time.perf_counter()
    result = execute_cell(adapter, case, target, details, out)
    measurement = {"pid": os.getpid(), "case": case_name, "input_verify_and_load_seconds": ready-start,
        "compute_audit_save_readback_seconds": time.perf_counter()-ready,
        "cell_wall_seconds": time.perf_counter()-start, "cell_CPU_seconds": time.process_time()-cpu,
        "process_CPU_sample_at_cell_end_seconds": time.process_time(), "input_decode_reused": reused_inputs,
        "memory": memory(), "computed": result["benchmark_computed_accounts"], "account_reused": 0}
    write_json(Path(out) / "measurement.json", measurement)
    return measurement


def compare_arm(root, arm, cases):
    tables = rows = 0
    for case in cases:
        expected = read_json(root / "oracle" / case["name"] / "result.json")
        actual = read_json(arm / case["name"] / "result.json")
        if actual != expected:
            raise ValueError("Complete identity/audit/account result differs: " + case["name"])
        for account in expected["accounts"]:
            aid, identity = account["account_id"], account["identity"]
            left, _ = RunStore(arm / case["name"]).load_account(aid, identity, required=True)
            right, _ = RunStore(root / "oracle" / case["name"]).load_account(aid, identity, required=True)
            if set(left) != set(right):
                raise ValueError("Table sets differ")
            for name in left:
                pd.testing.assert_frame_equal(left[name], right[name], check_exact=True)
                tables += 1
                rows += len(left[name])
        events = [json.loads(s) for s in (arm / case["name"] / "events.jsonl").read_text().splitlines()]
        if sum(e.get("stage") == "account_replay_and_audit" and e.get("phase") == "completed" for e in events) != 3:
            raise ValueError("Cell did not compute exactly three accounts")
    return {"status": "passed", "accounts": len(cases)*3, "tables": tables, "rows": rows,
            "all_financial_tables_exact": True, "full_identity_and_audit_equal": True}


def arm(root, protocol, phase, block, variant, year):
    cases = [c for c in read_json(checked(protocol["inputs_ref"]))["cases"] if c["year"] == year]
    out = root / "measurements" / f"{phase}-{block:02d}-{variant}"
    if out.exists():
        raise ValueError("Do not retry or overwrite an existing arm")
    out.mkdir(parents=True)
    start = time.perf_counter()
    records = []
    if variant == "fresh":
        for case in cases:
            cell = out / case["name"]
            command = [sys.executable, "-B", str(Path(__file__)), "worker", "--inputs", json.dumps(protocol["inputs_ref"]),
                       "--case", case["name"], "--out", str(cell)]
            with (out / (case["name"] + ".stdout.log")).open("wb") as stdout, (out / (case["name"] + ".stderr.log")).open("wb") as stderr:
                subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, check=True)
            records.append(read_json(cell / "measurement.json"))
    else:
        workers = protocol["candidates"][variant]
        with ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context("spawn")) as pool:
            futures = [pool.submit(cell_task, protocol["inputs_ref"], c["name"], str(out / c["name"])) for c in cases]
            records = [future.result() for future in futures]
    execution_end = time.perf_counter()
    equality = compare_arm(root, out, cases)
    finish = time.perf_counter()
    pids = {r["pid"] for r in records}
    cpu = sum(max(r["process_CPU_sample_at_cell_end_seconds"] for r in records if r["pid"] == pid) for pid in pids)
    result = {"phase": phase, "block": block, "variant": variant, "year": year,
        "full_wall_seconds": finish-start, "execution_to_shutdown_wall_seconds": execution_end-start,
        "independent_full_oracle_comparison_seconds": finish-execution_end,
        "child_CPU_samples_sum_seconds": cpu, "CPU_scope": protocol["CPU_scope"],
        "workers_observed": len(pids), "cells": records,
        "equality": equality, "reference_result": str(out / "result.json"),
        "authoritative_registrations": 0, "native_completed_cells": 0}
    write_json(out / "result.json", result)
    with (root / "observations.jsonl").open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(result) + "\n")
    print(json.dumps({k: result[k] for k in ("phase", "block", "variant", "full_wall_seconds", "workers_observed", "equality")}), flush=True)
    return result


def stats(pairs):
    a = [p["fresh"]["full_wall_seconds"] for p in pairs]
    b = [p["candidate"]["full_wall_seconds"] for p in pairs]
    ratios = np.asarray(a) / np.asarray(b)
    rng = np.random.default_rng(20261020)
    boots = np.median(rng.choice(ratios, (10000, len(ratios)), replace=True), axis=1)
    return {"paired_blocks": len(pairs), "A_median_seconds": statistics.median(a),
        "B_median_seconds": statistics.median(b), "A_p90_seconds": float(np.quantile(a, .9)),
        "B_p90_seconds": float(np.quantile(b, .9)), "median_paired_speedup": float(np.median(ratios)),
        "bootstrap95_paired_speedup_interval": [float(x) for x in np.quantile(boots, [.025, .975])],
        "paired_speedups": ratios.tolist(), "tail_and_CI_scope": "Six run blocks on this host, not population tail or all-strategy inference"}


def experiment(args):
    root = nas(args.out)
    protocol = read_json(root / "protocol.json")
    if ref(__file__) != protocol["harness_ref"]:
        raise ValueError("Run the exact preregistered harness")
    if read_json(root / "preparation-completed.json")["status"] != "passed":
        raise ValueError("Oracle incomplete")
    if (root / "observations.jsonl").exists():
        raise ValueError("Never retry a partially measured experiment automatically")
    discovery = {}
    for variant in protocol["candidates"]:
        pairs = []
        for block in range(2):
            observed = {}
            for name in (["fresh", variant] if block % 2 == 0 else [variant, "fresh"]):
                observed[name] = arm(root, protocol, "discovery-"+variant, block, name, 2024)
            pairs.append({"fresh": observed["fresh"], "candidate": observed[variant]})
        discovery[variant] = stats(pairs)
    selected = max(discovery, key=lambda name: discovery[name]["median_paired_speedup"])
    write_json(root / "discovery.json", {"results": discovery, "selected": selected,
        "selection_on_discovery_only": True, "holdout_year": 2023})
    pairs = []
    for block in range(6):
        observed = {}
        for name in (["fresh", selected] if block % 2 == 0 else [selected, "fresh"]):
            observed[name] = arm(root, protocol, "confirmation", block, name, 2023)
        pairs.append({"fresh": observed["fresh"], "candidate": observed[selected]})
    confirmation = stats(pairs)
    passed = (confirmation["median_paired_speedup"] >= 1.20 and
              confirmation["bootstrap95_paired_speedup_interval"][0] > 1.0 and
              confirmation["B_p90_seconds"] <= confirmation["A_p90_seconds"]*1.05)
    write_json(root / "result.json", {"status": "passed_scoped_AB" if passed else "timing_threshold_failed",
        "selected": selected, "discovery": discovery, "confirmation": confirmation,
        "all_measured_outputs_match_original_native_adapter_oracle_exactly": True,
        "authoritative_account_registrations": 0, "native_completed_cells": 0,
        "online_CP_Public_human_review_measured": False,
        "full_scale_authorized": False, "protocol_ref": ref(root / "protocol.json")})
    print(json.dumps({"result_ref": ref(root / "result.json"), "status": "passed_scoped_AB" if passed else "timing_threshold_failed", "selected": selected, "confirmation": confirmation}), flush=True)


def main():
    if os.environ.get("PYTHONHASHSEED") != "20261020":
        raise RuntimeError("Start Python with PYTHONHASHSEED=20261020 for the oracle and every arm")
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--snapshots", type=Path, required=True)
    p = sub.add_parser("experiment")
    p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("worker")
    p.add_argument("--inputs", required=True)
    p.add_argument("--case", required=True)
    p.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args)
    elif args.command == "experiment":
        experiment(args)
    else:
        cell_task(json.loads(args.inputs), args.case, args.out)


if __name__ == "__main__":
    main()
