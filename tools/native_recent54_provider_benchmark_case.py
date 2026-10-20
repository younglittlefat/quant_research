"""Offline engineering bridge for the original Recent54 execution-open model.

This deliberately has a new bundle NI. It preserves the original full 2025
I28-B01 raw/equal-gross accounts and the original saved deployed Base. Preparing
inputs is not Source admission, a research run, or permission to spend funds.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

from native_provider_benchmark_cases import (
    _Transport, _checked, _ref, _read, _json, _sha, _unique_refs, _tool_code_refs,
)

ROOT = Path(__file__).resolve().parents[1]
B = "all-lane-period-coverage-20261006"
OLD = Path("D:/git/quant-research-period-pilot-gaps-20261008/reports") / B / "native-Trend-recent54-PUBLIC-static-20261013"
CHAIN = {"path": str(OLD / "original-chain-inputs.json"), "sha256": "59e9ad93edd110a6030c8c18cfb35bd0ac839d5877ec2314cad349e80ae6235c", "bytes": 24739}
SCOPE = {"path": str(ROOT / "reports" / B / "native-Trend54-original-2021-2025-saved-source-Pure-associated-static-20261015/fixed-five-original-windows-and-eighteen-source-pins.FALSE.json"), "sha256": "bf738b7916eff6f59cc13f2863e3c002304cf0efcd582b9db27d85ae51a8dec8", "bytes": 63746}
SHIM = ROOT / "tools/research" / B / "native-Trend54-original-2021-2025-saved-source-Pure-associated-static-20261015/recent54_public_adapter.py"
P = Path("D:/git/quant-research-period-coverage-20261006")
BASE_CATALOG = {"path": str(P / "artifacts" / B / "trend-period-delivery/catalog.json"), "sha256": "2e3d9de006334f1d444e212cba61424270d1a6448ad0ad050e5603bdbae6b3ea"}
BASE_CODE = {"path": str(P / "tools/research" / B / "trend_period_provider.py"), "sha256": "20e5cc2b3a27ca27fffd8481c594524c05fabc0d2a9c2d4d4ca5c59d326bfdab"}
BASE_BRIDGE = {"path": str(P / "tools/trend_provider.py"), "sha256": "e25e276f99d39e3483b38af9a9834b93339430896088722e96ad7bfa820cb4ce"}
CASE_ID = "recent54_I28B01_raw_equal_trueBase_full2025"
WINDOW = {"start": "2025-01-02", "end": "2025-12-31"}
SCENARIOS = [{"name": "normal", "cost": 1., "delay": 1, "withdrawal": False},
             {"name": "cost", "cost": 2., "delay": 1, "withdrawal": False},
             {"name": "delay", "cost": 1., "delay": 2, "withdrawal": False}]


def _require(value, reason):
    if not value:
        raise ValueError(reason)


def _load(path, name):
    from importlib.machinery import SourceFileLoader
    spec = importlib.util.spec_from_file_location(name, path, loader=SourceFileLoader(name, str(path)))
    module = importlib.util.module_from_spec(spec)
    # Dataclass and native module introspection need a real registered module.
    sys.modules[name] = module
    exec(compile(Path(path).read_bytes(), str(path), "exec"), module.__dict__)
    return module


def enumerate_cases(root=None):
    return [{"case_id": CASE_ID, "lane": "trend_following", "model_kind": "HistoricalPublicAccount_HistoricalWeightAccount",
             "cohort": "cash_start_2025", "window": deepcopy(WINDOW), "initial_cash": 100000.,
             "provider": {"entrypoint": _ref(__file__), "function": "prepare", "config": {"case_id": CASE_ID, "inputs_manifest_ref": None}, "dependencies": []},
             "authority_scope": {"offline_engineering_only": True, "research_admission": False, "Central_writes": False},
             "source_boundary": "post_selection_historical_development; not PIT/OOS or whole-lane acceptance",
             "role_order": ["candidate_raw", "equal_gross_raw", "true_deployed_Base"], "scenarios": deepcopy(SCENARIOS)}]


def materialize_inputs(out_NAS):
    t = _Transport(out_NAS)
    chain = t.read(CHAIN)
    scope = t.read(SCOPE)
    _require(chain["window"] == WINDOW and chain["initial_cash"] == 100000., "original chain changed")
    # These original router descriptors identify the true Base branch. Preserve
    # their provenance without invoking unrelated special/legacy branches.
    descriptor = t.read(chain["saved_Source88_provider_ref"])
    old = t.read(descriptor["config"]["old_provider_ref"])
    binding = t.read(old["config"]["source83_binding_ref"])
    fallback = t.read(binding["original_deployed_provider"]["config"]["fallback_provider_ref"])
    _require(fallback["config"]["native"]["catalog_ref"] == BASE_CATALOG, "Source88 native Base route changed")
    selected = [CHAIN, SCOPE, chain["saved_Source88_provider_ref"], descriptor["config"]["old_provider_ref"],
                old["config"]["source83_binding_ref"], binding["original_deployed_provider"]["config"]["fallback_provider_ref"], _ref(SHIM)]
    for name in ("original_runtime_ref", "original_recent_policies_ref", "original_contract_ref", "original_screening_ref", "original_old_source_gate_ref", "original_recent_source_gate_ref"):
        t.restore(chain[name]); selected.append(chain[name])
    for ref in chain["original_modules"].values():
        t.restore(ref); selected.append(ref)
    records = _read(chain["original_recent_policies_ref"])["records"]
    record = next(r for r in records if r["definition_id"] == "I28-B01" and r["role"] == "candidate")
    frozen = next(r for r in chain["selected"] if r["definition_id"] == "I28-B01")
    _require(record["policy_hash"] == frozen["policy_hash"] and record["execution_policy"] == frozen["execution_policy"], "original I28 policy changed")
    aliases = scope["fixed_saved_source_transport"]
    runtime = _read(chain["original_runtime_ref"])
    refs = [*record["source_refs"], *runtime["sources"].values(), frozen["targets_verified_CAS_ref"]]
    if record.get("extension_ref"):
        refs.append(record["extension_ref"])
    for ref in refs:
        matching = [a for a in aliases if a["original_ref"]["path"].replace("\\", "/").casefold() == ref["path"].replace("\\", "/").casefold() and a["original_ref"]["sha256"] == ref["sha256"]]
        if matching:
            _checked(matching[0]["resolved_ref"])
        t.restore(ref); selected.append(ref)
    # Same-source exact target path, never recalibrate or regenerate a policy.
    _require(record["targets_ref"]["sha256"] == frozen["targets_verified_CAS_ref"]["sha256"], "target identity differs")
    t.restore(record["targets_ref"]); selected.append(record["targets_ref"])
    catalog = t.read(BASE_CATALOG)
    period = catalog["cohorts"]["cash_start_2025"]
    _require(period["window"] == WINDOW, "true Base cohort differs")
    gate = t.read(period["admission_ref"])
    base_runtime = t.read(gate["runtime_ref"])
    engine_refs = [r for r in gate["account_code_refs"] if r["sha256"] == catalog["account_code_ref"]["sha256"]]
    _require(bool(engine_refs), "original Base engine missing")
    base_refs = [BASE_CATALOG, BASE_CODE, BASE_BRIDGE, period["admission_ref"], gate["runtime_ref"],
                 catalog["account_code_ref"], *engine_refs, catalog["base_protocol_ref"], *base_runtime["sources"].values()]
    for scenario in SCENARIOS:
        tables = period["base_accounts"][scenario["name"]]
        _require(len(tables) == 8, "complete saved Base eight-table contract differs")
        base_refs.extend(tables.values())
    for ref in base_refs:
        t.restore(ref); selected.append(ref)
    selected.extend(_tool_code_refs(["native_provider_benchmark_cases"]))
    selected.append(_ref(__file__))
    case = enumerate_cases()[0]
    case.update(original_chain_ref=CHAIN, original_scope_ref=SCOPE, shim_ref=_ref(SHIM),
                base_catalog_ref=_ref(BASE_CATALOG["path"]), base_code_ref=_ref(BASE_CODE["path"]), base_bridge_ref=_ref(BASE_BRIDGE["path"]),
                original_source88_descriptor_ref=chain["saved_Source88_provider_ref"],
                input_refs=_unique_refs(selected))
    result = {"schema": "recent54_offline_engineering_inputs_v1", "bridge_ref": _ref(__file__), "cases": [case],
              "source_refs": case["input_refs"], "transport": list(t.rows.values()),
              "no_replay_performed": True, "research_authorization": False,
              "Base_boundary": "original saved Base replay materializes all eight tables and executes original complete audit; not a fresh Base computation"}
    return _json(Path(out_NAS) / "inputs.json", result)


class Recent54EngineeringBundle:
    lane = "trend_following"
    is_fire = False
    initial_cash = 100000.
    computation_dependencies = ()

    def __init__(self, roles, case):
        from quant_research.runner import account_identity
        self.roles = roles
        self.sources = {"bridge": _sha(__file__), "original_recent54": roles[0]["adapter"].sources["original_recent54"],
                        "frozen_case_inputs": hashlib.sha256(json.dumps(case["input_refs"], sort_keys=True).encode()).hexdigest()}
        # runner normalizes a native session's top-level DataFrames. Preserve
        # that exact native NI projection inside the engineering bundle instead
        # of hiding live DataFrames in a nested list that JSON cannot encode.
        native_sessions = [account_identity(r["adapter"], r["targets"], r["details"],
            cost=1., delay=1, withdrawal=False)["execution_session"] for r in roles]
        self.session = {"engineering_bridge": type(self).__name__, "original_sessions": native_sessions,
                        "role_order": [r["role"] for r in roles], "not_old_account_NI": True}
        self.account_window = deepcopy(WINDOW)
        self.scenarios = deepcopy(SCENARIOS)
        code = sorted({r["sha256"] for r in case["input_refs"] if Path(r["path"]).suffix == ".py"} |
                      {v["sha256"] for v in _read(case["original_chain_ref"])["original_modules"].values()})
        self.execution_rules = {"schema": "recent54_stable_execution_rules_v1", "engine_code_sha256": code,
            "model": "HistoricalPublicAccount_HistoricalWeightAccount_execution_open",
            "role_types_in_order": ["candidate", "same_gross_equal_weight_control", "true_saved_deployed_Base"],
            "scenarios": deepcopy(SCENARIOS), "initial_cash": self.initial_cash,
            "minimum_order_notional_CNY": roles[0]["adapter"].policy["minimum_order_notional"],
            "preserve_odd_lot_residue": roles[0]["adapter"].policy["preserve_odd_lot_residue"],
            "symbol_count": len(roles[0]["adapter"].assets),
            "symbol_order_policy": "original input order; concrete symbols retained in original role NI",
            "target_sizing": "original execution-open target sizing with shared cash",
            "clock_fees_and_rights": "original pinned trend_account replay and full audit, unchanged",
            "Base": "original PeriodTrend saved native Base eight-table materialization and full audit"}
        self._last = None

    @property
    def evaluation_sessions(self):
        return self.roles[0]["adapter"].sessions

    def preflight(self, targets, details):
        return {r["role"]: r["adapter"].preflight(r["targets"], r["details"]) for r in self.roles}

    def replay(self, targets, details, *, cost, delay, withdrawal, account_id):
        from quant_research.runner import account_identity
        _require(not withdrawal and (cost, delay) in [(1., 1), (2., 1), (1., 2)], "original three scenarios only")
        output, audits, ni = {}, {}, {}
        for r in self.roles:
            native = r["adapter"]
            ni[r["role"]] = account_identity(native, r["targets"], r["details"], cost=cost, delay=delay, withdrawal=False)
            tables, audit = native.replay(r["targets"], r["details"], cost=cost, delay=delay, withdrawal=False, account_id=account_id + ":" + r["role"])
            _require(isinstance(audit, dict) and audit.get("status", "passed") == "passed", "original role audit failed")
            for name, frame in tables.items():
                output[r["role"] + "__" + name] = frame
            audits[r["role"]] = audit
        output["daily_equity"] = output["candidate_raw__daily_equity"]
        self._last = (cost, ni)
        return output, {"status": "passed", "original_audits": audits, "native_full_NI": ni,
                        "engineering_bundle_not_old_NI": True, "role_order": [r["role"] for r in self.roles],
                        "fresh_Historical_replay_roles": 2, "saved_Base_materialization_roles": 1}

    def audit(self, tables, targets, cost=1.):
        _require(self._last is not None and self._last[0] == cost, "no matching original replay to audit")
        audits = {}
        for r in self.roles:
            prefix = r["role"] + "__"
            book = {k[len(prefix):]: v for k, v in tables.items() if k.startswith(prefix)}
            audits[r["role"]] = r["adapter"].audit(book, r["targets"], cost=cost)
            _require(audits[r["role"]].get("status", "passed") == "passed", "original audit failed")
        return {"status": "passed", "original_audits": audits, "native_full_NI": self._last[1],
                "engineering_bundle_not_old_NI": True, "role_order": [r["role"] for r in self.roles],
                "fresh_Historical_replay_roles": 2, "saved_Base_materialization_roles": 1}


def prepare(request):
    import pandas as pd
    from quant_research.continuity.execution import provider_dependencies
    cfg = request["config"]
    inputs = _read(cfg["inputs_manifest_ref"])
    _require(inputs["bridge_ref"] == _ref(__file__), "frozen bridge changed")
    case = next(c for c in inputs["cases"] if c["case_id"] == cfg["case_id"])
    for ref in case["input_refs"]:
        _checked(ref)
    chain, scope = _read(case["original_chain_ref"]), _read(case["original_scope_ref"])
    deps = {"entrypoint": chain["original_code_ref"], "dependencies": list(chain["original_modules"].values()),
            "dependency_modules": chain["original_modules"], "dependency_mode": "frozen"}
    # Original modules keep their own globals after this bounded context closes.
    with provider_dependencies(deps, ROOT):
        original = sys.modules["trend_risk_recent"]
        shim = _load(_checked(case["shim_ref"]), "_engineering_original_recent54_public_shim")
        runtime = _read(chain["original_runtime_ref"])
        contract = _read(chain["original_contract_ref"])
        _require(contract == original.prepare({"config": {"contract_ref": chain["original_contract_ref"]}}), "original contract changed")
        _require(contract["sample_status"] == "post_selection_historical_development" and contract["formal_eligible"] is False, "historical eligibility changed")
        calendar = pd.DatetimeIndex(runtime["dates"])
        dates = calendar[(calendar >= WINDOW["start"]) & (calendar <= WINDOW["end"])]
        _require(len(dates) == 243 and dates.strftime("%Y-%m-%d").tolist() == scope["allowed_periods"]["cash_start_2025"]["exact_original_scope_dates"], "full original 2025 window differs")
        cohort = {"window_id": "cash_start_2025", "formation_start": WINDOW["start"], "start_date": str(dates[1].date()), "end_date": WINDOW["end"], "expected_return_sessions": 242}
        records = _read(chain["original_recent_policies_ref"])["records"]
        record = deepcopy(next(r for r in records if r["definition_id"] == "I28-B01" and r["role"] == "candidate"))
        frozen = next(r for r in chain["selected"] if r["definition_id"] == "I28-B01")
        _require(record["policy_hash"] == frozen["policy_hash"] and record["execution_policy"] == frozen["execution_policy"], "policy identity changed")
        record["targets_ref"] = frozen["targets_verified_CAS_ref"]
        weights, decisions = original.cohort_targets(record, cohort, calendar, ROOT)
        quotes = pd.read_parquet(_checked(runtime["sources"]["quotes"]))
        quotes = quotes[quotes.source_admitted].copy()
        quotes.trade_date = pd.to_datetime(quotes.trade_date)
        events = _read(runtime["sources"]["events"])
        equal = original.equal_gross_targets(weights, original.formation_availability(quotes))
        symbols = record["execution_policy"]["symbol_order"]
        _require(list(weights.columns) == symbols and weights.index.equals(dates), "original target order/window differs")
        sources = {k: v["sha256"] for k, v in runtime["sources"].items()}
        sources.update(original_contract=chain["original_contract_ref"]["sha256"], original_screening=chain["original_screening_ref"]["sha256"], original_policy=record["targets_ref"]["sha256"], original_recent54=chain["original_code_ref"]["sha256"], public_static_adapter=case["shim_ref"]["sha256"])
        roles = []
        for role, direction, target in (("candidate_raw", "I28-B01__raw", weights), ("equal_gross_raw", "I28-B01__equal_raw", equal)):
            inner = original.HistoricalWeightAccount(quotes[quotes.ts_code.isin(symbols)], [e for e in events if e["symbol"] in symbols], weights.index, record["execution_policy"], sources)
            native = shim.HistoricalPublicAccount(inner, WINDOW)
            details = {"decisions": decisions, "decision_mode": "frozen_weights_with_execution_open_sizing", "receipt": pd.DataFrame({"formation_date": decisions, "policy_hash": record["policy_hash"], "direction": direction, "fixed_k": frozen["k"], "original_contract_sha256": chain["original_contract_ref"]["sha256"]}), "original_cohort": cohort, "original_record": record, "original_criteria": contract["criteria"], "original_statistics": contract["statistics"], "formal_eligible": False, "sample_status": contract["sample_status"], "boundary": contract["boundary"]}
            native.preflight(target, details)
            roles.append({"role": role, "adapter": native, "targets": target, "details": details})
    # PeriodTrend's original relative import writes this module alias. Keep its
    # original globals on the returned object without contaminating another
    # model's persistent-worker factory cache.
    previous_bridge = sys.modules.get("original_trend_bridge")
    try:
        base_module = _load(_checked(case["base_code_ref"]), "_engineering_original_recent54_true_base")
        base = base_module.PeriodTrend({"catalog_ref": case["base_catalog_ref"]}, WINDOW)
    finally:
        if previous_bridge is None:
            sys.modules.pop("original_trend_bridge", None)
        else:
            sys.modules["original_trend_bridge"] = previous_bridge
    bt, bd = base.base_targets()
    _require(base.sessions.equals(dates) and base.initial_cash == 100000., "true original Base calendar/capital differs")
    base.preflight(bt, bd)
    roles.append({"role": "true_deployed_Base", "adapter": base, "targets": bt, "details": bd})
    adapter = Recent54EngineeringBundle(roles, case)
    result = {"adapter": adapter, "targets": weights, "details": roles[0]["details"], "sessions": dates,
              "source_refs": _unique_refs([*case["input_refs"], _ref(__file__), cfg["inputs_manifest_ref"]]),
              "engineering_only": True, "original_roles": roles}
    adapter.preflight(result["targets"], result["details"])
    return result
