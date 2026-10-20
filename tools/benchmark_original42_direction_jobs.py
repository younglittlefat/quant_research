"""UNEXECUTED preregistration: one full2025 Original42 cohort per A/B arm.
14 original direction jobs, each containing normal/cost/delay. No bundle job.
No ledger, research Source admission, or financial coverage is generated.
"""
import argparse
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import importlib.util
from importlib.machinery import SourceFileLoader
import json
import os
from pathlib import Path
import statistics
import sys
import time
import traceback

import numpy as np
import pandas as pd
from quant_research.adapters.storage import RunStore, file_hash, json_value, read_json, write_json
from quant_research.core.experiment import canonical_hash
from quant_research.continuity.contracts import runtime_identity, environment_identity
from quant_research.continuity.execution import prepare, provider_scope
from quant_research.continuity.provider_pool import ProviderPool, _engineering_offline, _validate_job, derive_execution_contract
from quant_research.runner import account_identity, execute_account

WORKSPACE = Path("D:/git/quant-research")

def ref(path):
    path = Path(path).absolute()
    return {"path": str(path), "sha256": file_hash(path), "bytes": path.stat().st_size}

def exact(r):
    p = Path(r["path"])
    if set(r) != {"path", "sha256", "bytes"} or p.stat().st_size != r["bytes"] or file_hash(p) != r["sha256"]:
        raise ValueError("immutable input changed: " + str(p))
    return p

def save(path, value):
    if Path(path).exists():
        raise FileExistsError(path)
    write_json(path, value)
    return ref(path)

def read(r):
    return read_json(exact(r))

def need(condition, message):
    if not condition:
        raise ValueError(message)

def unique(refs):
    out = {}
    for r in refs:
        exact(r)
        key = str(Path(r["path"]).absolute()).casefold()
        need(key not in out or out[key] == r, "conflicting finite input pin")
        out[key] = r
    return list(out.values())

def load(r, name):
    need(name != "quant_research" and not name.startswith("quant_research."), "runtime modules must use normal installed Main import")
    p = exact(r)
    spec = importlib.util.spec_from_file_location(name, p, loader=SourceFileLoader(name, str(p)))
    module = importlib.util.module_from_spec(spec); sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

def verify_installed_runtime(helper, installed_runtime_manifest_ref):
    need(Path(__file__).resolve(strict=True).is_relative_to(WORKSPACE.resolve(strict=True)), "case14 harness must itself be installed inside Main")
    actual = helper.installed_runtime(installed_runtime_manifest_ref)
    need(ProviderPool is actual["modules"]["pool"].ProviderPool and
         derive_execution_contract is actual["modules"]["pool"].derive_execution_contract and
         prepare is actual["modules"]["execution"].prepare, "harness is not bound to actual normal-import Main runtime")
    return actual

def _economic(identity):
    # This is the ONLY field changed for the explicit engineering continuity NI.
    return {k: v for k, v in identity.items() if k != "computation_files"}

def request(protocol):
    return {"lane": "trend_following", "window": {"start": "2025-01-02", "end": "2025-12-31"},
        "execution": {"initial_cash": 100000.}, "constraints": {"max_gross": 1.},
        "mandate": {"purpose": "engineering_fixture"}, "runtime": protocol["runtime"],
        "environment": protocol["environment"], "require_dependency_modules": True}

def prepare_original(provider, req):
    with _engineering_offline(), provider_scope():
        return prepare(provider, req, WORKSPACE)

