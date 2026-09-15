"""Run the fixed AER before/after performance task without creating research trials."""
from __future__ import annotations

from copy import copy, deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse
from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, Snapshot, file_hash, read_json, write_json
from quant_research.continuity.contracts import environment_identity, runtime_identity
from quant_research.continuity.execution import account_request, prepare
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research.runner import execute_account, frame_identity
from research_timing import ResearchTiming


ITEMS = ("A196-02", "A205-01")
COHORTS = (("full", "2021-07-01"), ("fresh_2024", "2024-01-01"),
           ("fresh_2025", "2025-01-01"))


def utcnow():
    return datetime.now(timezone.utc).isoformat()


def require(condition, message):
    if not condition:
        raise EvidenceError("efficiency_baseline", message)


def memory_counters():
    """Return Windows process counters without adding a package dependency."""
    if os.name != "nt":
        return {"peak_working_set_bytes": None, "private_usage_bytes": None,
                "scope": "Windows PROCESS_MEMORY_COUNTERS_EX unavailable"}

    class Counters(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
            ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
            ("PrivateUsage", ctypes.c_size_t),
        ]

    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    current_process = ctypes.windll.kernel32.GetCurrentProcess
    current_process.argtypes = []
    current_process.restype = wintypes.HANDLE
    get_counters = ctypes.windll.psapi.GetProcessMemoryInfo
    get_counters.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    get_counters.restype = wintypes.BOOL
    ok = get_counters(current_process(), ctypes.byref(counters), counters.cb)
    if not ok:
        return {"peak_working_set_bytes": None, "private_usage_bytes": None,
                "scope": "Windows PROCESS_MEMORY_COUNTERS_EX call failed; optional observation unavailable",
                "winerror": int(ctypes.get_last_error())}
    return {"peak_working_set_bytes": int(counters.PeakWorkingSetSize),
            "private_usage_bytes": int(counters.PrivateUsage),
            "scope": "current worker process; OS lifetime peak working set"}


def ref(path):
    path = Path(path).resolve()
    return {"path": str(path), "sha256": file_hash(path)}


def git_commit(root):
    return subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=root, text=True, encoding="utf-8").strip()


def locate_hashed_input(input_root, digest, basename):
    folder = input_root / "inputs" / digest
    exact = folder / basename
    if exact.is_file():
        path = exact
    else:
        matches = sorted(p for p in folder.glob("*") if p.is_file() and file_hash(p) == digest)
        require(len(matches) == 1, f"input {digest}/{basename} is absent or ambiguous")
        path = matches[0]
    require(file_hash(path) == digest, f"input hash differs: {path}")
    return path.resolve()


def rebase_refs(value, input_root, external_refs):
    if isinstance(value, dict):
        if "path" in value and "sha256" in value:
            digest = value["sha256"]
            if digest in external_refs:
                path = Path(external_refs[digest]).resolve()
                require(path.is_file() and file_hash(path) == digest,
                        f"external input hash differs: {path}")
            else:
                path = locate_hashed_input(input_root, digest, Path(value["path"]).name)
            return {**value, "path": str(path)}
        return {key: rebase_refs(item, input_root, external_refs) for key, item in value.items()}
    if isinstance(value, list):
        return [rebase_refs(item, input_root, external_refs) for item in value]
    return value


@contextmanager
def frozen_provider_runtime(providers, snapshot_factory):
    """Mount provider-declared economic modules while leaving shared runners live.

    Some archived providers import their declared dependencies by package name.
    Loading only the archived entrypoint would otherwise bind those imports to the
    checkout, which stopped reproducing A196-02 after source preflight was added.
    """
    import quant_research.lanes as lanes

    dependencies = {}
    for provider in providers:
        for row in provider["dependencies"]:
            name = Path(row["path"]).name
            if not name.endswith(".py"):
                continue
            previous = dependencies.get(name)
            require(previous is None or previous["sha256"] == row["sha256"],
                    f"conflicting frozen dependency: {name}")
            dependencies[name] = row
    module_names = {
        "etf.py": "quant_research.lanes.etf",
        "aer_actual.py": "quant_research.lanes.aer_actual",
        "aer_correlation.py": "quant_research.lanes.aer_correlation",
        "aer_funding_provider.py": "aer_funding_provider",
    }
    order = ("etf.py", "aer_actual.py", "aer_correlation.py", "aer_funding_provider.py")
    saved_modules = {module_names[name]: sys.modules.get(module_names[name])
                     for name in order if name in dependencies}
    saved_attributes = {name[:-3]: getattr(lanes, name[:-3], None)
                        for name in order if name in dependencies and module_names[name].startswith("quant_research.lanes.")}
    missing_attributes = {name[:-3] for name in order if name in dependencies
                          and module_names[name].startswith("quant_research.lanes.")
                          and not hasattr(lanes, name[:-3])}
    try:
        for basename in order:
            if basename not in dependencies:
                continue
            row = dependencies[basename]
            path = Path(row["path"])
            require(path.is_file() and file_hash(path) == row["sha256"],
                    f"frozen dependency differs: {path}")
            module_name = module_names[basename]
            spec = importlib.util.spec_from_file_location(module_name, path)
            require(spec is not None and spec.loader is not None,
                    f"cannot load frozen dependency: {path}")
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            if module_name.startswith("quant_research.lanes."):
                setattr(lanes, basename[:-3], module)
            exec(compile(path.read_bytes(), str(path), "exec"), module.__dict__)
            if basename == "aer_actual.py":
                module.Snapshot = snapshot_factory
        yield
    finally:
        for basename in reversed(order):
            if basename not in dependencies:
                continue
            module_name = module_names[basename]
            previous = saved_modules[module_name]
            if previous is None:
                sys.modules.pop(module_name, None)
            else:
                sys.modules[module_name] = previous
            if module_name.startswith("quant_research.lanes."):
                attr = basename[:-3]
                if attr in missing_attributes:
                    try:
                        delattr(lanes, attr)
                    except AttributeError:
                        pass
                else:
                    setattr(lanes, attr, saved_attributes[attr])


