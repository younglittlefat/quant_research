"""Finite agent/solo workflow experiment around the existing native executor.

No phase starts by default. Engineering replicas never touch Central or the
production performance gates. The same executor, oracle and acceptance code
serve both orchestration conditions; agent reasoning/wait/repair stays in the
outer clock rather than being mistaken for Python compute speed.
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import statistics
import sys
import time
import traceback


WORKSPACE = Path(__file__).resolve().parents[1]
MAINTENANCE = Path(r"\\fnos\backtesting_archive\quant_research\maintenance")
SOURCE = MAINTENANCE / "native-provider-execution-20261020/actual-provider-ab-final13-attempt01"
OLD14 = MAINTENANCE / "native-provider-execution-20261020/Original42-direction-final-release-ab-attempt01"
RESUME = MAINTENANCE / "native-research-resume-20261020"
ORDER = ["A1", "B1", "B2", "A2", "A3", "B3"]
MODELS = ["model_1", "model_3", "model_6", "model_7"]
CASE_IDS = [
    "stock-common19-EMN54-01-cash2020-candidate",
    "trend-framework-T42-01-candidate-nonoverlap01",
    "fire-source51-existing-original-share-exchange-factory",
    "original_AER24201_cash_start_2024",
]


def need(ok, message):
    if not ok:
        raise ValueError(message)


def utc():
    return datetime.now(timezone.utc).isoformat()


def reference(path):
    path = Path(path).resolve(strict=True)
    raw = path.read_bytes()
    return {"path": str(path), "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}


def read(path):
    return json.loads(Path(path).read_bytes())


def pinned(ref):
    actual = reference(ref["path"])
    need(actual["sha256"] == ref["sha256"] and
         ("bytes" not in ref or actual["bytes"] == ref["bytes"]), "Frozen input changed: " + ref["path"])
    return read(ref["path"])


def save(path, value):
    from quant_research.adapters.storage import json_value
    raw = json.dumps(json_value(value), ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(raw)
    return reference(path)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def protected_files():
    paths = sorted((WORKSPACE / "src/quant_research").rglob("*.py"))
    paths += sorted((WORKSPACE / "src/quant_research").rglob("*.json"))
    gate = RESUME / "performance-gates"
    paths += sorted(p for p in gate.glob("*/*") if p.name in {"state.json", "events.jsonl", "completed.jsonl"})
    return [reference(p) for p in paths]


def backend():
    import benchmark_native_providers as original
    return original


def current_oracles(root, old_protocol, old_preparation, *, resume=False):
    """Use the existing provider preparation protocol for four selected cases.

    The former experiment predates current control code. Bind current complete
    identities explicitly, and require every financial table to match the old
    oracle; never project away runtime fields to reuse an obsolete permission.
    This common engineering preparation is outside both timed conditions.
    """
    original = backend()
    from quant_research.adapters.storage import RunStore, json_value
    from quant_research.core.experiment import canonical_hash
    from quant_research.continuity.contracts import environment_identity, runtime_identity
    from quant_research.continuity.execution import prepare as prepare_provider, provider_call
    from quant_research.continuity.provider_pool import _engineering_offline, _validate_job, derive_execution_contract
    from quant_research.runner import account_identity, computation_identity, execute_account
    cases_by_id = {c["case_id"]: c for c in original._cases([Path(r["path"]) for r in old_protocol["inputs"]])}
    case_refs, oracles, witnesses = [], {}, []
    for key, case_id in zip(MODELS, CASE_IDS):
        existing = root / "current-prepared-cases" / (key + ".json")
        if existing.exists():
            need(resume, "Saved common preparation exists; explicit inspected resume required")
            prior_case = read(existing)
            oracle_ref = prior_case["oracle_ref"]
            prior_oracle = pinned(oracle_ref)
            need(prior_oracle["case_id"] == case_id and prior_case["template"]["request"]["runtime"] == runtime_identity()
                 and prior_case["template"]["request"]["environment"] == environment_identity(), "Saved current oracle identity drift")
            old_ref = old_preparation["oracles"][key]
            old_oracle = pinned(old_ref)
            current_store, old_store = RunStore(prior_oracle["root"]), RunStore(old_oracle["root"])
            table_slots = row_slots = 0
            same_ids = []
            for name, saved in prior_oracle["accounts"].items():
                previous = old_oracle["accounts"][name]
                actual_tables, _ = current_store.load_account(saved["account_id"], saved["identity"], required=True)
                old_tables, _ = old_store.load_account(previous["account_id"], previous["identity"], required=True)
                need(saved["audit"]["status"] == "passed" and actual_tables.keys() == old_tables.keys(), "Saved financial proof differs")
                for table, frame in actual_tables.items():
                    original.pd.testing.assert_frame_equal(frame, old_tables[table], check_exact=True)
                    table_slots += 1
                    row_slots += len(frame)
                same_ids.append(saved["account_id"] == previous["account_id"])
            case_refs.append(reference(existing))
            oracles[key] = oracle_ref
            witnesses.append({"case_id": case_id, "old_oracle_ref": old_ref, "current_oracle_ref": oracle_ref,
                "all_old_tables_exact": True, "table_slots": table_slots, "row_slots": row_slots,
                "scenario_account_ids_equal_to_old": same_ids, "explicit_saved_oracle_resume": True, "account_replays": 0})
            continue
        case = cases_by_id[case_id]
        cohort = case.get("cohort") if isinstance(case.get("cohort"), dict) else {}
        window = case.get("window") or case.get("native_request", {}).get("window") or cohort.get("window")
        if window is None and {"start_date", "end_date"} <= cohort.keys():
            window = {"start": cohort["start_date"], "end": cohort["end_date"]}
        need(window is not None, "Original full cohort missing")
        probe = {"lane": case["lane"], "window": window,
            "execution": {"initial_cash": case.get("capital", case.get("initial_cash", 1.))},
            "constraints": {"max_gross": 1.}, "mandate": {"purpose": "engineering_fixture"},
            "runtime": runtime_identity(), "environment": environment_identity(), "require_dependency_modules": True}
        with _engineering_offline():
            raw = provider_call(case["provider"], probe, WORKSPACE)
            request = {**probe, "execution": {"initial_cash": raw["adapter"].initial_cash},
                "window": {"start": str(original.pd.Timestamp(raw["sessions"][0]).date()),
                           "end": str(original.pd.Timestamp(raw["sessions"][-1]).date())}}
            prepared = prepare_provider(case["provider"], request, WORKSPACE)
        scenarios = [dict(s) for s in prepared["adapter"].scenarios]
        for scenario in scenarios:
            need(set(scenario) == {"name", "cost", "delay", "withdrawal"}, "Original scenario fields changed")
            scenario["expected_identity"] = json_value(account_identity(prepared["adapter"], prepared["targets"], prepared["details"],
                cost=scenario["cost"], delay=scenario["delay"], withdrawal=scenario["withdrawal"],
                computation_files=computation_identity(prepared["adapter"])))
        need(prepared.get("source_refs"), "Full original input graph missing")
        refs = original._unique_refs([*prepared["source_refs"], case["_manifest_ref"], case["provider"]["entrypoint"]])
        job = {"schema": "provider_pool_job_v1", "job_id": key + "-oracle", "cell_id": "engineering:agent-solo:oracle:" + key,
            "model_key": key, "lane": case["lane"], "provider": case["provider"],
            "provider_sha256": canonical_hash(case["provider"]), "request": request, "selection": None,
            "scenarios": scenarios, "computation_mode": "native", "financial_contract_sha256": None, "input_refs": refs}
        job["financial_contract_sha256"] = canonical_hash({k: job[k] for k in
            ("provider", "request", "selection", "scenarios", "computation_mode")})
        job["input_refs"] = original._unique_refs([*refs, *original._contract_refs(job["provider"]),
            *original._contract_refs(request), *original._contract_refs(scenarios)])
        contract = derive_execution_contract(prepared, job, ["execution_rules"])
        _validate_job(job, {"purpose": "engineering_fixture", "runtime": probe["runtime"], "environment": probe["environment"],
            "approved_models": {key: {"lane": job["lane"], "execution_contract": contract}}},
            {"provider_sha256": [job["provider_sha256"]], "financial_contract_sha256": [job["financial_contract_sha256"]]}, rehash_inputs=True)
        store = RunStore(root / "current-oracles" / key)
        old_ref = old_preparation["oracles"][key]
        old_oracle = pinned(old_ref)
        old_store = RunStore(old_oracle["root"])
        accounts, table_slots, row_slots, same_ids = {}, 0, 0, []
        with _engineering_offline():
            for scenario in scenarios:
                identity = scenario["expected_identity"]
                account_id = canonical_hash(identity)
                if resume:
                    # A period bundle's audit needs replay-time object state.
                    # The original completed manifest already durably contains
                    # that exact successful audit and its full NI witnesses.
                    # Recover those immutable bytes, never invent the missing
                    # object state or replay a successfully saved account.
                    _, manifest = store.load_account(account_id, identity, required=True)
                    saved = {"account_id": account_id, "identity": manifest["identity"], "audit": manifest["audit"],
                        "manifest_sha256": original.file_hash(store.root / "accounts" / account_id / "manifest.json"),
                        "reused": True, "cache_origin": "saved_common_preparation_manifest"}
                else:
                    _, saved = execute_account(prepared["adapter"], store, store, account_id, identity,
                        prepared["targets"], prepared["details"], cost=scenario["cost"], delay=scenario["delay"], withdrawal=scenario["withdrawal"])
                need(saved["audit"].get("status") == "passed", "Current original financial oracle audit failed")
                previous = old_oracle["accounts"][scenario["name"]]
                actual_tables, _ = store.load_account(saved["account_id"], saved["identity"], required=True)
                old_tables, _ = old_store.load_account(previous["account_id"], previous["identity"], required=True)
                need(actual_tables.keys() == old_tables.keys(), "Old/current full table inventory differs")
                for name, frame in actual_tables.items():
                    original.pd.testing.assert_frame_equal(frame, old_tables[name], check_exact=True)
                    table_slots += 1
                    row_slots += len(frame)
                same_ids.append(saved["account_id"] == previous["account_id"])
                accounts[scenario["name"]] = saved
        oracle_ref = save(store.root / "oracle.json", {"case_id": case_id, "accounts": accounts,
            "source_refs": job["input_refs"], "root": str(store.root), "old_oracle_ref": old_ref,
            "old_complete_financial_tables_exact": True, "current_full_NI_not_claimed_as_old_NI": True})
        oracles[key] = oracle_ref
        case_refs.append(save(root / "current-prepared-cases" / (key + ".json"), {
            "template": job, "oracle_ref": oracle_ref, "execution_contract": contract, "reuse": False}))
        witnesses.append({"case_id": case_id, "old_oracle_ref": old_ref, "current_oracle_ref": oracle_ref,
            "all_old_tables_exact": True, "table_slots": table_slots, "row_slots": row_slots,
            "scenario_account_ids_equal_to_old": same_ids})
    save(root / "current-oracle-vs-old-financial-tables-proof.json", {
        "status": "passed", "cases": witnesses, "research_coverage_added": 0, "Central_calls": 0,
        "genuine_Base_cases_selected": 0, "engineering_oracle_account_slots": sum(len(pinned(r)["accounts"]) for r in oracles.values())})
    return case_refs, oracles


def prepare(root, *, resume=False):
    old = read(SOURCE / "preparation.json")
    old_protocol = pinned(old["protocol_ref"])
    templates = {j["model_key"]: j for j in old["templates"]}
    old_cases, old_oracles = [], {}
    for key, case_id in zip(MODELS, CASE_IDS):
        case_ref = reference(SOURCE / "prepared-cases" / (key + ".json"))
        case = pinned(case_ref)
        need(canonical(case["template"]) == canonical(templates[key]), "Prepared template differs")
        oracle_ref = old["oracles"][key]
        need(pinned(oracle_ref)["case_id"] == case_id, "Wrong original provider case")
        old_cases.append(case_ref)
        old_oracles[key] = oracle_ref
    delta = read(RESUME / "Agent-AER24303-PUBLIC59940-final-closed-independent-QA-attempt01/pure-vs-actual-PUBLIC-review-typed-delta-v2.json")
    inputs = {
        "pure_review": delta["pure_review_ref"], "actual_review": delta["actual_PUBLIC_review_ref"],
        "old14_protocol": reference(OLD14 / "protocol.json"),
        "old14_result": reference(OLD14 / "result.json"),
    }
    for value in inputs.values():
        pinned(value)
    from quant_research.continuity.contracts import environment_identity, runtime_identity
    from quant_research.continuity.provider_pool import _validate_job
    cases, oracles = current_oracles(root, old_protocol, old, resume=resume)
    templates = {key: pinned(case_ref)["template"] for key, case_ref in zip(MODELS, cases)}
    models = {key: {"lane": templates[key]["lane"], "execution_contract": pinned(case_ref)["execution_contract"]}
              for key, case_ref in zip(MODELS, cases)}
    core = {"schema": "provider_pool_execution_v2", "purpose": "engineering_fixture",
            "runtime": runtime_identity(), "environment": environment_identity(), "max_workers": 3,
            "approved_models": models}
    need(core["environment"] == old_protocol["environment"], "Original numerical environment changed")
    for key in MODELS:
        _validate_job(templates[key], core, {"provider_sha256": [templates[key]["provider_sha256"]],
            "financial_contract_sha256": [templates[key]["financial_contract_sha256"]]}, rehash_inputs=True)
    core_ref = save(root / "execution.json", core)
    protocol = {
        "schema": "agent_vs_solo_finite_workflow_protocol_v1", "frozen_UTC": utc(),
        "harness_ref": reference(__file__), "backend_ref": reference(backend().__file__),
        "order": ORDER, "A": "Root solo, no running subagent", "B": "one subagent then Root acceptance",
        "cases": cases, "oracles": oracles, "case_ids": CASE_IDS, "review_inputs": inputs,
        "execution_ref": core_ref, "max_workers_both_arms": 3,
        "primary_clock": "begin before work/delegation through successful Root acceptance, including waits and repairs",
        "separate_clock": "unchanged ProviderPool.run including full input/NI/audit/all-table verification",
        "acceptance": "all fields match the common original oracle; no failed samples discarded",
        "delegate_default_rule": "all3 B faster and median(A/B)>=1.10; otherwise solo default for this finite task",
        "no_production_adoption_or_full_research_speed_claim": True,
        "agent_configuration": {"model": "gpt-6-sol", "reasoning_effort": "xhigh", "nested_agents": False},
        "context_caveat": "Root knows historical inputs; one fresh B agent then warm reuse; real configurations, not isolated causal mechanism",
        "protected_before": protected_files(), "new_research_cells": 0, "Central_calls": 0,
        "old_oracles_preserved": old_oracles, "old_prepared_cases_preserved": old_cases,
        "current_vs_old_table_proof_ref": reference(root / "current-oracle-vs-old-financial-tables-proof.json"),
        "genuine_Base_cases_selected": 0, "original_common_preparation_ref": reference(root / "worktree-inventory-before-AB.json"),
    }
    result = save(root / "protocol.json", protocol)
    save(root / "common-preparation-clock.json", {"finished_UTC": utc(),
        "started_at_inventory_UTC": read(root / "worktree-inventory-before-AB.json")["observed_UTC"],
        "earlier_conversation_preparation_seconds": None, "financial_calls": 0,
        "note": "Code/fixture freeze and real zero-Pool preflight; outside both arms, not hidden in a speedup"})
    return result


def protocol(root):
    value = read(root / "protocol.json")
    need(reference(__file__) == value["harness_ref"] and reference(backend().__file__) == value["backend_ref"],
         "Benchmark code changed after freeze")
    return value


def begin(root, arm, solo_attestation):
    p = protocol(root)
    need(arm in ORDER, "Unknown arm")
    index = ORDER.index(arm)
    for prior in ORDER[:index]:
        need((root / "arms" / prior / "accepted.json").is_file(), "Earlier arm not accepted; no skipping failures")
    if arm.startswith("A"):
        need(solo_attestation, "Root must inspect that no subagent is running")
    dest = root / "arms" / arm
    need(not dest.exists(), "Arm already exists; preserve original start and failure")
    dest.mkdir(parents=True)
    return save(dest / "begin.json", {"arm": arm, "started_UTC": utc(),
        "started_perf_counter": time.perf_counter(), "protocol_ref": reference(root / "protocol.json"),
        "solo_no_running_subagent_attested": solo_attestation if arm.startswith("A") else None,
        "B_cold_agent_launch": arm == "B1", "human_seconds": None})


def run(root, arm):
    p = protocol(root)
    dest = root / "arms" / arm
    need((dest / "begin.json").is_file() and not (dest / "engine-result.json").exists(), "Begin required; no replay")
    original = backend()
    templates = [pinned(r)["template"] for r in p["cases"]]
    core_ref = p["execution_ref"]
    groups, authorizations, job_refs = {}, {}, []
    for template in templates:
        key = template["model_key"]
        comparable = "engineering-agent-solo-" + arm + "-" + key
        acceptance = {"schema": "performance_gate_acceptance_v1", "lane": template["lane"],
            "comparable_key": comparable, "stage": "compute", "entry_version": core_ref["sha256"],
            "max_inflight": 3, "parallel_pilot": True, "status": "passed", "correctness_passed": True,
            "scope": "finite engineering agent experiment; no production Gate, baseline or research authority",
            "financial_oracle_ref": p["oracles"][key], "protocol_ref": reference(root / "protocol.json")}
        groups[key] = {"lane": template["lane"], "comparable_key": comparable, "stage": "compute",
            "acceptance_ref": save(dest / "acceptance" / (key + ".json"), acceptance), "baseline_ref": None}
        authorizations[key] = {"provider_sha256": [template["provider_sha256"]],
                              "financial_contract_sha256": [template["financial_contract_sha256"]]}
        job_refs.append(save(dest / "jobs" / (key + ".json"), {**template,
            "job_id": arm + "-" + key, "cell_id": "engineering:agent-solo:" + arm + ":" + key}))
    profile_ref = save(dest / "profile.json", {"schema": "provider_pool_profile_v2", "execution_ref": core_ref,
        "gate_root": str(dest / "engineering-gates"), "groups": groups, "output_root": str(dest / "computed"),
        "parent_writer_authority_ref": None, "authorizations": authorizations})
    from quant_research.continuity.provider_pool import ProviderPool
    started = time.perf_counter()
    started_utc = utc()
    with (dest / "run-stdout.log").open("x", encoding="utf-8") as out, (dest / "run-stderr.log").open("x", encoding="utf-8") as err:
        with redirect_stdout(out), redirect_stderr(err):
            try:
                outcome = ProviderPool(profile_ref, WORKSPACE, fresh=False).run(job_refs,
                    validate=original.validator(dest, p["oracles"]), pilot=True)
                need(outcome["submitted"] == outcome["requested"] == 4 and not outcome.get("dispatch_stopped_reason"),
                     "Incomplete or stopped engineering dispatch")
                need(all(r["status"] == "completed" and r["gate_decision"]["allowed"] for r in outcome["results"]),
                     "Original exact validation or engineering Gate failed")
            except BaseException:
                traceback.print_exc()
                save(dest / "run-failure.json", {"traceback": traceback.format_exc(), "automatic_retry": False,
                    "elapsed_seconds": time.perf_counter() - started, "finished_UTC": utc()})
                raise
    result_ref = save(dest / "engine-result.json", outcome)
    save(dest / "engine-clock.json", {"started_UTC": started_utc, "finished_UTC": utc(),
        "wall_seconds": time.perf_counter() - started, "CPU_seconds_all_workers": None,
        "exact_same_executor_both_orchestration_conditions": True, "human_seconds": None})
    return save(dest / "task.json", {"arm": arm, "engine_result_ref": result_ref,
        "review_inputs": p["review_inputs"], "case_ids": p["case_ids"],
        "instructions": "Derive answer.json independently: model_case_ids, completed_jobs, logical_account_slots, table_comparison_slots, row_comparison_slots, all_tables_exact, review_financial_fields_equal, review_evidence (pure_count, actual_count, pure_distinct, actual_distinct, shared_distinct, pure_only and actual_only lists of path+sha256 sorted by path then sha256), original14 (jobs_per_arm, max_workers, median_paired_speedup, comparison_is_agent_vs_solo=false). Read saved per-job results and independent-exact-validation.json for counts; compare full reviews excluding only their top-level evidence_refs, and retain explicit evidence provenance set differences. Write only answer.json in this arm. Do not read another arm or an acceptance oracle."})


def expected_answer(root, arm):
    p = protocol(root)
    outcome = read(root / "arms" / arm / "engine-result.json")
    account_slots = table_slots = row_slots = 0
    for row in outcome["results"]:
        result = pinned(row["result_ref"])
        account_slots += len(result["accounts"])
        validation = read(Path(row["result_ref"]["path"]).parent / "independent-exact-validation.json")
        need(validation["status"] == "passed" and validation["full_NI_audit_manifest_and_tables_exact"], "Exact proof missing")
        table_slots += validation["table_comparison_slots"]
        row_slots += validation["row_comparison_slots"]
    pure = pinned(p["review_inputs"]["pure_review"])
    actual = pinned(p["review_inputs"]["actual_review"])
    left, right = pure.pop("evidence_refs"), actual.pop("evidence_refs")
    need(canonical(pure) == canonical(actual), "Original complete review financial fields differ")
    def refs(values):
        return {(r["path"], r["sha256"]) for r in values}
    lp, rp = refs(left), refs(right)
    def ordered(values):
        return [{"path": path, "sha256": sha} for path, sha in sorted(values)]
    oldp = pinned(p["review_inputs"]["old14_protocol"])
    oldr = pinned(p["review_inputs"]["old14_result"])
    ratios = [r["arms"]["A"]["wall_seconds"] / r["arms"]["B"]["wall_seconds"] for r in oldr["pairs"]]
    return {"model_case_ids": sorted(p["case_ids"]), "completed_jobs": 4,
        "logical_account_slots": account_slots, "table_comparison_slots": table_slots,
        "row_comparison_slots": row_slots, "all_tables_exact": True,
        "review_financial_fields_equal": True, "review_evidence": {
            "pure_count": len(left), "actual_count": len(right), "pure_distinct": len(lp),
            "actual_distinct": len(rp), "shared_distinct": len(lp & rp),
            "pure_only": ordered(lp - rp), "actual_only": ordered(rp - lp)},
        "original14": {"jobs_per_arm": oldp["jobs_per_arm"], "max_workers": 3,
            "median_paired_speedup": statistics.median(ratios), "comparison_is_agent_vs_solo": False}}


def differences(actual, expected, location="$"):
    if type(actual) is not type(expected):
        return [location + ":type"]
    if isinstance(expected, dict):
        if actual.keys() != expected.keys():
            return [location + ":keys"]
        return [d for k in expected for d in differences(actual[k], expected[k], location + "." + k)]
    if isinstance(expected, list):
        if len(actual) != len(expected):
            return [location + ":length"]
        return [d for i, v in enumerate(expected) for d in differences(actual[i], v, location + "[" + str(i) + "]")]
    equal = abs(actual - expected) <= 1e-9 if isinstance(expected, float) else actual == expected
    return [] if equal else [location + ":value"]


def accept(root, arm):
    dest = root / "arms" / arm
    need(not (dest / "accepted.json").exists(), "Already accepted; do not rewrite clock")
    expected = expected_answer(root, arm)
    actual = read(dest / "answer.json")
    delta = differences(actual, expected)
    number = len(list(dest.glob("acceptance-attempt-*.json"))) + 1
    proof_ref = save(dest / ("acceptance-attempt-" + str(number) + ".json"), {
        "status": "passed" if not delta else "failed", "answer_ref": reference(dest / "answer.json"),
        "differences": delta, "expected_fields_verified_from_originals": True,
        "engine_result_ref": reference(dest / "engine-result.json"), "observed_UTC": utc()})
    if delta:
        return {"status": "failed_answer_needs_repair_same_outer_clock", "proof_ref": proof_ref, "differences": delta}
    start = read(dest / "begin.json")
    return save(dest / "accepted.json", {"status": "passed", "arm": arm, "acceptance_ref": proof_ref,
        "started_UTC": start["started_UTC"], "finished_UTC": utc(),
        "wall_seconds_including_dispatch_wait_review_and_repair": time.perf_counter() - start["started_perf_counter"],
        "acceptance_attempts": number, "engine_seconds": read(dest / "engine-clock.json")["wall_seconds"],
        "solo_no_running_subagent_attested": start["solo_no_running_subagent_attested"], "human_seconds": None})


def summarize(root):
    p = protocol(root)
    arms = {arm: read(root / "arms" / arm / "accepted.json") for arm in ORDER}
    before = p["protected_before"]
    changed = [r["path"] for r in before if reference(r["path"]) != r]
    need(not changed, "Production Gate or source bytes changed")
    pairs = []
    for i in range(1, 4):
        a, b = arms["A" + str(i)], arms["B" + str(i)]
        pairs.append({"pair": i, "A_seconds": a["wall_seconds_including_dispatch_wait_review_and_repair"],
            "B_seconds": b["wall_seconds_including_dispatch_wait_review_and_repair"],
            "A_engine_seconds": a["engine_seconds"], "B_engine_seconds": b["engine_seconds"],
            "A_over_B": a["wall_seconds_including_dispatch_wait_review_and_repair"] / b["wall_seconds_including_dispatch_wait_review_and_repair"],
            "A_acceptance_attempts": a["acceptance_attempts"], "B_acceptance_attempts": b["acceptance_attempts"]})
    med = statistics.median(r["A_over_B"] for r in pairs)
    delegate = all(r["A_over_B"] > 1 for r in pairs) and med >= 1.10
    return save(root / "summary.json", {"status": "passed_complete_matched_orchestration_experiment",
        "protocol_ref": reference(root / "protocol.json"), "pairs": pairs,
        "median_A_over_B": med, "default_for_this_task": "delegate" if delegate else "solo",
        "production_source_and_gate_files_checked": len(before), "changed_files": changed,
        "new_research_cells": 0, "Central_calls": 0, "full_research_speed_claim": False,
        "cold_B1_and_warm_B2_B3_not_pooled_as_independent_contexts": True,
        "human_seconds": None, "finished_UTC": utc()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("prepare", "begin", "run", "accept", "summarize"))
    parser.add_argument("--root", type=Path)
    parser.add_argument("--arm", choices=ORDER)
    parser.add_argument("--solo-no-running-subagent", action="store_true")
    parser.add_argument("--resume-common-preparation", action="store_true")
    args = parser.parse_args()
    if args.phase is None:
        print("DEFAULT STOP: no imports of research runtime, files, executor or Central")
        return
    need(args.root is not None and str(args.root.resolve()).startswith(str(MAINTENANCE / "agent-vs-solo-efficiency-")),
         "Dedicated NAS experiment root required; no D fallback")
    need(not sys.flags.optimize and sys.flags.dont_write_bytecode, "Normal Python -B, assertions active")
    need(os.environ.get("PYTHONHASHSEED") == "20261020" and all(os.environ.get(k) == "1" for k in
        ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")), "Frozen thread/hash settings required")
    if args.phase == "prepare":
        result = prepare(args.root, resume=args.resume_common_preparation)
    elif args.phase == "begin":
        result = begin(args.root, args.arm, args.solo_no_running_subagent)
    elif args.phase == "run":
        result = run(args.root, args.arm)
    elif args.phase == "accept":
        result = accept(args.root, args.arm)
    else:
        result = summarize(args.root)
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