def _protocol(root, inputs_ref, installed_runtime_manifest_ref):
    m = read(inputs_ref)
    need(m["installed_runtime_manifest_ref"] == installed_runtime_manifest_ref, "input/runtime manifest differs")
    need(len(m["cases"]) == 14 and m["logical_jobs_per_cohort"] == 14 and m["logical_scenario_slots_per_cohort"] == 42, "complete14-direction input required")
    protocol = {"schema": "Original42_14_direction_jobs_six_pair_AB_protocol_v2_installed_Main",
        "frozen_at_utc": datetime.now(timezone.utc).isoformat(), "harness_ref": ref(__file__),
        "bridge_ref": m["bridge_ref"], "inputs_ref": inputs_ref,
        "installed_runtime_manifest_ref": installed_runtime_manifest_ref, "runtime_overlay": False,
        "runtime": runtime_identity(), "environment": environment_identity(),
        "direction_order": m["direction_order"], "pairs": 6, "order": ["AB", "BA", "AB", "BA", "AB", "BA"],
        "cohorts_per_arm_observation": 1, "jobs_per_arm": 14, "scenarios_per_job": 3,
        "total_AB_cohorts": 12, "total_AB_jobs": 168, "logical_AB_role_scenario_slots": 504,
        "oracle_logical_accounts": 42, "A": "14 fresh spawn executors, one original direction job each, serial; 3 original scenarios inside job",
        "B": "one persistent spawned executor for the same14 ordered jobs, at most3 workers; no direction split",
        "execution_models": "actual exact derive_execution_contract JSON groups, not labels or a presumed group count",
        "compute_gate": {"stage": "compute", "separate_arm_model_groups": True, "fixed_baseline_first_successes": 5,
            "monitor_window": 5, "two_consecutive_slow_windows_multiple": 1.2,
            "no_extra_calibration_jobs": True, "bounded_pilot": "entire12-cohort experiment; gate reserve uses pilot only until its own fixed baseline exists"},
        "acceptance": {"median_paired_speedup_at_least": 1.20, "bootstrap95_lower_above": 1., "B_p90_at_most_A_multiple": 1.05,
            "paired_blocks": 6, "resamples": 10000, "seed": 20261020},
        "arm_wall_includes": ["all frozen cohort input bytes SHA", "Pool validation, gate reservations and observations", "direction prepare/original preflight", "spawn/startup", "all original account replay or declared saved Base materialization", "original audits", "full NAS save/readback", "independent full NI/all-table exact comparison and parent original audit", "all executor exits", "reload all42 logical role books", "rebuild36 original pairs and18 combined gates including original normal block evidence", "closure NAS write/readback and exact oracle comparison", "saved compute-gate state readback"],
        "separate_not_arm_wall": ["immutable input restoration/materialization", "one-time original42 oracle", "protocol/job/profile JSON construction", "final six-pair bootstrap summary", "outer orchestration/import and human wait"],
        "computation_mode": "continuity", "computation_files": "current runtime plus canonical_hash(explicit engineering direction provider)",
        "old_Pure_IDs": None, "old_Pure_ID_claim": False,
        "NI_correctness": "all non-computation fields exact against same original native constructor NI before adding non-NI execution_rules; independent A/B full NI exact with oracle",
        "alias_policy": "count actual full-NI hashes, never assume42 unique; RunStore reuse only exact identity; no shared computed account cache across jobs/arms",
        "Base": "three original saved8-table materializations and original audit, no new Base calculation",
        "Source_restrictions_unchanged": True, "research_financial_coverage_added": 0, "new_research_permission": False,
        "other_windows": "only full cash_start_2025 allowed; every other window STOP; no cropping",
        "global_research_speedup_claim": False, "human_seconds": None}
    return protocol, save(root / "protocol.json", protocol)