def subset(prepared, start):
    dates = prepared["sessions"][prepared["sessions"] >= pd.Timestamp(start)]
    result = {**prepared, "sessions": dates,
              "targets": prepared["targets"].loc[dates].copy(),
              "details": {
                  "decisions": pd.DatetimeIndex(prepared["details"]["decisions"]).intersection(dates),
                  "receipt": prepared["details"]["receipt"].loc[
                      prepared["details"]["receipt"].formation_date.isin(dates)
                  ].reset_index(drop=True),
              }}
    adapter = copy(prepared["adapter"])
    adapter.quotes = {key: frame.loc[dates].copy() for key, frame in adapter.quotes.items()}
    adapter.dividends = adapter.dividends[
        pd.to_datetime(adapter.dividends.record_date, format="mixed").isin(dates)].copy()
    adapter.splits = [event for event in adapter.splits
                      if pd.Timestamp(event["record_date"]) in dates
                      and pd.Timestamp(event["effective_date"]) in dates]
    if getattr(adapter, "session", None) is not None:
        adapter.session = {key: frame.loc[dates].copy() if isinstance(frame, pd.DataFrame) else frame
                           for key, frame in adapter.session.items()}
    result["adapter"] = adapter
    return result


def load_contract(protocol_path, input_root, artifact_root):
    public = read_json(protocol_path)
    unsigned = {key: value for key, value in public.items() if key != "content_sha256"}
    require(canonical_hash(unsigned) == public["content_sha256"], "public protocol content differs")
    require(file_hash(__file__) == public["driver_sha256"], "measurement driver differs")
    source_path = artifact_root / public["source_protocol"]["path"]
    require(source_path.is_file() and file_hash(source_path) == public["source_protocol"]["sha256"],
            "frozen source protocol differs")
    source = read_json(source_path)
    require(canonical_hash(source["execution"]) == public["execution"]["canonical_sha256"],
            "execution contract differs")
    external = {row["sha256"]: str((artifact_root / row["path"]).resolve())
                for row in public["external_refs"]}
    for row in public["required_input_refs"]:
        locate_hashed_input(input_root, row["sha256"], row["name"])
    specs = []
    by_item = {row["item"]: row for row in public["specs"]}
    for raw in source["specs"]:
        if raw["item"] not in by_item:
            continue
        expected = by_item[raw["item"]]
        require(raw["source_bundle"]["sha256"] == expected["source_bundle_sha256"],
                f"{raw['item']} source bundle differs")
        require(canonical_hash(raw["parent_constraints"]) == expected["parent_constraints_sha256"],
                f"{raw['item']} constraints differ")
        require(canonical_hash(raw["providers"]["deployed"]) == expected["deployed_provider_sha256"],
                f"{raw['item']} Base provider differs")
        require(canonical_hash(raw["providers"]["information"]) == expected["information_provider_sha256"],
                f"{raw['item']} candidate provider differs")
        item = deepcopy(raw)
        item["providers"] = rebase_refs(item["providers"], input_root, external)
        for provider in item["providers"].values():
            identity = provider["config"]["snapshot_identity"]
            require(identity == expected["snapshot_identity"], f"{raw['item']} snapshot differs")
            provider["config"]["snapshot_root"] = str((input_root / "snapshots" / identity).resolve())
        specs.append(item)
    require([row["item"] for row in specs] == list(ITEMS), "selected spec order differs")
    execution = rebase_refs(deepcopy(source["execution"]), input_root, external)
    return public, source, specs, execution


