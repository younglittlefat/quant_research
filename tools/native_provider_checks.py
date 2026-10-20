"""UNEXECUTED prepare-only integration test draft; Root supplies real providers.

No fake adapter may satisfy the eight positive model cases. Root runs this only
AFTER applying/reviewing the candidate source and AFTER frozen A/B completes.
No replay/execute_account/Source/Pure/research runner/DB operation appears here.
The offline guard refuses Central/network construction. All output goes to NAS.
"""
from copy import copy, deepcopy
from pathlib import Path
import json
import inspect

from quant_research.adapters.storage import json_value, write_json
from quant_research.core.experiment import canonical_hash
from quant_research.runner import account_identity, computation_identity, frame_identity
from quant_research.continuity.execution import prepare, provider_call
from quant_research.continuity.provider_pool import (
    _engineering_offline, derive_execution_contract,
)
from quant_research.continuity import native_execution_rules as native

MODELS = {"PeriodAER", "PeriodFIRE", "StockCommon15", "StockPeriod",
          "PeriodTrend", "TrendAccount", "LegacyTrend", "HistoricalRecent54"}


def _reject(call):
    try:
        call()
    except ValueError as exc:
        return str(exc)
    raise AssertionError("expected fail-closed rejection")


def _identity(prepared, scenario, computation):
    return json_value(account_identity(prepared["adapter"], prepared["targets"], prepared["details"],
        cost=scenario["cost"], delay=scenario["delay"], withdrawal=scenario["withdrawal"],
        computation_files=computation))


def check_all_real_prepare_cases(cases, out_NAS):
    """cases: original strict provider/request/job records, NOT bundle factories.

    Each record: model, provider, request, job, optional selection. Use original
    real research provider/constructor inputs already frozen on NAS; preserve
    their permission/source checks. No filling old missing Source fields or
    manufacturing an authorized request is permitted to make a test pass.
    A source STOP is retained as a separate failure, not counted positive.
    """
    assert {case["model"] for case in cases} == MODELS
    assert len(cases) == len(MODELS)
    out = Path(out_NAS)
    assert str(out).startswith("\\\\")
    out.mkdir(parents=True, exist_ok=False)
    results = []
    with _engineering_offline():
        for case in cases:
            request, provider, job = case["request"], case["provider"], deepcopy(case["job"])
            assert request["mandate"]["purpose"] == "research"
            assert job["provider"] == provider and job["request"] == request
            # Parent entry is explicit and binds before the original prepare.
            with native.native_preparation_io_scope(request):
                p = prepare(provider, request, Path(request["workspace"]))
                if case.get("selection") is not None:
                    chosen = case["selection"]
                    target, details = p["adapter"].targets(chosen["key"], chosen["direction"])
                    p = {**p, "targets": target, "details": details}
                    p["adapter"].preflight(target, details)
                adapter = p["adapter"]
                assert type(adapter).__name__ not in native._registry()["engineering_classes_rejected"]
                assert native._profile(adapter, native._registry())["model"] == case["model"]
                original_class = type(adapter)
                original_sources = json_value(deepcopy(adapter.sources))
                original_session = {k: frame_identity(v) if hasattr(v, "columns") and hasattr(v, "index") else json_value(v)
                                    for k, v in adapter.session.items()}
                methods = {k: getattr(adapter, k).__func__ for k in ("preflight", "replay", "audit")}
                computation = computation_identity(adapter)  # true original files, once per case
                before = [_identity(p, s, computation) for s in job["scenarios"]]
                rules = native.native_execution_rules(p, job)
                json.dumps(rules, allow_nan=False)
                after = [_identity(p, s, computation) for s in job["scenarios"]]
                assert before == after
                # Assign ONLY on a shallow test copy. Actual production derive
                # uses a local JSON projection and never mutates the adapter.
                projected = copy(adapter)
                projected.execution_rules = rules
                projected_p = {**p, "adapter": projected}
                assert [_identity(projected_p, s, computation) for s in job["scenarios"]] == before
                assert type(adapter) is original_class
                assert json_value(adapter.sources) == original_sources
                assert {k: frame_identity(v) if hasattr(v, "columns") and hasattr(v, "index") else json_value(v)
                        for k, v in adapter.session.items()} == original_session
                assert all(getattr(adapter, k).__func__ is f for k, f in methods.items())
                actual = derive_execution_contract(p, job, ["execution_rules"])
                assert actual["rule_values"]["execution_rules"] == rules
                # Current manual rule path is still honored, including existing
                # engineering tests. Never regenerate/replace handwritten rules.
                projected.execution_rules = {"schema": "explicit_reviewed_rules_test", "value": 1}
                manual = derive_execution_contract(projected_p, job, ["execution_rules"])
                assert manual["rule_values"]["execution_rules"] == projected.execution_rules
                # Negative fixtures are explicit metadata-only stand-ins and
                # do not count as a real model or a financial execution test.
                Unknown = type("UnreviewedNativeSubclass", (type(adapter),), {})
                unknown = object.__new__(Unknown)
                unknown.__dict__.update(adapter.__dict__)
                unknown_stop = _reject(lambda: native._profile(unknown, native._registry()))
                drift = deepcopy(native._registry())
                for profile in drift["profiles"]:
                    for anchor in profile["class_anchors"]:
                        anchor["source_ref"]["sha256"] = "0" * 64
                hash_stop = _reject(lambda: native._profile(adapter, drift))
                policy_stop = _reject(lambda: native._policy({"unclassified_fee_rule": .1}))
                results.append({"model": case["model"], "real_class": original_class.__name__,
                    "full_NI_by_original_scenario": before, "native_rules": rules,
                    "NI_hashes": [canonical_hash(ni) for ni in before],
                    "unknown_class_STOP": unknown_stop, "class_SHA_drift_STOP": hash_stop,
                    "unclassified_policy_STOP": policy_stop, "status": "passed_prepare_only"})
    write_json(out / "eight-real-native-prepare-NI-rules.json", {
        "results": results, "real_positive_models": len(results), "replay_calls": 0,
        "source_or_financial_admission": False, "status": "passed_prepare_only"})
    return results