def prepare_oracles(root, inputs_ref, installed_runtime_manifest_ref):
    m = read(inputs_ref); helper = load(m["bridge_ref"], "_case14_direction_provider_" + m["bridge_ref"]["sha256"])
    verify_installed_runtime(helper, installed_runtime_manifest_ref)
    protocol, protocol_ref = _protocol(root, inputs_ref, installed_runtime_manifest_ref)  # BEFORE any account replay.
    need(m["direction_order"] == helper.DIRECTIONS, "14 original direction order mismatch")
    begin = time.perf_counter(); templates = []; contracts = {}; oracles = {}; ni_rows = []
    for case in m["cases"]:
        direction = case["original_direction"]
        provider = {"entrypoint": m["bridge_ref"], "function": "prepare", "dependencies": [],
            "config": {"case_id": case["case_id"], "original_direction": direction, "inputs_manifest_ref": inputs_ref}}
        req = request(protocol); req["constraints"]["assets"] = case["assets"]
        p = prepare_original(provider, req)
        need(type(p["adapter"]).__name__ == ("PeriodTrend" if direction == "base" else "HistoricalPublicAccount"), "bundle/wrong actual class")
        scenarios = deepcopy(helper.SCENARIOS)
        for s in scenarios:
            identity = json_value(account_identity(p["adapter"], p["targets"], p["details"], cost=s["cost"], delay=s["delay"], withdrawal=False,
                computation_files={**protocol["runtime"], "provider": canonical_hash(provider)}))
            need(_economic(identity) == _economic(p["raw_original_full_NI"][s["name"]]), "original economic NI fields differ")
            s["expected_identity"] = identity
            ni_rows.append({"direction": direction, "scenario": s["name"], "full_engineering_NI_sha256": canonical_hash(identity),
                "raw_original_NI_sha256": canonical_hash(p["raw_original_full_NI"][s["name"]]), "raw_original_NI": p["raw_original_full_NI"][s["name"]],
                "full_engineering_NI": identity, "old_Pure_id": None, "saved_Base_materialization": direction == "base"})
        j = {"schema": "provider_pool_job_v1", "job_id": "oracle-" + direction, "cell_id": "engineering:Original42:oracle:" + direction,
            "model_key": "pending", "lane": "trend_following", "provider": provider, "provider_sha256": canonical_hash(provider),
            "request": req, "selection": None, "scenarios": scenarios, "computation_mode": "continuity",
            "financial_contract_sha256": None, "input_refs": unique([*p["source_refs"], inputs_ref, m["bridge_ref"]])}
        j["financial_contract_sha256"] = canonical_hash({k: j[k] for k in ("provider", "request", "selection", "scenarios", "computation_mode")})
        contract = json_value(derive_execution_contract(p, j, ["execution_rules"]))
        model = "model_" + canonical_hash(contract)[:24]; j["model_key"] = model
        need(model not in contracts or contracts[model] == contract, "execution contract hash collision")
        contracts[model] = contract
        _validate_job(j, {"purpose": "engineering_fixture", "runtime": protocol["runtime"], "environment": protocol["environment"],
            "approved_models": {model: {"lane": j["lane"], "execution_contract": contract}}},
            {"provider_sha256": [j["provider_sha256"]], "financial_contract_sha256": [j["financial_contract_sha256"]]}, rehash_inputs=True)
        store = RunStore(root / "oracles" / direction); accounts = {}; started = time.perf_counter()
        with _engineering_offline():
            for s in scenarios:
                identity = s["expected_identity"]
                _, accounts[s["name"]] = execute_account(p["adapter"], store, store, canonical_hash(identity), identity, p["targets"], p["details"],
                    cost=s["cost"], delay=s["delay"], withdrawal=False)
                need(accounts[s["name"]]["audit"].get("status") == "passed", "original oracle audit failed")
        oracles[direction] = save(store.root / "oracle.json", {"direction": direction, "model_key": model, "root": str(store.root),
            "accounts": accounts, "input_refs": j["input_refs"], "wall_seconds": time.perf_counter() - started,
            "saved_Base_materialization": direction == "base", "new_research_account": False})
        templates.append(j)
        print(json.dumps({"event": "original_direction_oracle_complete", "direction": direction, "model_key": model}), flush=True)
    need([j["provider"]["config"]["original_direction"] for j in templates] == helper.DIRECTIONS, "cohort role order changed")
    witnesses_ref = save(root / "NI-and-alias-witnesses.json", {"logical_slots": 42, "full_NI_unique": len({r["full_engineering_NI_sha256"] for r in ni_rows}),
        "raw_original_NI_unique": len({r["raw_original_NI_sha256"] for r in ni_rows}), "rows": ni_rows,
        "old_Pure_ids_unavailable_not_fabricated": True, "economic_NI_comparison_excludes_only": ["computation_files"]})
    cohort_oracle = cohort_closure(helper, inputs_ref, oracles, root / "oracle-cohort-closure.json")
    return save(root / "preparation.json", {"protocol_ref": protocol_ref, "inputs_ref": inputs_ref, "templates": templates,
        "execution_contracts": contracts, "oracles": oracles, "cohort_oracle_ref": cohort_oracle, "NI_witness_ref": witnesses_ref,
        "model_direction_mapping": {model: [j["provider"]["config"]["original_direction"] for j in templates if j["model_key"] == model] for model in contracts},
        "preparation_and_oracle_wall_seconds": time.perf_counter() - begin})