def prepare_workload(protocol_path, input_root, artifact_root, timer):
    snapshot_cache = {}
    with timer.stage("input_restore_verify", reason="same frozen inputs for cold and warm") as counters:
        public, source, specs, execution = load_contract(protocol_path, input_root, artifact_root)
        for row in public["snapshots"]:
            root = input_root / "snapshots" / row["identity"]
            require(file_hash(root / "manifest.json") == row["manifest_sha256"],
                    "snapshot manifest bytes differ")
            snapshot = Snapshot(root)
            require(snapshot.identity == row["identity"], "snapshot identity differs")
            files = [path for path in root.rglob("*") if path.is_file()]
            require(len(files) == row["files"] and sum(path.stat().st_size for path in files) == row["bytes"],
                    "snapshot file count or bytes differ")
            snapshot_cache[str(root.resolve())] = snapshot
        counters.update(input_refs=len(public["required_input_refs"]), snapshots=len(snapshot_cache),
                        input_bytes=sum(row["bytes"] for row in public["snapshots"])
                        + sum(row["bytes"] for row in public["required_input_refs"]))

    import quant_research.adapters.storage as storage
    import quant_research.lanes.aer_actual as actual
    original_storage_snapshot, original_actual_snapshot = storage.Snapshot, actual.Snapshot

    def cached_snapshot(root, **_kwargs):
        key = str(Path(root).resolve())
        require(key in snapshot_cache, f"unfrozen snapshot requested: {key}")
        return snapshot_cache[key]

    storage.Snapshot = cached_snapshot
    actual.Snapshot = cached_snapshot
    runtime = runtime_identity()
    prepared = []
    try:
        with timer.stage("signal_prepare", reason="prepare each exact Base/candidate once") as counters:
            for spec in specs:
                request = {"lane": public["lane"], "window": public["window"],
                           "execution": execution, "constraints": spec["parent_constraints"],
                           "runtime": runtime, "data_refs": []}
                providers = [spec["providers"]["deployed"], spec["providers"]["information"]]
                with frozen_provider_runtime(providers, cached_snapshot):
                    base = prepare(providers[0], request, artifact_root)
                    candidate = prepare(providers[1], request, artifact_root)
                require(candidate["adapter"].sources == base["adapter"].sources,
                        f"{spec['item']} Base/candidate sources differ")
                require(candidate["sessions"].equals(base["sessions"]),
                        f"{spec['item']} Base/candidate sessions differ")
                require(set(candidate["adapter"].quotes) == set(base["adapter"].quotes),
                        f"{spec['item']} Base/candidate quote tables differ")
                for key in base["adapter"].quotes:
                    pd.testing.assert_frame_equal(candidate["adapter"].quotes[key],
                                                  base["adapter"].quotes[key], check_exact=True)
                prepared.append((spec, request, base, candidate))
            counters.update(specs=len(prepared), prepared_roles=2 * len(prepared))
    except BaseException:
        storage.Snapshot, actual.Snapshot = original_storage_snapshot, original_actual_snapshot
        raise
    return public, prepared, (storage, actual, original_storage_snapshot, original_actual_snapshot)


def reference_rows(public, artifact_root):
    path = artifact_root / public["reference"]["accounts_path"]
    require(path.is_file() and file_hash(path) == public["reference"]["accounts_sha256"],
            "reference accounts index differs")
    rows = [row for row in read_json(path) if row["item"] in ITEMS]
    require(len(rows) == public["workload"]["account_tasks"], "reference workload count differs")
    return {(row["item"], row["cohort"], row["scenario"], row["role"]): row for row in rows}


def module_receipt(specs):
    """Record the frozen economic boundary and live checkout infrastructure."""
    import quant_research.adapters.storage as storage_module
    import quant_research.continuity.execution as execution_module
    import quant_research.core.evaluation as evaluation_module
    import quant_research.runner as runner_module

    frozen = []
    for spec in specs:
        for role in ("deployed", "information"):
            provider = spec["providers"][role]
            frozen.append({
                "item": spec["item"], "role": role,
                "entrypoint": provider["entrypoint"],
                "dependencies": provider["dependencies"],
            })
    checkout = []
    for name, module in [
        ("quant_research.continuity.execution", execution_module),
        ("quant_research.runner", runner_module),
        ("quant_research.adapters.storage", storage_module),
        ("quant_research.core.evaluation", evaluation_module),
    ]:
        path = Path(module.__file__).resolve()
        checkout.append({"module": name, "path": str(path), "sha256": file_hash(path)})
    return {"policy": "frozen declared economic providers; live checkout infrastructure",
            "frozen_providers": frozen, "checkout_modules": checkout}


def compare_tables(left, right, label, identity_ids=None):
    require(set(left) == set(right), f"{label} table sets differ")
    normalized = 0
    for name in sorted(left):
        current, reference = left[name], right[name]
        if identity_ids is not None and ("item_id" in current or "item_id" in reference):
            require("item_id" in current and "item_id" in reference,
                    f"{label}/{name} identity column differs")
            current_id, reference_id = identity_ids
            require(set(current["item_id"].astype(str)) == {current_id},
                    f"{label}/{name} current item_id differs from current account")
            require(set(reference["item_id"].astype(str)) == {reference_id},
                    f"{label}/{name} reference item_id differs from reference account")
            current = current.copy()
            current["item_id"] = reference["item_id"].to_numpy()
            normalized += 1
        pd.testing.assert_frame_equal(current, reference, check_exact=True)
    return normalized