def check_legacy_before_prepare(loaded_original_module, original_provider, request,
                                actual_prepare_callback, nas_cache_root):
    """Use the ACTUAL loaded Legacy entry/classes and actual prepare callback.

    This tests the caller API before source/target/preflight can write. The
    callback must perform only original prepare/selected targets/preflight.
    It must not call replay. Nothing here replaces original financial methods.
    """
    legacy = next(c for c in vars(loaded_original_module).values()
                  if isinstance(c, type) and c.__name__ == "LegacyPeriodTrendV3")
    globals_ = legacy.replay.__globals__
    original_path = globals_["CACHE"]
    calls = []

    def invoke(req):
        native.bind_native_prepare_module(loaded_original_module, original_provider, req)
        calls.append("actual_prepare_entered")
        assert globals_["CACHE"] == Path(nas_cache_root)
        return actual_prepare_callback(req)

    missing = deepcopy(request)
    missing.pop("native_execution_io", None)
    with native.native_preparation_io_scope(missing):
        no_parameter = _reject(lambda: invoke(missing))
    assert not calls and globals_["CACHE"] == original_path
    local = deepcopy(request)
    local["native_execution_io"] = {"legacy_replay_cache_root": "D:/must-never-be-used"}
    with native.native_preparation_io_scope(local):
        local_stop = _reject(lambda: invoke(local))
    assert not calls and globals_["CACHE"] == original_path
    valid = deepcopy(request)
    valid["native_execution_io"] = {"legacy_replay_cache_root": str(nas_cache_root)}
    with native.native_preparation_io_scope(valid):
        actual = invoke(valid)
        assert globals_["CACHE"] == Path(nas_cache_root)
    assert len(calls) == 1 and globals_["CACHE"] == original_path
    try:
        with native.native_preparation_io_scope(valid):
            native.bind_native_prepare_module(loaded_original_module, original_provider, valid)
            assert globals_["CACHE"] == Path(nas_cache_root)
            raise RuntimeError("explicit test exception after successful prepare")
    except RuntimeError:
        pass
    assert globals_["CACHE"] == original_path
    return {"actual_prepared": actual, "no_parameter_STOP": no_parameter,
            "D_path_STOP": local_stop, "finally_restored": True}


def check_recent54_real_identity(original_candidate_provider, original_base_provider,
                                 candidate_request, base_request, entry_module):
    """Real original single-role providers, no bundle/native reimplementation.

    Candidate request retains its original direction (raw/equal/etc) and original
    Root/source/implementation authority. Unsupported windows retain real STOP.
    Repeat for all original required directions and three scenarios in inputs.
    """
    results = []
    with _engineering_offline():
        for role, provider, request in (
                ("recent54_original", original_candidate_provider, candidate_request),
                ("true_deployed_Base", original_base_provider, base_request)):
            with native.native_preparation_io_scope(request):
                direct = prepare(provider, request, request["workspace"])
                transported = entry_module.prepare({**request, "config": {
                    "role_kind": role, "original_provider": provider}})
                assert type(transported["adapter"]).__name__ == type(direct["adapter"]).__name__
                assert {k: native._function_ref(getattr(transported["adapter"], k)) for k in ("preflight", "replay", "audit")} == {k: native._function_ref(getattr(direct["adapter"], k)) for k in ("preflight", "replay", "audit")}
                computation = computation_identity(direct["adapter"])
                for cost, delay in ((1., 1), (2., 1), (1., 2)):
                    s = {"cost": cost, "delay": delay, "withdrawal": False}
                    assert _identity(direct, s, computation) == _identity(transported, s, computation)
                assert direct["targets"].equals(transported["targets"])
                assert frame_identity(direct["details"]["receipt"]) == frame_identity(transported["details"]["receipt"])
                results.append({"role": role, "actual_class": type(direct["adapter"]).__name__, "full_NI_exact": True})
        # Deliberately route the genuine prepared Base provider as candidate.
        # Preparing it is allowed; the identity-preserving entry must reject it
        # before any account execution rather than calling it a Recent54 account.
        with native.native_preparation_io_scope(base_request):
            wrong_fallback = _reject(lambda: entry_module.prepare({**base_request, "config": {
                "role_kind": "recent54_original", "original_provider": original_base_provider}}))
    return {"real_roles": results, "wrong_candidate_fallback_STOP": wrong_fallback,
            "saved_Base_materialization_not_fresh_replay": True, "replay_calls": 0}