def cohort_closure(helper, inputs_ref, accounts_by_direction, path, expected=None):
    books = {s["name"]: {} for s in helper.SCENARIOS}; source_refs = []; identities = []
    for direction in helper.DIRECTIONS:
        r = accounts_by_direction[direction]; saved = read(r); source_refs.append(r)
        store = RunStore(saved["root"])
        for s in helper.SCENARIOS:
            a = saved["accounts"][s["name"]]
            need(a["audit"].get("status") == "passed", "persisted original audit failed")
            need(file_hash(store.root / "accounts" / a["account_id"] / "manifest.json") == a["manifest_sha256"], "cohort account manifest changed")
            tables, _ = store.load_account(a["account_id"], a["identity"], required=True)
            need(set(tables) == set(("daily_account", "fills", "positions", "targets", "corporate_actions", "decisions", "execution_contract", "daily_equity")), "all original8 tables required")
            books[s["name"]][direction] = tables
            identities.append({"direction": direction, "scenario": s["name"], "NI": canonical_hash(a["identity"]), "audit": a["audit"], "manifest_sha256": a["manifest_sha256"]})
    with _engineering_offline():
        compared = helper.rebuild_original_comparisons(books, inputs_ref)
    body = {s: {name: json_value(df.to_dict("records")) for name, df in rows.items()} for s, rows in compared.items()}
    need(sum(len(v["pairs"]) for v in body.values()) == 36 and sum(len(v["gates"]) for v in body.values()) == 18, "original36pairs/18combined gate checks incomplete")
    # Includes the original normal bootstrap evidence and every original gate
    # result even when scientifically failed; original scientific failure is not
    # turned into performance correctness failure or claimed research admission.
    value = {"schema": "Original42_engineering_cohort_closure_v1", "directions": helper.DIRECTIONS,
        "logical_slots": 42, "distinct_full_NI": len({a["NI"] for a in identities}), "identity_audit_manifest_witness": identities,
        "original_pairs_and_gates": body, "original_pair_slots": 36, "combined_gate_slots": 18,
        "source_references": source_refs, "research_closure": False, "research_coverage_added": 0}
    if expected is not None:
        wanted = read(expected)
        for k in ("directions", "logical_slots", "distinct_full_NI", "identity_audit_manifest_witness", "original_pairs_and_gates", "original_pair_slots", "combined_gate_slots"):
            need(json_value(value[k]) == json_value(wanted[k]), "original cohort closure differs: " + k)
    r = save(path, value)
    need(read(r) == json_value(value), "cohort closure NAS readback differs")
    return r

def make_profiles(root, preparation, protocol):
    templates = preparation["templates"]; profiles = {}
    models = {k: {"lane": "trend_following", "execution_contract": v} for k, v in preparation["execution_contracts"].items()}
    auth = {k: {"provider_sha256": sorted({j["provider_sha256"] for j in templates if j["model_key"] == k}),
        "financial_contract_sha256": sorted({j["financial_contract_sha256"] for j in templates if j["model_key"] == k})} for k in models}
    for arm in "AB":
        bound = 1 if arm == "A" else 3
        core = {"schema": "provider_pool_execution_v2", "purpose": "engineering_fixture", "runtime": protocol["runtime"],
            "environment": protocol["environment"], "max_workers": bound, "approved_models": models}
        cr = save(root / ("execution-" + arm + ".json"), core); groups = {}
        for model in models:
            comparable = "Original42-case14-" + arm + "-" + model
            acceptance = {"schema": "performance_gate_acceptance_v1", "lane": "trend_following", "comparable_key": comparable,
                "stage": "compute", "entry_version": cr["sha256"], "max_inflight": bound, "status": "passed", "correctness_passed": True,
                "parallel_pilot": arm == "B", "scope": "bounded6-pair offline Original42 engineering only, no research authority",
                "financial_oracle_ref": preparation["cohort_oracle_ref"], "protocol_ref": preparation["protocol_ref"]}
            groups[model] = {"lane": "trend_following", "comparable_key": comparable, "stage": "compute",
                "acceptance_ref": save(root / "acceptances" / (arm + "-" + model + ".json"), acceptance), "baseline_ref": None}
        profiles[arm] = save(root / ("profile-" + arm + ".json"), {"schema": "provider_pool_profile_v2", "execution_ref": cr,
            "gate_root": str(root / ("gates-" + arm)), "groups": groups, "output_root": str(root / ("computed-" + arm)),
            "parent_writer_authority_ref": None, "authorizations": auth})
    return profiles