def run_worker(args):
    phase_root = args.attempt_root / "evidence" / args.mode
    require(not phase_root.exists(), f"fresh {args.mode} phase directory already exists")
    phase_root.mkdir(parents=True)
    timer = ResearchTiming(phase_root / "phase-timing.jsonl",
                           run_id=f"{args.run_id}-{args.mode}", lane="adaptive_etf_rotation")
    timer.start_task()
    store = RunStore(phase_root / "run")
    try:
        public, prepared, patches = prepare_workload(
            args.protocol, args.input_root, args.artifact_root, timer)
        refs = reference_rows(public, args.artifact_root)
        reference_store = RunStore(args.artifact_root / public["reference"]["run_path"])
        cold_store = RunStore(args.attempt_root / "evidence" / "cold" / "run")
        records, states = [], []
        with timer.stage("account_execution", reason=f"{args.mode} account path") as counters:
            for spec, request, base, candidate in prepared:
                for cohort, begin in COHORTS:
                    roles = {"deployed": subset(base, begin),
                             "information": subset(candidate, begin)}
                    for scenario, values in public["execution"]["scenarios"].items():
                        cost, delay = values["cost_multiple"], values["delay_sessions"]
                        for role, item in roles.items():
                            provider = spec["providers"][role]
                            identity = account_request(request, provider, item, cost, delay)
                            account_id = canonical_hash(identity)
                            with timer.stage("account", parent_mechanism=spec["item"], cohort=cohort,
                                             scenario=scenario, role=role, mode=args.mode):
                                _, account = execute_account(
                                    item["adapter"], store, store, account_id, identity,
                                    item["targets"], item["details"], cost=cost, delay=delay,
                                    withdrawal=False,
                                    shared_cache=cold_store.root if args.mode == "warm" else None)
                            if args.mode == "cold":
                                require(not account["reused"] and account["cache_origin"] == "computed",
                                        "cold task unexpectedly reused an account")
                            else:
                                require(account["reused"] and account["cache_origin"] == "shared",
                                        "warm task did not reuse the cold account")
                            record = {"item": spec["item"], "cohort": cohort,
                                      "scenario": scenario, "role": role, "account": account}
                            records.append(record)
                            states.append((record, item, cost, identity))
                            write_json(phase_root / "accounts.json", records)
            counters.update(account_tasks=len(records), computed=sum(not row["account"]["reused"] for row in records),
                            reused=sum(row["account"]["reused"] for row in records))

        with timer.stage("account_audit_readback",
                         reason="independent current audit and exact frozen-reference comparison") as counters:
            table_count, normalized_identity_columns = 0, 0
            for record, item, cost, identity in states:
                key = (record["item"], record["cohort"], record["scenario"], record["role"])
                current, manifest = store.load_account(
                    record["account"]["account_id"], identity, required=True)
                audit = item["adapter"].audit(current, item["targets"], cost)
                require(audit.get("status") == "passed", f"current audit failed: {key}")
                old_ref = refs[key]["account"]
                old, _ = reference_store.load_account(
                    old_ref["account_id"], old_ref["identity"], required=True)
                normalized_identity_columns += compare_tables(
                    current, old, "/".join(key),
                    identity_ids=(record["account"]["account_id"], old_ref["account_id"]))
                table_count += len(manifest["tables"])
            counters.update(accounts=len(states), tables=table_count, exact_reference_matches=len(states))
            counters.update(identity_columns_validated_and_mapped=normalized_identity_columns)

        event_rows = [json.loads(line) for line in (store.root / "events.jsonl").read_text(
            encoding="utf-8").splitlines()]
        replay_events = [row for row in event_rows
                         if row.get("phase") == "completed" and row.get("stage") == "account_replay_and_audit"]
        expected_replays = public["workload"]["account_tasks"] if args.mode == "cold" else 0
        require(len(replay_events) == expected_replays,
                f"{args.mode} replay count {len(replay_events)} != {expected_replays}")
        summary = {"schema": 1, "run_id": args.run_id, "mode": args.mode,
                   "status": "completed", "finished_at": utcnow(),
                   "runtime_sha256": canonical_hash(runtime_identity()),
                   "environment": environment_identity(), "account_tasks": len(records),
                   "unique_accounts": len({row["account"]["account_id"] for row in records}),
                   "computed_accounts": sum(not row["account"]["reused"] for row in records),
                   "reused_accounts": sum(row["account"]["reused"] for row in records),
                   "replay_events": len(replay_events), "memory": memory_counters(),
                   "reference_identity_columns_validated_and_mapped": normalized_identity_columns,
                   "module_receipt": module_receipt([row[0] for row in prepared])}
        write_json(phase_root / "worker-summary.json", summary)
        timer.finish_task("completed")
        return summary
    except BaseException as exc:
        write_json(phase_root / "failure.json", {"status": "failed", "at": utcnow(),
                                                  "type": type(exc).__name__, "error": str(exc)})
        raise
    finally:
        if "patches" in locals():
            storage, actual, storage_snapshot, actual_snapshot = patches
            storage.Snapshot, actual.Snapshot = storage_snapshot, actual_snapshot


