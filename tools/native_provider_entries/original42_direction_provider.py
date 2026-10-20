"""UNEXECUTED NAS case14: one original direction, three original scenarios.
Engineering-only direct constructors. No research shim.prepare/authorization.
"""
from copy import deepcopy
from pathlib import Path
import json
import sys
import hashlib
import importlib.util
from importlib.machinery import SourceFileLoader

ROOT = Path("D:/git/quant-research")
STATIC = {"path": r"\\fnos\backtesting_archive\quant_research\maintenance\native-provider-benchmark-preparation-20261020\recent54-original42-full2025-static-input-design-v1\case.Original42-full2025.STATIC-v2.json",
          "sha256": "8e27eedf5f3864739a256bbff93e63fe0cb62875f4cf8021172a6a280a8ace5e", "bytes": 74147}
ORIGINAL_REFS = {
  "original_scope_ref": {
    "path": "D:\\git\\quant-research\\reports\\all-lane-period-coverage-20261006\\native-Trend54-original-2021-2025-saved-source-Pure-associated-static-20261015\\fixed-five-original-windows-and-eighteen-source-pins.FALSE.json",
    "sha256": "bf738b7916eff6f59cc13f2863e3c002304cf0efcd582b9db27d85ae51a8dec8",
    "bytes": 63746
  },
  "shim_ref": {
    "path": "D:\\git\\quant-research\\tools\\research\\all-lane-period-coverage-20261006\\native-Trend54-original-2021-2025-saved-source-Pure-associated-static-20261015\\recent54_public_adapter.py",
    "sha256": "3140a9ae2fcbbcb65ee6790cfa1fa893aee689433cd88dc7acde7cdb02f551b5",
    "bytes": 19256
  },
  "base_code_ref": {
    "path": "D:\\git\\quant-research-period-coverage-20261006\\tools\\research\\all-lane-period-coverage-20261006\\trend_period_provider.py",
    "sha256": "20e5cc2b3a27ca27fffd8481c594524c05fabc0d2a9c2d4d4ca5c59d326bfdab",
    "bytes": 6823
  },
  "base_catalog_ref": {
    "path": "D:\\git\\quant-research-period-coverage-20261006\\artifacts\\all-lane-period-coverage-20261006\\trend-period-delivery\\catalog.json",
    "sha256": "2e3d9de006334f1d444e212cba61424270d1a6448ad0ad050e5603bdbae6b3ea",
    "bytes": 3756884
  }
}
WINDOW = {"start": "2025-01-02", "end": "2025-12-31"}
SCENARIOS = [{"name": "normal", "cost": 1., "delay": 1, "withdrawal": False},
             {"name": "cost", "cost": 2., "delay": 1, "withdrawal": False},
             {"name": "delay", "cost": 1., "delay": 2, "withdrawal": False}]
ORDER = ("trend_history_inventory", "trend_account", "trend_early_definitions", "trend_review",
         "trend_history_targets", "trend_history_worker", "trend_funded_packages", "trend_native_runtime",
         "trend_native_accounts", "trend_cohort_native", "trend_risk_recent")
SELECTED = [("I28-B01", .31460820511546433), ("I35-B02", .3156867668528198), ("I40-02", .31664432687689387)]
DIRECTIONS = [did + "__" + mode for did, _ in SELECTED for mode in ("raw", "scaled", "equal_raw", "equal_scaled")] + ["base", "cash"]


def require(value, message):
    if not value:
        raise ValueError("Original42 engineering: " + message)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def checked(ref):
    require(isinstance(ref, dict) and {"path", "sha256"} <= set(ref), "exact original reference required")
    path = Path(ref["path"])
    require(path.is_file(), "missing exact original file: " + str(path))
    require(("bytes" not in ref or path.stat().st_size == ref["bytes"]) and sha(path) == ref["sha256"],
            "original bytes changed: " + str(path))
    return path


def reference(path):
    path = Path(path).absolute()
    return {"path": str(path), "sha256": sha(path), "bytes": path.stat().st_size}


def read(ref):
    return json.loads(checked(ref).read_bytes())


def unique(refs):
    result = {}
    for ref in refs:
        path = checked(ref)
        actual = {"path": str(path.absolute()), "sha256": ref["sha256"], "bytes": path.stat().st_size}
        key = str(path.absolute()).casefold()
        require(key not in result or result[key] == actual, "conflicting original path pins")
        result[key] = actual
    return list(result.values())