def validator(prepared_by_direction, oracle_refs, jobs_to_direction):
    def validate(outcome):
        actual = read(outcome["result_ref"]); direction = jobs_to_direction[actual["job_id"]]
        oracle = read(oracle_refs[direction]); p = prepared_by_direction[direction]
        source = RunStore(Path(outcome["result_ref"]["path"]).parent); expected = RunStore(oracle["root"])
        need(set(actual["accounts"]) == set(oracle["accounts"]) == {"normal", "cost", "delay"}, "all original3 scenarios required")
        tables_checked = rows = 0
        for name, account in actual["accounts"].items():
            old = oracle["accounts"][name]
            for k in ("account_id", "identity", "audit", "manifest_sha256"):
                need(json_value(account[k]) == json_value(old[k]), "full original saved " + k + " differs")
            need(account["audit"].get("status") == "passed", "matching failed audit not accepted")
            for store, a in ((source, account), (expected, old)):
                need(file_hash(store.root / "accounts" / a["account_id"] / "manifest.json") == a["manifest_sha256"], "physical manifest changed")
            x, _ = source.load_account(account["account_id"], account["identity"], required=True)
            y, _ = expected.load_account(old["account_id"], old["identity"], required=True)
            need(x.keys() == y.keys(), "complete original table inventory differs")
            for key in x:
                pd.testing.assert_frame_equal(x[key], y[key], check_exact=True)
                tables_checked += 1; rows += len(x[key])
            # Independent parent invokes the actual original audit, not a bundle audit.
            audit = p["adapter"].audit(x, p["targets"], cost=account["identity"]["cost"])
            need(audit.get("status") == "passed", "original parent audit failed")
            need(account["cache_origin"] != "shared", "cross-job/arm shared computed cache forbidden")
        proof = save(source.root / "independent-full-NI-all-table-validation.json", {"status": "passed", "direction": direction,
            "oracle_ref": oracle_refs[direction], "result_ref": outcome["result_ref"], "all_table_exact_slots": tables_checked,
            "all_row_exact_slots": rows, "parent_original_audit_passed": True})
        return {"correctness_passed": True, "observation_complete": True, "validation_ref": proof}
    return validate

def gate_snapshot(pool, profile, path):
    result = {}
    for model, group in profile["groups"].items():
        folder = pool.gate._folder(group["lane"], group["comparable_key"])
        # Already-closed local/NAS gate state, not a new production API call.
        state = pool.gate._load(folder)["state"]
        result[model] = {"state_ref": ref(folder / "state.json"), "successful_cells": state["successful_cells"],
            "fixed_baseline": state["baseline"], "complete_monitoring_windows": state["window_count"],
            "window_pending_count": len(state["window_pending"]), "baseline_pending_count": len(state["baseline_pending"]),
            "failed_attempts": state["failed_attempts"], "unknown_attempts": state["unknown_attempts"], "pending_count": len(state["pending"]), "block": state["block"],
            "two_complete_monitoring_windows_observed": state["window_count"] >= 2}
    return save(path, result)