def check_legacy_anchor_is_execution_contract(prepared, job, loaded_original_module,
                                             original_provider, request, anchor_A, anchor_B):
    """Two NAS anchors, no replay or cache population. NI stays original."""
    from quant_research.continuity.provider_pool import _validate_execution_contract
    assert Path(anchor_A).resolve() != Path(anchor_B).resolve()
    contracts, identities = [], []
    computation = computation_identity(prepared["adapter"])
    for anchor in (anchor_A, anchor_B):
        current = deepcopy(request)
        current["native_execution_io"] = {"legacy_replay_cache_root": str(anchor)}
        current_job = {**job, "request": current}
        with native.native_preparation_io_scope(current):
            native.bind_native_prepare_module(loaded_original_module, original_provider, current)
            identities.append([_identity(prepared, s, computation) for s in job["scenarios"]])
            contract = derive_execution_contract(prepared, current_job, ["execution_rules"])
            assert contract["rule_values"]["execution_rules"]["pure_replay_cache"]["actual_resolved_anchor"] == str(Path(anchor).resolve())
            contracts.append(contract)
            if len(contracts) == 2:
                _reject(lambda: _validate_execution_contract(prepared, current_job, contracts[0]))
    assert identities[0] == identities[1] and contracts[0] != contracts[1]
    return {"cache_anchor_changes_execution_contract": True,
            "full_original_NI_unchanged": True, "replay_calls": 0}


def check_four_original_stock67_source_stops(original_module, original_config,
                                            original36_plan, out_NAS):
    """Engineering negative verification: use ORIGINAL constructor/saved frames.

    No Source/Pure runner or formula reconstruction. No Common84 provider is
    called, no receipt flags edited and no Base replay. Root runs only after AB.
    """
    from time import perf_counter, process_time
    from datetime import datetime, timezone
    from quant_research.core.experiment import EvidenceError
    output = Path(out_NAS)
    assert str(output).startswith("\\\\")
    output.mkdir(parents=True, exist_ok=False)
    assert type(original_config) is dict
    assert original_config["source_identity"] == "728b7afdc41e2ea922390007a917e16eb8e46a23aaf4809463936ffc698babb2"
    results = []
    for case in original36_plan["four_negative_representatives"]:
        start, cpu = perf_counter(), process_time()
        began = datetime.now(timezone.utc).isoformat()
        try:
            adapter = original_module.PeriodEMN(original_config, case["window"],
                group=case["group"], item_ids=[case["item"]])
            assert type(adapter).__name__ == "PeriodEMN" and len(adapter.keys) == 1
            target, details = adapter.targets(adapter.keys[0], case["original_direction"])
            adapter.preflight(target, details)
        except EvidenceError as exc:
            message = str(exc)
            category = case["category"]
            tokens = {
                "original_five_session_sampling_vs_required_20230131_age11": ["2023-01-31", "older than10"],
                "saved_exact_first_formation_mark_missing_current_SQL_HTTP_consistent": ["formation mark unavailable", "600499.SH"],
                "annual_disclosure_complete_pool_missing": ["insufficient complete annual source pool", "lagged_research_payoff"],
                "original_valid_observations_warmup_pool_missing": ["insufficient legal source pool", "persistent_momentum"],
            }[category]
            assert all(t in message for t in tokens), "a different failure is NOT the expected original source-negative"
            result = {"item": case["item"], "cohort": case["cohort"], "category": category,
                      "status": "passed_original_source_negative_only", "error_type": type(exc).__name__,
                      "complete_actual_error": message, "saved_original_error": case["saved_original_error"]}
        else:
            raise AssertionError("original source no longer stopped; inspect original facts, do not proceed to funds")
        result.update(started_UTC=began, finished_UTC=datetime.now(timezone.utc).isoformat(),
                      whole_test_wall_seconds=perf_counter()-start, CPU_seconds=process_time()-cpu,
                      human_seconds=None, replay_calls=0, financial_or_source_admission=False)
        results.append(result)
    write_json(output/"four-original-Source67-negative-results.json", {
        "results": results, "representatives": 4, "full36_validated": False,
        "Source_Pure_or_account_calls": 0, "status": "passed_four_negative_representatives_only"})
    return results