def save(path, value):
    path = Path(path)
    require(not path.exists(), "immutable output already exists: " + str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
    return reference(path)


def load(path, name):
    require(name != "quant_research" and not name.startswith("quant_research."), "runtime modules must use normal installed Main import")
    spec = importlib.util.spec_from_file_location(name, path, loader=SourceFileLoader(name, str(path)))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    exec(compile(Path(path).read_bytes(), str(path), "exec"), module.__dict__)
    return module


def installed_runtime(manifest_ref):
    """Actual normal-import installed Main, never a NAS candidate overlay."""
    workspace = ROOT.resolve(strict=True)
    require(Path(__file__).resolve(strict=True).is_relative_to(workspace), "case14 helper must itself be installed inside Main")
    require(checked(manifest_ref).stat().st_size <= 65536, "small installed-runtime manifest required")
    pins = read(manifest_ref)
    require(set(pins) == {"native", "registry", "execution", "pool", "helper", "stock_entry", "stock_test", "stock_template"}, "exact8 installed-runtime refs required")
    for key, r in pins.items():
        require(isinstance(r, dict) and set(r) == {"path", "sha256", "bytes"} and isinstance(r["path"], str) and type(r["bytes"]) is int and r["bytes"] >= 0 and isinstance(r["sha256"], str) and len(r["sha256"]) == 64 and all(c in "0123456789abcdef" for c in r["sha256"]), "strict installed source ref: " + key)
        path = Path(r["path"])
        require(path.is_absolute() and path.is_relative_to(workspace) and checked(r).resolve(strict=True).is_relative_to(workspace), "installed source must physically remain inside Main: " + key)
    modules = {key: importlib.import_module(name) for key, name in (
        ("native", "quant_research.continuity.native_execution_rules"),
        ("execution", "quant_research.continuity.execution"),
        ("pool", "quant_research.continuity.provider_pool"))}
    for key, module in modules.items():
        path = checked(pins[key]).resolve(strict=True)
        require(Path(module.__file__).resolve(strict=True) == path and Path(module.__spec__.origin).resolve(strict=True) == path and sys.modules.get(module.__name__) is module, "actual normal-import Main module differs: " + key)
    require(Path(modules["native"].__file__).resolve().with_name("native_execution_rule_profiles.json") == checked(pins["registry"]).resolve(strict=True), "actual adjacent Main registry differs")
    modules["native"]._registry()
    return {"refs": pins, "modules": modules}

def _refs(value):
    if isinstance(value, dict):
        if {"path", "sha256"} <= value.keys():
            yield value
        else:
            for v in value.values():
                yield from _refs(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from _refs(v)

def enumerate_cases(root=None):
    return [{"case_id": "Original42-2025-" + r, "original_direction": r,
             "cohort": "cash_start_2025", "lane": "trend_following", "window": deepcopy(WINDOW),
             "capital": 100000., "scenarios": deepcopy(SCENARIOS),
             "model_kind": "PeriodTrend_saved_Base" if r == "base" else "HistoricalPublicAccount",
             "authority_scope": "engineering_fixture_only_no_Source_or_money_authority"} for r in DIRECTIONS]

def _base_source88_route(chain):
    # Exact existing Source88 -> old83 binding -> native fallback route, not a
    # newly approved Base or a generic cash replacement.
    descriptor_ref = chain["saved_Source88_provider_ref"]
    descriptor = read(descriptor_ref)
    old_ref = descriptor["config"]["old_provider_ref"]; old = read(old_ref)
    binding_ref = old["config"]["source83_binding_ref"]; binding = read(binding_ref)
    fallback_ref = binding["original_deployed_provider"]["config"]["fallback_provider_ref"]
    fallback = read(fallback_ref); catalog_ref = fallback["config"]["native"]["catalog_ref"]
    expected = ORIGINAL_REFS["base_catalog_ref"]
    require(all(catalog_ref[k] == expected[k] for k in ("path", "sha256")) and
            ("bytes" not in catalog_ref or catalog_ref["bytes"] == expected["bytes"]), "original Source88 genuine Base catalog route changed")
    return [descriptor_ref, old_ref, binding_ref, fallback_ref]

def materialize_inputs(out_NAS, *, installed_runtime_manifest_ref):
    """Future explicit setup only. Hash existing finite graph; no prepare/replay."""
    out = Path(out_NAS)
    require(str(out).startswith("\\\\"), "NAS output required")
    actual_runtime = installed_runtime(installed_runtime_manifest_ref)
    runtime_refs = actual_runtime["refs"]
    source = read(STATIC)
    chain_ref = source["actual_original_provider_template"]["config"]["original_chain_ref"]
    chain, scope = read(chain_ref), read(ORIGINAL_REFS["original_scope_ref"])
    all_refs = unique([*source["source_refs"], STATIC, installed_runtime_manifest_ref, *runtime_refs.values(), reference(__file__)])
    # Explicit finite original graph. Resolve old two-key records only by the
    # same SHA in this already-pinned inventory; never search a drive/network.
    by_sha = {}
    for r in all_refs:
        by_sha.setdefault(r["sha256"], []).append(r)
    def canonical(r):
        candidates = by_sha.get(r["sha256"], [])
        matching = [v for v in candidates if str(Path(v["path"])).casefold() == str(Path(r["path"])).casefold()]
        if matching:
            return matching[0]
        require(candidates, "required original input absent from finite121 graph: " + str(r))
        return candidates[0]
    runtime = read(chain["original_runtime_ref"])
    records = read(chain["original_recent_policies_ref"])["records"]
    base_route = _base_source88_route(chain)
    catalog = read(ORIGINAL_REFS["base_catalog_ref"])
    period = catalog["cohorts"]["cash_start_2025"]
    require(period["window"] == WINDOW, "complete original Base cohort changed")
    gate = read(canonical(period["admission_ref"]))
    base_runtime = read(canonical(gate["runtime_ref"]))
    common = [chain_ref, STATIC, installed_runtime_manifest_ref, *[runtime_refs[k] for k in ("native", "registry", "execution", "pool")], reference(__file__),
              ORIGINAL_REFS["original_scope_ref"]]
    cases = []
    for case in enumerate_cases():
        direction = case["original_direction"]
        if direction == "base":
            case["assets"] = list(gate["ready_symbols"])
            # Only this cohort's original saved Base; not all catalog providers.
            needed = [*common, *base_route, ORIGINAL_REFS["base_code_ref"], ORIGINAL_REFS["base_catalog_ref"],
                      *list(_refs({k: catalog[k] for k in ("account_code_ref", "base_protocol_ref")})),
                      period["admission_ref"], gate["runtime_ref"], *[r for r in gate["account_code_refs"] if r["sha256"] == catalog["account_code_ref"]["sha256"]],
                      *list(_refs(base_runtime["sources"])), *list(_refs(period["base_accounts"])),
                      {"path": str(Path(ORIGINAL_REFS["base_code_ref"]["path"]).parents[2] / "trend_provider.py"),
                       "sha256": "e25e276f99d39e3483b38af9a9834b93339430896088722e96ad7bfa820cb4ce"}]
        else:
            did = next(d for d, _ in SELECTED if (direction == "cash" and d == "I40-02") or direction.startswith(d + "__"))
            row = [r for r in records if r["definition_id"] == did and r["role"] == "candidate"]
            require(len(row) == 1, "ambiguous original policy")
            frozen = next(r for r in chain["selected"] if r["definition_id"] == did)
            case["assets"] = list(row[0]["execution_policy"]["symbol_order"])
            needed = [*common, ORIGINAL_REFS["shim_ref"], *list(_refs(chain["original_modules"])),
                      *[chain[k] for k in ("original_code_ref", "original_screening_ref", "original_contract_ref", "original_runtime_ref",
                         "original_recent_policies_ref", "original_old_source_gate_ref", "original_recent_source_gate_ref")],
                      *list(_refs(runtime["sources"])), frozen["targets_verified_CAS_ref"],
                      *row[0]["source_refs"], *([row[0]["extension_ref"]] if row[0].get("extension_ref") else [])]
        case.update({**ORIGINAL_REFS, "original_chain_ref": chain_ref,
                     "input_refs": unique([canonical(r) for r in needed]),
                     "original_Pure_ids": None, "old_Pure_identity_claim": False})
        cases.append(case)
    return save(out / "inputs.json", {"schema": "Original42_direction_jobs_inputs_v2_installed_Main",
        "bridge_ref": reference(__file__), "cases": cases, "source_refs": all_refs,
        "installed_runtime_manifest_ref": installed_runtime_manifest_ref,
        "direction_order": list(DIRECTIONS), "logical_jobs_per_cohort": 14,
        "logical_scenario_slots_per_cohort": 42, "original_pair_slots_per_cohort": 36,
        "not_executed": True, "research_authorization": False,
        "Base_boundary": "original saved8 table materialization/audit, not new Base computation"})

def _original_context(case):
    from quant_research.continuity.execution import provider_dependencies
    chain = read(case["original_chain_ref"])
    modules = {name: chain["original_modules"][name] for name in ORDER}
    return chain, provider_dependencies({"entrypoint": chain["original_code_ref"], "dependencies": list(modules.values()),
        "dependency_modules": modules, "dependency_mode": "frozen"}, ROOT, strict=True)

def prepare(request):
    import pandas as pd
    from quant_research.runner import account_identity
    from quant_research.adapters.storage import json_value
    require(request.get("mandate", {}).get("purpose") == "engineering_fixture", "research purpose rejected")
    require(request["lane"] == "trend_following" and request["window"] == WINDOW and
            request["execution"]["initial_cash"] == 100000., "only complete original2025/100000")
    cfg = request["config"]
    require(set(cfg) == {"case_id", "inputs_manifest_ref", "original_direction"}, "exact one-direction configuration")
    inputs = read(cfg["inputs_manifest_ref"])
    actual_runtime = installed_runtime(inputs["installed_runtime_manifest_ref"])
    require(inputs["bridge_ref"] == reference(__file__) and inputs["direction_order"] == DIRECTIONS, "frozen helper/role inventory changed")
    cases = [c for c in inputs["cases"] if c["case_id"] == cfg["case_id"] and c["original_direction"] == cfg["original_direction"]]
    require(len(cases) == 1 and cfg["original_direction"] in DIRECTIONS, "one original direction required")
    case, direction = cases[0], cfg["original_direction"]
    for r in case["input_refs"]:
        checked(r)
    if direction == "base":
        _base_source88_route(read(case["original_chain_ref"]))
        previous = sys.modules.get("original_trend_bridge")
        try:
            module = load(checked(case["base_code_ref"]), "_case14_original_Base_" + case["base_code_ref"]["sha256"])
            native = module.PeriodTrend({"catalog_ref": case["base_catalog_ref"]}, WINDOW)
        finally:
            if previous is None:
                sys.modules.pop("original_trend_bridge", None)
            else:
                sys.modules["original_trend_bridge"] = previous
        target, details = native.base_targets()
        dates = native.sessions
    else:
        chain, scope = read(case["original_chain_ref"]), read(case["original_scope_ref"])
        _, context = _original_context(case)
        with context:
            original = sys.modules["trend_risk_recent"]
            shim = load(checked(case["shim_ref"]), "_case14_original_public_" + case["shim_ref"]["sha256"])
            require(shim.DIRECTIONS == DIRECTIONS, "original role order drift")
            runtime, contract = read(chain["original_runtime_ref"]), read(chain["original_contract_ref"])
            require(contract == original.prepare({"config": {"contract_ref": chain["original_contract_ref"]}}), "original contract changed")
            require(contract["formal_eligible"] is False and contract["sample_status"] == "post_selection_historical_development", "original scientific boundary")
            for name in ("original_old_source_gate_ref", "original_recent_source_gate_ref"):
                gate = read(chain[name])
                require(gate["status"] == "passed" and gate["initial_cash"] == 100000., "original historical gate/capital")
            old_gate, recent_gate = read(chain["original_old_source_gate_ref"]), read(chain["original_recent_source_gate_ref"])
            require(old_gate["source_gate_before_candidate_design"] is True, "original source-before-design gate")
            require(old_gate["runtime_ref"]["sha256"] == recent_gate["runtime_ref"]["sha256"] == chain["original_runtime_ref"]["sha256"], "original runtime/gates binding")
            require(recent_gate["policy_manifest_ref"]["sha256"] == chain["original_recent_policies_ref"]["sha256"], "original recent policy admission")
            require(all(set(d for d, _ in SELECTED) <= set(g["ready_definition_ids"]) for g in (old_gate, recent_gate)), "original three definitions admission")
            require(contract["initial_cash"] == 100000. and contract["roles"] == list(shim.MODES) and contract["reused_screening_ref"]["sha256"] == chain["original_screening_ref"]["sha256"], "original contract/capital/roles/screening")
            require([(r["definition_id"], r["k"]) for r in read(chain["original_screening_ref"])["selected"]] == SELECTED, "original fixed selection drift")
            calendar = pd.DatetimeIndex(runtime["dates"])
            dates = calendar[(calendar >= WINDOW["start"]) & (calendar <= WINDOW["end"])]
            require(len(dates) == 243 and dates.strftime("%Y-%m-%d").tolist() == scope["allowed_periods"]["cash_start_2025"]["exact_original_scope_dates"], "243marks/242returns exact")
            cohort = {"window_id": "cash_start_2025", "formation_start": WINDOW["start"], "start_date": str(dates[1].date()), "end_date": WINDOW["end"], "expected_return_sessions": 242}
            did, k = next((d, k) for d, k in SELECTED if (direction == "cash" and d == "I40-02") or direction.startswith(d + "__"))
            rows = [r for r in read(chain["original_recent_policies_ref"])["records"] if r["definition_id"] == did and r["role"] == "candidate"]
            require(len(rows) == 1, "ambiguous original candidate")
            record = deepcopy(rows[0]); frozen = next(r for r in chain["selected"] if r["definition_id"] == did)
            require(record["policy_hash"] == frozen["policy_hash"] and record["execution_policy"] == frozen["execution_policy"] and record["targets_ref"]["sha256"] == frozen["targets_verified_CAS_ref"]["sha256"], "full policy/target pin")
            for r in [*record["source_refs"], *([record["extension_ref"]] if record.get("extension_ref") else [])]:
                shim.verify_original_record_evidence(r, scope, ROOT)
            record["targets_ref"] = frozen["targets_verified_CAS_ref"]
            weights, decisions = original.cohort_targets(record, cohort, calendar, ROOT)
            symbols = record["execution_policy"]["symbol_order"]
            require(weights.index.equals(dates) and list(weights.columns) == symbols, "original full targets/order")
            quotes = pd.read_parquet(shim.verify_original_record_evidence(runtime["sources"]["quotes"], scope, ROOT))
            quotes = quotes[quotes.source_admitted].copy(); quotes.trade_date = pd.to_datetime(quotes.trade_date)
            events = json.loads(shim.verify_original_record_evidence(runtime["sources"]["events"], scope, ROOT).read_bytes())
            # Only this requested target is constructed; no loop over other directions.
            if direction == "cash":
                target, decisions = weights * 0., pd.DatetimeIndex([weights.index[0]])
            else:
                mode = direction.split("__", 1)[1]
                target = original.equal_gross_targets(weights, original.formation_availability(quotes)) if mode.startswith("equal_") else weights
                if mode.endswith("scaled"):
                    target = target * k
            sources = {n: r["sha256"] for n, r in runtime["sources"].items()}
            sources.update(original_contract=chain["original_contract_ref"]["sha256"], original_screening=chain["original_screening_ref"]["sha256"], original_policy=record["targets_ref"]["sha256"], original_recent54=chain["original_code_ref"]["sha256"], public_static_adapter=case["shim_ref"]["sha256"])
            inner = original.HistoricalWeightAccount(quotes[quotes.ts_code.isin(symbols)], [e for e in events if e["symbol"] in symbols], dates, record["execution_policy"], sources)
            native = shim.HistoricalPublicAccount(inner, WINDOW)
            details = {"decisions": decisions, "decision_mode": "frozen_weights_with_execution_open_sizing", "receipt": pd.DataFrame({"formation_date": decisions, "policy_hash": record["policy_hash"], "direction": direction, "fixed_k": k, "original_contract_sha256": chain["original_contract_ref"]["sha256"]}), "original_cohort": cohort, "original_record": record, "original_criteria": contract["criteria"], "original_statistics": contract["statistics"], "formal_eligible": False, "sample_status": contract["sample_status"], "boundary": contract["boundary"]}
    require(len(dates) == 243 and native.initial_cash == 100000., "complete original cohort/capital")
    require(set(native.assets) <= set(request["constraints"]["assets"]), "original instrument mandate changed")
    native.preflight(target, details)
    raw_NI = {s["name"]: json_value(account_identity(native, target, details, cost=s["cost"], delay=s["delay"], withdrawal=False)) for s in SCENARIOS}
    p = {"adapter": native, "targets": target, "details": details, "sessions": dates,
         "source_refs": unique([*case["input_refs"], cfg["inputs_manifest_ref"], reference(__file__)]),
         "original_direction": direction, "raw_original_full_NI": raw_NI,
         "old_Pure_ids": None, "Base_saved_materialization": direction == "base"}
    projector = actual_runtime["modules"]["native"]
    native.execution_rules = projector.native_execution_rules(p, {"scenarios": SCENARIOS})
    native.scenarios = deepcopy(SCENARIOS)
    for s in SCENARIOS:
        after = json_value(account_identity(native, target, details, cost=s["cost"], delay=s["delay"], withdrawal=False))
        require(after == raw_NI[s["name"]], "adding non-NI execution_rules changed original full NI")
    return p

def _comparison_tables(self, books, variant):
    import pandas as pd
    from quant_research.adapters.storage import json_value
    # Same original describe/paired_metrics/ES/gates/block-evidence calls.
    descriptions, curves = {}, {}
    for role, table in books.items():
        descriptions[role], curves[role] = self.original.describe(table)
    pairs, checks = [], []
    for did, k in SELECTED:
        for mode in ("raw", "scaled"):
            role = did + "__" + mode
            a, b = curves[role], curves["base"]
            require(len(a) == len(b) == 242 and a.index.equals(b.index), "original full242 return pairs changed")
            paired = self.original.paired_metrics(a, b)
            control_role = did + "__equal_" + mode
            control_pair = self.original.paired_metrics(a, curves[control_role])
            es = lambda s: float(-s[s <= s.quantile(.05)].mean())
            crit, pm, bm = self.contract["criteria"], paired["candidate"], paired["control"]
            gates = dict(return_gap=paired["annual_return_gap"] >= crit["min_annual_return_gap" if variant == "normal" else "min_stress_return_gap"],
                volatility=paired["volatility_increment"] <= crit["max_volatility_increment"],
                drawdown=paired["drawdown_increment"] <= crit["max_drawdown_increment"],
                sharpe=(pm["sharpe"] is not None and bm["sharpe"] is not None and pm["sharpe"] - bm["sharpe"] >= crit["min_sharpe_gap"]) if variant == "normal" else True,
                cash=pm["total_return"] > 0, equal_gross=control_pair["annual_return_gap"] > 0, es95=es(a) <= 1.05 * es(b))
            evidence = self.original.block_evidence(a - b, block=self.contract["statistics"]["block_sessions"],
                draws=self.contract["statistics"]["bootstrap_draws"], seed=731) if variant == "normal" else None
            check = dict(definition_id=did, mode=mode, window_id="cash_start_2025", variant=variant, initial_cash=100000.,
                scale=k if mode == "scaled" else 1., **pm, base_total_return=bm["total_return"], base_annual_return=bm["annual_return"],
                base_volatility=bm["annual_volatility"], base_drawdown=bm["max_drawdown"], annual_return_gap=paired["annual_return_gap"],
                volatility_increment=paired["volatility_increment"], drawdown_increment=paired["drawdown_increment"],
                equal_gross_annual_gap=control_pair["annual_return_gap"], candidate_es95=es(a), base_es95=es(b),
                fees_cny=descriptions[role]["fees_cny"], gates=gates, all_tested_gates_pass=all(gates.values()),
                formal_eligible=False, paired_block_evidence=evidence)
            checks.append({"role": role, "variant": variant, "original_check_JSON": json.dumps(json_value(check), sort_keys=True, allow_nan=False)})
            for kind, other, result in (("actual_Base", "base", paired), ("same_gross_equal", control_role, control_pair)):
                pairs.append({"candidate_role": role, "control_role": other, "control_kind": kind, "variant": variant,
                    "return_sessions": len(a), "original_paired_metrics_JSON": json.dumps(json_value(result), sort_keys=True, allow_nan=False)})
    require(len(pairs) == 12 and len(checks) == 6, "original comparison obligation incomplete")
    return pd.DataFrame(pairs), pd.DataFrame(checks)


def rebuild_original_comparisons(books_by_scenario, inputs_ref):
    """Original full36pairs and18 combined checks; no adapter/targets prepared."""
    from types import SimpleNamespace
    inputs = read(inputs_ref); case = inputs["cases"][0]
    installed_runtime(inputs["installed_runtime_manifest_ref"])
    chain, context = _original_context(case)
    with context:
        owner = SimpleNamespace(original=sys.modules["trend_risk_recent"], contract=read(chain["original_contract_ref"]))
        result = {}
        for s in SCENARIOS:
            require(list(books_by_scenario[s["name"]]) == DIRECTIONS, "14 ordered persisted role books required")
            pairs, gates = _comparison_tables(owner, books_by_scenario[s["name"]], s["name"])
            result[s["name"]] = {"pairs": pairs, "gates": gates}
        return result