def run_experiment(root, installed_runtime_manifest_ref):
    prep_ref = ref(root / "preparation.json"); prep = read(prep_ref); protocol = read(prep["protocol_ref"])
    need(protocol["runtime"] == runtime_identity() and protocol["environment"] == environment_identity() and protocol["harness_ref"] == ref(__file__), "preregistered runtime/environment/harness changed")
    inputs = read(prep["inputs_ref"]); helper = load(inputs["bridge_ref"], "_case14_direction_provider_" + inputs["bridge_ref"]["sha256"])
    need(protocol["installed_runtime_manifest_ref"] == inputs["installed_runtime_manifest_ref"] == installed_runtime_manifest_ref, "frozen runtime manifest changed")
    verify_installed_runtime(helper, installed_runtime_manifest_ref)
    profiles = make_profiles(root, prep, protocol)
    # Parent audit constructors prepared once, separately recorded, outside arms.
    t0 = time.perf_counter()
    natives = {j["provider"]["config"]["original_direction"]: prepare_original(j["provider"], j["request"]) for j in prep["templates"]}
    save(root / "parent-audit-prepare-clock.json", {"wall_seconds": time.perf_counter() - t0, "inside_arm_wall": False, "human_seconds": None})
    pairs = []; gate_refs = []
    for pair, order in enumerate(protocol["order"]):
        row = {"pair": pair, "order": order, "arms": {}}
        for arm in order:
            prefix = "pair" + str(pair) + "-" + arm; jobs = []; job_direction = {}; result_accounts = {}
            for template in prep["templates"]:
                direction = template["provider"]["config"]["original_direction"]
                identifier = prefix + "-" + direction
                job = {**template, "job_id": identifier, "cell_id": "engineering:" + identifier + ":same-original-cohort"}
                jobs.append(save(root / "jobs" / (identifier + ".json"), job)); job_direction[identifier] = direction
            validate = validator(natives, prep["oracles"], job_direction)
            started_at = datetime.now(timezone.utc).isoformat(); started = time.perf_counter(); status = "failed"
            try:
                # Every byte of the full finite cohort is independently hashed in
                # EACH arm. Workers additionally hash only their own direction closure.
                for r in unique([*inputs["source_refs"], prep["inputs_ref"], protocol["bridge_ref"], protocol["harness_ref"]]):
                    pass
                pool = ProviderPool(profiles[arm], WORKSPACE, fresh=arm == "A")
                result = pool.run(jobs, validate=validate, pilot=True)
                need(result["submitted"] == result["requested"] == 14 and not result.get("dispatch_stopped_reason") and
                    all(r["status"] == "completed" and r["gate_decision"]["allowed"] for r in result["results"]), "finite cohort stopped; drain complete, no retry")
                # Pool.run has exited every executor before this closure begins.
                for outcome in result["results"]:
                    saved = read(outcome["result_ref"]); direction = job_direction[saved["job_id"]]
                    result_accounts[direction] = save(root / "cohort-role-receipts" / (prefix + "-" + direction + ".json"),
                        {"root": str(Path(outcome["result_ref"]["path"]).parent), "accounts": saved["accounts"], "result_ref": outcome["result_ref"]})
                closure = cohort_closure(helper, prep["inputs_ref"], result_accounts, root / "cohort-closures" / (prefix + ".json"), prep["cohort_oracle_ref"])
                gates = gate_snapshot(pool, read(profiles[arm]), root / "gate-snapshots" / (prefix + ".json")); gate_refs.append(gates)
                rr = save(root / "arms" / (prefix + "-pool-result.json"), result)
                need(read(rr) == json_value(result), "pool result NAS readback differs")
                status = "passed_correctness"
            finally:
                elapsed = time.perf_counter() - started
                clock = save(root / "arms" / (prefix + "-whole-cohort-clock.json"), {"status": status,
                    "started_at_utc": started_at, "finished_at_utc": datetime.now(timezone.utc).isoformat(), "wall_seconds": elapsed,
                    "CPU_seconds": None, "human_seconds": None, "includes_input_SHA_executor_exit_and_full_cohort_closure": True})
            row["arms"][arm] = {"wall_seconds": elapsed, "clock_ref": clock, "pool_result_ref": rr, "cohort_closure_ref": closure, "gate_snapshot_ref": gates}
            print(json.dumps({"event": "cohort_arm_complete", "pair": pair, "arm": arm, "wall_seconds": elapsed}), flush=True)
        row["paired_speedup"] = row["arms"]["A"]["wall_seconds"] / row["arms"]["B"]["wall_seconds"]
        pairs.append(row); save(root / "pairs" / ("pair" + str(pair) + ".json"), row)
    need(len(pairs) == 6, "not six complete paired cohorts")
    ratios = np.array([p["paired_speedup"] for p in pairs]); rng = np.random.default_rng(20261020)
    ci = np.quantile(np.median(rng.choice(ratios, (10000, 6), replace=True), axis=1), [.025, .975])
    a = [p["arms"]["A"]["wall_seconds"] for p in pairs]; b = [p["arms"]["B"]["wall_seconds"] for p in pairs]
    result = {"schema": "Original42_case14_cohort_AB_result_v1", "protocol_ref": prep["protocol_ref"], "preparation_ref": prep_ref,
        "pairs": pairs, "profiles": profiles, "model_direction_mapping": prep["model_direction_mapping"], "gate_snapshot_refs": gate_refs,
        "logical_cohorts": 12, "logical_jobs": 168, "logical_role_scenario_slots": 504,
        "oracle_full_NI_unique": read(prep["NI_witness_ref"])["full_NI_unique"], "alias_boundary": protocol["alias_policy"],
        "median_paired_speedup": float(np.median(ratios)), "paired_bootstrap95": [float(v) for v in ci],
        "A_median_seconds": statistics.median(a), "B_median_seconds": statistics.median(b),
        "A_p90_seconds": float(np.quantile(a, .9)), "B_p90_seconds": float(np.quantile(b, .9)),
        "performance_passed": bool(np.median(ratios) >= 1.20 and ci[0] > 1. and np.quantile(b, .9) <= 1.05 * np.quantile(a, .9)),
        "correctness_differences": 0, "research_coverage_added": 0, "global_research_speedup_claim": False,
        "finite_gate_coverage": "read actual per-model snapshots; small groups may have fewer than2 complete windows; not extrapolated"}
    return save(root / "result.json", result)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("materialize", "prepare-oracle", "run"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--bridge", type=Path)
    parser.add_argument("--inputs", type=Path)
    parser.add_argument("--installed-runtime-manifest", type=Path, required=True)
    args = parser.parse_args()
    need(Path(__file__).resolve(strict=True).is_relative_to(WORKSPACE.resolve(strict=True)), "installed Main harness required")
    installed_ref = ref(args.installed_runtime_manifest)
    need(str(args.out.absolute()).startswith("\\\\"), "NAS output only, no D fallback")
    need(os.environ.get("PYTHONHASHSEED") == "20261020" and os.environ.get("PYTHONDONTWRITEBYTECODE") == "1" and
        all(os.environ.get(k) == "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")), "exact preregistered runtime environment required")
    need(sys.flags.dont_write_bytecode and not sys.flags.optimize, "python -B, asserts active")
    if args.phase == "materialize":
        need(args.bridge is not None and not args.out.exists(), "new NAS inputs directory plus exact bridge required")
        bridge = load(ref(args.bridge), "_case14_materializer")
        verify_installed_runtime(bridge, installed_ref)
        print(json.dumps(bridge.materialize_inputs(args.out, installed_runtime_manifest_ref=installed_ref)), flush=True)
        return
    if args.phase == "prepare-oracle":
        need(args.inputs is not None and not args.out.exists(), "new NAS experiment root plus frozen inputs required")
        args.out.mkdir(parents=True)
    else:
        need((args.out / "preparation.json").is_file() and not (args.out / "profile-A.json").exists(), "complete immutable preparation and no prior run required; automatic retry forbidden")
    started = time.perf_counter(); phase_status = "failed"
    with (args.out / (args.phase + "-stdout.log")).open("x", encoding="utf-8", buffering=1) as out, (args.out / (args.phase + "-stderr.log")).open("x", encoding="utf-8", buffering=1) as err, redirect_stdout(out), redirect_stderr(err):
        try:
            r = prepare_oracles(args.out, ref(args.inputs), installed_ref) if args.phase == "prepare-oracle" else run_experiment(args.out, installed_ref)
            phase_status = "completed"; print(json.dumps({"event": phase_status, "result_ref": r}), flush=True)
        except BaseException:
            traceback.print_exc(); raise
        finally:
            save(args.out / (args.phase + "-whole-launch-clock.json"), {"phase": args.phase, "status": phase_status,
                "wall_seconds": time.perf_counter() - started, "CPU_seconds": None, "human_seconds": None,
                "finished_at_utc": datetime.now(timezone.utc).isoformat(), "no_automatic_retry": True})

if __name__ == "__main__":
    main()