def finished_spans(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines()
            if json.loads(line).get("event") == "finished"]


def phase_summary(path):
    return [{key: row.get(key) for key in ["phase", "status", "wall_seconds", "cpu_seconds", "counters"]}
            for row in finished_spans(path) if row.get("parent_span_id") is None]


def make_report(attempt_root, public):
    evidence = attempt_root / "evidence"
    cold = read_json(evidence / "cold" / "accounts.json")
    warm = read_json(evidence / "warm" / "accounts.json")
    require(len(cold) == len(warm) == public["workload"]["account_tasks"],
            "report account count differs")
    cold_store, warm_store = RunStore(evidence / "cold" / "run"), RunStore(evidence / "warm" / "run")
    rows = []
    for left, right in zip(cold, warm, strict=True):
        key = {name: left[name] for name in ["item", "cohort", "scenario", "role"]}
        require(key == {name: right[name] for name in key}, "cold/warm account order differs")
        cold_tables, _ = cold_store.load_account(left["account"]["account_id"],
                                                 left["account"]["identity"], required=True)
        warm_tables, _ = warm_store.load_account(right["account"]["account_id"],
                                                 right["account"]["identity"], required=True)
        compare_tables(cold_tables, warm_tables, "cold/warm")
        daily = cold_tables["daily_equity"].set_index("trade_date").daily_return
        rows.append({**key, "account_id": left["account"]["account_id"],
                     "manifest_sha256": left["account"]["manifest_sha256"],
                     "metrics": metrics(daily)})
    comparisons = []
    for item in ITEMS:
        for cohort, _ in COHORTS:
            for scenario in public["execution"]["scenarios"]:
                group = [row for row in rows if row["item"] == item and row["cohort"] == cohort
                         and row["scenario"] == scenario]
                by_role = {row["role"]: row for row in group}
                require(set(by_role) == {"deployed", "information"}, "comparison roles differ")
                comparisons.append({"item": item, "cohort": cohort, "scenario": scenario,
                    "base": by_role["deployed"]["metrics"],
                    "candidate": by_role["information"]["metrics"],
                    "annual_return_gap": by_role["information"]["metrics"]["annual_return"]
                                         - by_role["deployed"]["metrics"]["annual_return"]})
    result = {"schema": 1, "status": "completed", "economic_scope": "historical diagnostic only",
              "accounts": rows, "comparisons": comparisons,
              "cold": read_json(evidence / "cold" / "worker-summary.json"),
              "warm": read_json(evidence / "warm" / "worker-summary.json"),
              "successful_phase_timings": {
                  "cold": phase_summary(evidence / "cold" / "phase-timing.jsonl"),
                  "warm": phase_summary(evidence / "warm" / "phase-timing.jsonl"),
              }}
    interventions = attempt_root.parents[1] / "interventions.json"
    result["prior_attempts"] = read_json(interventions)["rows"] if interventions.is_file() else []
    write_json(evidence / "result.json", result)
    lines = ["# Fixed AER efficiency task", "",
             "Engineering performance evidence only. The frozen historical results do not change",
             "research conclusions, future confirmations, or deployment status.", "",
             "Provider-declared economic modules were loaded from their original SHA-addressed files;",
             "continuity runner, account runner, storage, audit, and reporting came from this checkout.", "",
             f"Cold: {result['cold']['computed_accounts']} computed / {result['cold']['reused_accounts']} reused.  ",
             f"Warm: {result['warm']['computed_accounts']} computed / {result['warm']['reused_accounts']} reused.  ",
             f"Accounts: {len(rows)}; paired comparison rows: {len(comparisons)}.", "",
             "| item | cohort | scenario | candidate annual | Base annual | gap pp |", "|---|---|---|---:|---:|---:|"]
    for row in comparisons:
        lines.append(f"| {row['item']} | {row['cohort']} | {row['scenario']} | "
                     f"{row['candidate']['annual_return']:.6%} | {row['base']['annual_return']:.6%} | "
                     f"{100*row['annual_return_gap']:+.6f} |")
    if result["prior_attempts"]:
        lines.extend(["", "## Before-task attempts", "",
                      "These failures and interventions are baseline-construction cost, not old-system runtime.", "",
                      "| attempt | status | account computations | warm started | failure |",
                      "|---|---|---:|---|---|"])
        for row in result["prior_attempts"]:
            accounts = row.get("account_computations_completed", row.get("accounts_executed", 0))
            lines.append(f"| {row['attempt']} | {row['status']} | {accounts} | "
                         f"{bool(row.get('warm_started', False))} | {row['failure']} |")
    (evidence / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return result


def recover_cold(args):
    """Accept a fully computed/audited cold phase stopped by optional telemetry."""
    evidence = args.attempt_root / "evidence"
    phase_root = evidence / "cold"
    recovery_root = evidence / "recovery"
    require(phase_root.is_dir() and not recovery_root.exists(),
            "cold recovery requires one existing phase and a fresh recovery directory")
    recovery_root.mkdir(parents=True)
    shutil.copyfile(args.protocol, recovery_root / "protocol.json")
    shutil.copyfile(Path(__file__).resolve(), recovery_root / "driver.py")
    interventions = args.output_root / "interventions.json"
    if interventions.is_file():
        shutil.copyfile(interventions, recovery_root / "interventions-before-resume.json")
    timer = ResearchTiming(recovery_root / "phase-timing.jsonl",
                           run_id=f"{args.run_id}-cold-recovery", lane="adaptive_etf_rotation")
    timer.start_task()
    public, prepared, patches = prepare_workload(
        args.protocol, args.input_root, args.artifact_root, timer)
    records = read_json(phase_root / "accounts.json")
    require(len(records) == public["workload"]["account_tasks"],
            "completed cold account index is incomplete")
    original_spans = finished_spans(phase_root / "phase-timing.jsonl")
    completed = {row["phase"]: row for row in original_spans
                 if row.get("parent_span_id") is None and row.get("status") == "completed"}
    require(completed.get("account_execution", {}).get("counters", {}).get("account_tasks")
            == public["workload"]["account_tasks"], "original cold account stage was incomplete")
    require(completed.get("account_audit_readback", {}).get("counters", {}).get("exact_reference_matches")
            == public["workload"]["account_tasks"], "original cold reference audit was incomplete")
    store = RunStore(phase_root / "run")
    reference_store = RunStore(args.artifact_root / public["reference"]["run_path"])
    refs = reference_rows(public, args.artifact_root)
    expected = []
    try:
        with timer.stage("recovered_account_audit_readback",
                         reason="revalidate completed cold phase after optional telemetry failure") as counters:
            normalized, table_count = 0, 0
            for spec, request, base, candidate in prepared:
                for cohort, begin in COHORTS:
                    roles = {"deployed": subset(base, begin), "information": subset(candidate, begin)}
                    for scenario, values in public["execution"]["scenarios"].items():
                        cost, delay = values["cost_multiple"], values["delay_sessions"]
                        for role, item in roles.items():
                            provider = spec["providers"][role]
                            identity = account_request(request, provider, item, cost, delay)
                            expected.append((spec["item"], cohort, scenario, role, identity, item, cost))
            require(len(expected) == len(records), "recovered cold order differs")
            for record, row in zip(records, expected, strict=True):
                item_name, cohort, scenario, role, identity, item, cost = row
                require({key: record[key] for key in ["item", "cohort", "scenario", "role"]}
                        == {"item": item_name, "cohort": cohort, "scenario": scenario, "role": role},
                        "recovered cold record order differs")
                account_id = canonical_hash(identity)
                require(record["account"]["account_id"] == account_id,
                        "recovered cold account identity differs")
                current, manifest = store.load_account(account_id, identity, required=True)
                audit = item["adapter"].audit(current, item["targets"], cost)
                require(audit.get("status") == "passed", "recovered cold current audit failed")
                old_ref = refs[(item_name, cohort, scenario, role)]["account"]
                old, _ = reference_store.load_account(old_ref["account_id"], old_ref["identity"], required=True)
                normalized += compare_tables(current, old, "/".join([item_name, cohort, scenario, role]),
                                             identity_ids=(account_id, old_ref["account_id"]))
                table_count += len(manifest["tables"])
            counters.update(accounts=len(records), tables=table_count, exact_reference_matches=len(records),
                            identity_columns_validated_and_mapped=normalized)
        event_rows = [json.loads(line) for line in (store.root / "events.jsonl").read_text(
            encoding="utf-8").splitlines()]
        replay_events = [row for row in event_rows
                         if row.get("phase") == "completed" and row.get("stage") == "account_replay_and_audit"]
        require(len(replay_events) == public["workload"]["account_tasks"],
                "recovered cold replay count differs")
        timer.finish_task("completed")
        summary = {"schema": 1, "run_id": args.run_id, "mode": "cold", "status": "completed_recovered",
                   "original_worker_status": "failed_after_all_required_account_and_audit_stages",
                   "finished_at": utcnow(), "runtime_sha256": canonical_hash(runtime_identity()),
                   "environment": environment_identity(), "account_tasks": len(records),
                   "unique_accounts": len({row["account"]["account_id"] for row in records}),
                   "computed_accounts": len(records), "reused_accounts": 0,
                   "replay_events": len(replay_events),
                   "memory": {"peak_working_set_bytes": None, "private_usage_bytes": None,
                              "scope": "unavailable after original worker exited on optional observer failure"},
                   "reference_identity_columns_validated_and_mapped": normalized,
                   "module_receipt": module_receipt([row[0] for row in prepared]),
                   "original_phase_timing": ref(phase_root / "phase-timing.jsonl"),
                   "recovery_phase_timing": ref(recovery_root / "phase-timing.jsonl")}
        write_json(phase_root / "worker-summary.json", summary)
        return public, summary
    finally:
        storage, actual, storage_snapshot, actual_snapshot = patches
        storage.Snapshot, actual.Snapshot = storage_snapshot, actual_snapshot


def run_child(args, mode, timer):
    command = [sys.executable, "-B", str(Path(__file__).resolve()), "worker",
               "--mode", mode, "--run-id", args.run_id,
               "--attempt-root", str(args.attempt_root), "--protocol", str(args.protocol),
               "--input-root", str(args.input_root), "--artifact-root", str(args.artifact_root)]
    with timer.stage(f"{mode}_worker", reason="fresh process; includes equal input verification") as counters:
        completed = subprocess.run(command, cwd=Path(__file__).resolve().parents[1], check=False)
        counters.update(exit_code=completed.returncode)
        require(completed.returncode == 0, f"{mode} worker failed")


def archive_and_publish(args, timer, public, result):
    evidence = args.attempt_root / "evidence"
    central = CentralStore()
    with timer.stage("nas_freeze", reason="content-addressed evidence archive") as counters:
        bundle = central.freeze_tree(evidence)
        counters.update(files=len(read_json(evidence / "artifact_bundle.json")["files"]),
                        bytes=sum(path.stat().st_size for path in evidence.rglob("*") if path.is_file()))
    with timer.stage("nas_readback", reason="full restored-tree byte verification") as counters:
        destination = args.attempt_root / "nas-readback"
        restored = central.restore_tree(bundle["sha256"], destination)
        original = {path.relative_to(evidence).as_posix(): file_hash(path) for path in evidence.rglob("*")
                    if path.is_file() and path.name != "artifact_bundle.json"}
        copied = {path.relative_to(destination).as_posix(): file_hash(path) for path in destination.rglob("*")
                  if path.is_file()}
        require(original == copied, "NAS restored tree differs")
        counters.update(files=len(copied), bytes=sum(path.stat().st_size for path in destination.rglob("*")
                                                    if path.is_file()))
        resolved_destination, resolved_attempt = destination.resolve(), args.attempt_root.resolve()
        require(resolved_destination != Path(resolved_destination.anchor)
                and resolved_attempt in resolved_destination.parents,
                "NAS readback cleanup target leaves the current attempt")
        shutil.rmtree(destination)
    body = {"schema": 1, "kind": "engineering_performance_baseline",
            "record_key": args.operational_key, "run_id": args.run_id,
            "lane_context": public["lane"], "economic_trial_created": False,
            "commit": git_commit(Path(__file__).resolve().parents[1]),
            "protocol": ref(args.protocol), "driver": ref(__file__), "evidence_bundle": bundle,
            "account_tasks": result["cold"]["account_tasks"],
            "cold_computed": result["cold"]["computed_accounts"],
            "warm_reused": result["warm"]["reused_accounts"],
            "status": "completed", "recorded_at": utcnow(),
            "limitations": ["single measured task; no P95 or throughput claim",
                            "historically viewed data; no deployment inference"]}
    with timer.stage("operational_review", reason="cross-lane record; no lane stream event") as counters:
        revision = central.put("operational_review", args.operational_key, body)
        readback, actual_revision = central.get("operational_review", args.operational_key)
        require(readback == body and actual_revision == revision, "operational review readback differs")
        counters.update(revision=revision)
    receipt = {"record_kind": "operational_review", "record_key": args.operational_key,
               "revision": revision, "archive": bundle, "body": body}
    write_json(args.attempt_root / "operational-review-receipt.json", receipt)
    return receipt


def run_orchestrator(args):
    require(not args.attempt_root.exists(), "attempt root must be fresh")
    args.attempt_root.mkdir(parents=True)
    task_log = args.attempt_root / "orchestration-timing.jsonl"
    timer = ResearchTiming(task_log, run_id=args.run_id, lane="adaptive_etf_rotation")
    timer.start_task()
    public = read_json(args.protocol)
    try:
        (args.attempt_root / "evidence").mkdir()
        shutil.copyfile(args.protocol, args.attempt_root / "evidence" / "protocol.json")
        shutil.copyfile(Path(__file__).resolve(), args.attempt_root / "evidence" / "driver.py")
        run_child(args, "cold", timer)
        run_child(args, "warm", timer)
        with timer.stage("report", reason="one automatic engineering report") as counters:
            result = make_report(args.attempt_root, public)
            counters.update(accounts=len(result["accounts"]), comparisons=len(result["comparisons"]))
        receipt = archive_and_publish(args, timer, public, result)
        task_events_before_finish = task_log.read_text(encoding="utf-8").splitlines()
        summary = {"schema": 1, "run_id": args.run_id, "status": "completed",
                   "commit": git_commit(Path(__file__).resolve().parents[1]),
                   "protocol": ref(args.protocol), "driver": ref(__file__),
                   "archive": receipt["archive"], "operational_review": {
                       "key": receipt["record_key"], "revision": receipt["revision"]},
                   "cold": result["cold"], "warm": result["warm"],
                   "task_event_rows_before_finish": len(task_events_before_finish),
                   "finished_at": utcnow()}
        write_json(args.output_root / "summary.json", summary)
        timer.finish_task("completed")
        events = [json.loads(line) for line in task_log.read_text(encoding="utf-8").splitlines()]
        finished = next(row for row in reversed(events) if row.get("event") == "task_finished")
        summary["task_wall_seconds"] = finished["wall_seconds"]
        summary["task_timing"] = ref(task_log)
        write_json(args.output_root / "summary.json", summary)
    except BaseException as exc:
        write_json(args.output_root / "failure.json", {"status": "failed", "at": utcnow(),
                                                        "type": type(exc).__name__, "error": str(exc),
                                                        "attempt": str(args.attempt_root)})
        raise


def finish_lifecycle_clock(output_root):
    """Finish an optional externally-started end-to-end construction clock."""
    path = output_root / "task-timing.jsonl"
    if not path.is_file():
        return None
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    starts = [row for row in rows if row.get("event") == "task_started"]
    finished_ids = {row["run_id"] for row in rows if row.get("event") == "task_finished"}
    unfinished = [row for row in starts if row["run_id"] not in finished_ids]
    require(len(unfinished) <= 1, "ambiguous lifecycle task clocks")
    if not unfinished:
        return ref(path)
    timer = ResearchTiming(path, run_id=unfinished[0]["run_id"], lane="adaptive_etf_rotation")
    timer.finish_task("completed")
    return ref(path)


def run_resume(args):
    require(args.attempt_root.is_dir(), "resume attempt does not exist")
    require(not (args.attempt_root / "evidence" / "warm").exists(),
            "resume warm phase must be fresh")
    stale_failure = args.output_root / "failure.json"
    if stale_failure.is_file():
        shutil.copyfile(stale_failure, args.attempt_root / "orchestrator-failure-before-recovery.json")
        stale_failure.unlink()
    timing_path = args.attempt_root / "recovery-orchestration-timing.jsonl"
    timer = ResearchTiming(timing_path, run_id=args.run_id, lane="adaptive_etf_rotation")
    timer.start_task()
    try:
        public, cold = recover_cold(args)
        run_child(args, "warm", timer)
        with timer.stage("report", reason="one automatic engineering report") as counters:
            result = make_report(args.attempt_root, public)
            counters.update(accounts=len(result["accounts"]), comparisons=len(result["comparisons"]))
        receipt = archive_and_publish(args, timer, public, result)
        timer.finish_task("completed")
        orchestration_events = [json.loads(line) for line in timing_path.read_text(encoding="utf-8").splitlines()]
        orchestration_finish = next(row for row in reversed(orchestration_events)
                                    if row.get("event") == "task_finished")
        lifecycle = finish_lifecycle_clock(args.output_root)
        summary = {"schema": 1, "run_id": args.run_id, "status": "completed_with_recovered_cold",
                   "commit": git_commit(Path(__file__).resolve().parents[1]),
                   "protocol": ref(args.protocol), "driver": ref(__file__),
                   "archive": receipt["archive"], "operational_review": {
                       "key": receipt["record_key"], "revision": receipt["revision"]},
                   "cold": cold, "warm": result["warm"],
                   "recovery_orchestration_wall_seconds": orchestration_finish["wall_seconds"],
                   "recovery_orchestration_timing": ref(timing_path),
                   "lifecycle_timing": lifecycle,
                   "comparability": "No strict end-to-end run wall time: cold completed in the original worker and warm/report/archive completed in recovery. Compare the separately recorded equal-scope phases.",
                   "finished_at": utcnow()}
        write_json(args.output_root / "summary.json", summary)
    except BaseException as exc:
        write_json(args.output_root / "failure.json", {"status": "failed", "at": utcnow(),
                                                        "type": type(exc).__name__, "error": str(exc),
                                                        "attempt": str(args.attempt_root),
                                                        "mode": "resume"})
        raise


def parse_args():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ["run", "resume", "worker"]:
        item = sub.add_parser(name)
        item.add_argument("--run-id", required=True)
        item.add_argument("--attempt-root", type=Path, required=True)
        item.add_argument("--protocol", type=Path, required=True)
        item.add_argument("--input-root", type=Path, required=True)
        item.add_argument("--artifact-root", type=Path, required=True)
        if name in {"run", "resume"}:
            item.add_argument("--output-root", type=Path, required=True)
            item.add_argument("--operational-key", required=True)
        else:
            item.add_argument("--mode", choices=["cold", "warm"], required=True)
    result = parser.parse_args()
    for name in ["attempt_root", "protocol", "input_root", "artifact_root"]:
        setattr(result, name, getattr(result, name).resolve())
    if result.action in {"run", "resume"}:
        result.output_root = result.output_root.resolve()
    return result


if __name__ == "__main__":
    arguments = parse_args()
    if arguments.action == "run":
        run_orchestrator(arguments)
    elif arguments.action == "resume":
        run_resume(arguments)
    else:
        run_worker(arguments)
