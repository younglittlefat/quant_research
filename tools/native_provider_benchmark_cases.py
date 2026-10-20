"""Offline engineering transport for six frozen native execution models.

No entry point calls a research runner, Central API, account store, or replay.
``prepare`` returns the original Stock adapter or an explicitly named bridge
whose replay/audit delegate to the original execution functions.  Restoring
historical paths is explicit, content checked, and never overwrites a file.
"""
from __future__ import annotations

import copy
import ast
import hashlib
import importlib
import importlib.util
import inspect
import json
import os
from pathlib import Path
import shutil
import sys
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
B = "all-lane-period-coverage-20261006"
NAS = Path(r"\\fnos\backtesting_archive\quant_research")
OBJECTS = NAS / "objects/sha256"
NAVIGATION = NAS / ("working/" + B + "/storage-nas-first-20261018/"
    "Agent-stock_gap_semantics-native-special-provider-offline-benchmark-design-20261020/"
    "case-descriptors-and-original-input-navigation.json")
P = Path("D:/git/quant-research-period-coverage-20261006")
WS = Path("D:/git/quant-research-period-pilot-stock-20261008")
STOCK_ASSOC = WS / ("tools/research/" + B + "/"
    "native-Stock-common19-partial84-Source-associated-entry-static-20261015/fixed-inputs.json")
STOCK_ASSOC_SHA = "88eb94f37fbe95569a32e3c92061ad7496e605e4a606d2f5f8280010198d3b24"
STOCK_CODE = P / ("tools/research/" + B + "/emn_period_provider_common19_partial84_Source_associated_Root_only.py")
STOCK_CODE_SHA = "30a08af275ba8491bd12826470739c1605da95fa2c9307f6c05c905f3340039b"


def _sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _ref(path):
    p = Path(path)
    return {"path": str(p.absolute()), "sha256": _sha(p), "bytes": p.stat().st_size}


def _checked(r):
    p = Path(r["path"])
    if _sha(p) != r["sha256"] or ("bytes" in r and p.stat().st_size != r["bytes"]):
        raise ValueError("Exact input changed: " + str(p))
    return p


def _read(r):
    return json.loads(_checked(r).read_bytes())


def _unique_refs(values):
    """Canonical strict refs, retaining the first deterministic path order."""
    result = {}
    for value in values:
        path = Path(value["path"]).absolute()
        reference = {"path": str(path), "sha256": value["sha256"], "bytes": path.stat().st_size}
        if "bytes" in value and value["bytes"] != reference["bytes"]:
            raise ValueError("Declared input byte count changed: " + str(path))
        key = str(path).casefold()
        if key in result and result[key] != reference:
            raise ValueError("Conflicting frozen identities: " + str(path))
        result[key] = reference
    return list(result.values())


def _input_identity(case):
    return hashlib.sha256(json.dumps(case["input_refs"], sort_keys=True,
        ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def _tool_code_refs(names):
    """Static closure of real local tools imported by the selected model."""
    found = {}
    pending = list(names)
    while pending:
        name = pending.pop()
        path = ROOT / "tools" / (name + ".py")
        if name in found or not path.is_file():
            continue
        found[name] = _ref(path)
        for node in ast.walk(ast.parse(path.read_bytes())):
            imported = ([a.name.split(".")[0] for a in node.names] if isinstance(node, ast.Import)
                        else [node.module.split(".")[0]] if isinstance(node, ast.ImportFrom) and node.module else [])
            pending.extend(n for n in imported if (ROOT / "tools" / (n + ".py")).is_file())
    return [found[n] for n in sorted(found)]


def _execution_rules(native, jobs, case):
    """Stable execution semantics only; all economic inputs stay in full NI."""
    role_types = {"candidate": "candidate", "control": "matched_control",
                  "reverse": "reverse_control", "parent": "historical_parent_control",
                  "deployed_base": "deployed_base", "base_source_version": "source_version_base",
                  "no_confirmation": "no_confirmation_control",
                  "inverse_confirmation": "inverse_confirmation_control",
                  "route_permutation": "route_permutation_control"}
    roles = [{"ordinal": i, "role_type": role_types.get(j["role"], "control"),
              "cost": j["cost"], "delay": j["delay"], "withdrawal": j["withdrawal"]}
             for i, j in enumerate(jobs)]
    replay_file = Path(inspect.getsourcefile(native.replay)).name
    if replay_file in ("fire_complements.py", "fire_reference.py"):
        for role, job in zip(roles, jobs):
            daily = replay_file == "fire_reference.py" or job["details"].get("mode") == "deployed_daily_carry"
            role.update(target_policy="DailyCarryPolicy" if daily else "TargetPolicy",
                        slot_limit=100000 if daily else 14,
                        preflight_reserve_fraction=.08)
    code = {r["sha256"] for r in case["input_refs"] if Path(r["path"]).suffix == ".py"}
    code.add(_sha(__file__))
    for name in native.computation_dependencies:
        path = ROOT / "src/quant_research" / name
        if path.suffix == ".py":
            code.add(_sha(path))
    if isinstance(native, FrozenFrameworkBenchmarkBridge):
        shared = ("markets/etf_account.py", "markets/etf_session.py", "core/audit.py", "core/source_audit.py")
    elif isinstance(native, FrozenSpecialBenchmarkBridge):
        shared = ()  # Original specialized tool/script code closure is above.
    else:
        shared = ("markets/cash_account.py", "markets/book.py", "markets/execution_policy.py",
                  "markets/trading_units.py", "markets/share_exchange.py", "core/share_exchange_audit.py",
                  "core/audit.py", "core/source_audit.py")
    code.update(_sha(ROOT / "src/quant_research" / name) for name in shared)
    for method in (native.preflight, native.replay, native.audit):
        path = inspect.getsourcefile(method)
        if path:
            code.add(_sha(path))
    # Strategy IDs, source references, dates, required symbol identities and
    # symbol_order remain in the original adapter/role NI and input authority.
    # Only genuine execution parameters from native config may enter this map.
    config = getattr(native, "config", {})
    keys = ("execution_units", "slot_limit", "liquidity_mode", "reserve_fraction",
            "decision_time", "execution_time", "timezone", "cost_multiple",
            "delay_sessions", "withdrawal", "minimum_order_notional")
    fixed = {k: copy.deepcopy(config[k]) for k in keys if k in config}
    rules = {"schema": "native_benchmark_stable_execution_rules_v1",
             "native_execution_model": type(native).__name__, "engine_code_sha256": sorted(code),
             "ordered_roles": roles, "mandated_initial_cash": native.initial_cash,
             "native_execution_config": fixed,
             "execution_units": getattr(native, "execution_units", None),
             "slot_limit": getattr(native, "slot_limit", None),
             "required_instrument_count": len(getattr(native, "required_instruments", ())),
             "symbol_order_policy": "unchanged original input order retained in complete role NI",
             "cash_and_rights_contract": "original replay, original complete audit, no financial simplification",
             "failure_contract": "original source, cash, partial, NULL and held-mark rejections propagate"}
    clock = getattr(native, "clock", None)
    if clock is not None:
        rules["clock"] = {k: getattr(clock, k) for k in ("decision_time", "execution_time", "timezone")}
    if isinstance(native, FrozenFrameworkBenchmarkBridge):
        rules.update(execution_policy="original framework confirmation controls and native ETF account",
                     symbol_count=len(jobs[0]["targets"].columns),
                     clock={"execution": "scheduled_0930", "delay": "original session lag", "dividends": "pay_close"},
                     fee_contract={"brokerage_rate": .0003, "minimum_CNY": 5.,
                                   "native_total_cost_bps": [8, 13], "adverse_price_bps": [5, 10]},
                     target_sizing="original private-globals bound replay and affordable_quantity")
    elif isinstance(native, FrozenSpecialBenchmarkBridge):
        rules.update(execution_policy="original " + native.kind + " execution",
                     symbol_count=len(native.symbols),
                     clock={"ETF": "original delayed open", "option": "original close roll" if native.kind == "option" else None,
                            "routing": "original native open/close events" if native.kind == "routing" else None},
                     fee_contract={"ETF_brokerage_rate": .0003, "ETF_minimum_CNY": 5.,
                                   "original_option_or_route_code_is_authoritative": True},
                     minimum_order_notional_CNY=1000.)
        if native.kind == "option":
            rules["option_contract"] = {"fee_per_contract_CNY": 5., "slippage_bps_times_cost": 50.,
                "integer_tranches": True, "shared_cash_and_original_margin_required": True,
                "original_expiry_and_combination_release_STOPS": True}
        else:
            rules["control_dependency"] = "candidate normal then original route permutation; same bundle, original role order"
    else:
        rules.update(execution_policy="original native cash account and original target policy",
                     symbol_count=len(native.market.codes),
                     fee_contract="original cash_account.transaction_cost and FIFO dividend tax, code SHA above",
                     liquidity_mode=fixed.get("liquidity_mode", "adv20_1pct"),
                     rights_contract="original record/ex/pay, FIFO, split/odd and noncash rights audits",
                     reserve_contract="original cash_account withdrawal reserve and forced-sale rules")
        event = getattr(native, "share_exchange", None)
        if event is not None:
            rules["share_exchange"] = {"old_code": event.old_code, "new_code": event.new_code,
                "endpoint": event.endpoint, "protocol_sha256": event.protocol_sha,
                "frozen_source_sha256": event.source_sha}
    return rules


def _json(path, value):
    p = Path(path)
    if p.exists():
        raise FileExistsError(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    return _ref(p)


def _cas(sha):
    return OBJECTS / sha[:2] / sha[2:4] / sha


def _main_candidate(logical):
    text = str(logical).replace("\\", "/")
    for marker in ("/tools/", "/reports/", "/artifacts/", "/src/"):
        if marker in text:
            yield ROOT / marker.lstrip("/") / text.split(marker, 1)[1]


class _Transport:
    def __init__(self, out):
        self.out = Path(out)
        if not str(self.out).startswith("\\\\"):
            raise ValueError("out_NAS must be a complete UNC path")
        self.out.mkdir(parents=True, exist_ok=True)
        self.rows = {}
        self.used = set()

    def source(self, r):
        sha = r["sha256"]
        candidates = [_cas(sha), Path(r["path"]), *_main_candidate(r["path"])]
        for p in candidates:
            if p.is_file() and ("bytes" not in r or p.stat().st_size == r["bytes"]) and _sha(p) == sha:
                return p
        raise FileNotFoundError("Missing exact source: " + json.dumps(r))

    def restore(self, r, *, regular=None):
        """Code is an actual old-path file; large data is a NAS-backed symlink."""
        logical = Path(r["path"])
        key = str(logical.absolute()).casefold()
        self.used.add(key)
        if key in self.rows:
            row = self.rows[key]
            if row["logical_ref"]["sha256"] != r["sha256"]:
                raise ValueError("Two identities for one historical path")
            return logical
        if logical.exists():
            _checked(r)  # Never replace even a same-named different-byte file.
            mode = "existing_exact"
        else:
            src = self.source(r)
            logical.parent.mkdir(parents=True, exist_ok=True)
            regular = (logical.suffix.lower() == ".py" or
                       src.stat().st_size <= 1024 * 1024) if regular is None else regular
            if regular:
                with logical.open("xb") as dest, src.open("rb") as source:
                    shutil.copyfileobj(source, dest, 1024 * 1024)
                mode = "exact_small_file_restored"
            else:
                if not str(src).startswith("\\\\"):
                    staged = self.out / "objects" / r["sha256"]
                    if not staged.exists():
                        staged.parent.mkdir(parents=True, exist_ok=True)
                        with staged.open("xb") as dest, src.open("rb") as source:
                            shutil.copyfileobj(source, dest, 1024 * 1024)
                    _checked({"path": str(staged), "sha256": r["sha256"]})
                    src = staged
                try:
                    logical.symlink_to(src)
                except OSError as exc:
                    raise OSError("Historical file symlink failed; no fallback: " + str(logical)) from exc
                mode = "NAS_file_symlink"
            _checked(r)
        actual = _ref(logical)
        self.rows[key] = {"logical_ref": actual, "physical_ref": _ref(logical.resolve()), "mode": mode}
        return logical

    def read(self, r, **kw):
        return json.loads(self.restore(r, **kw).read_bytes())

    def snapshot(self, logical, manifest_ref, name):
        """Snapshot checks require every resolved member to stay inside its root."""
        logical = Path(logical)
        manifest = json.loads(self.source(manifest_ref).read_bytes())
        if not logical.exists():
            physical = self.out / "snapshots" / name
            physical.mkdir(parents=True, exist_ok=True)
            for entry in manifest["entries"].values():
                target = physical / entry["file"]
                expected = {"path": str(logical / entry["file"]), "sha256": entry["sha256"]}
                source = self.source(expected)
                if not target.exists():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with target.open("xb") as dest, source.open("rb") as stream:
                        shutil.copyfileobj(stream, dest, 1024 * 1024)
                _checked({"path": str(target), "sha256": entry["sha256"]})
            target = physical / "manifest.json"
            # The manifest may already be restored as an old-path small file.
            if not target.exists():
                shutil.copyfile(self.source(manifest_ref), target)
            if logical.exists():
                raise FileExistsError("Snapshot appeared during transport: " + str(logical))
            logical.parent.mkdir(parents=True, exist_ok=True)
            logical.symlink_to(physical, target_is_directory=True)
        for entry in manifest["entries"].values():
            self.restore({"path": str(logical / entry["file"]), "sha256": entry["sha256"]})
        self.restore(manifest_ref)
        return manifest


def enumerate_cases(root=None):
    """Pure JSON descriptors; enumeration has no materialization or imports."""
    navigation = json.loads(NAVIGATION.read_bytes())
    bridge = _ref(__file__)
    result = []
    for original in navigation["cases"]:
        case = copy.deepcopy(original)
        case["native_provider"] = case.pop("provider")
        case["provider"] = {"entrypoint": bridge, "function": "prepare",
                            "config": {"case_id": case["case_id"], "inputs_manifest_ref": None},
                            "dependency_mappings": case["native_provider"].get("dependency_modules", {})}
        case["authority_scope"] = {"offline_engineering_only": True, "Central_writes": False,
                                   "research_Source_Pure_M_N_PUBLIC": False}
        result.append(case)
    return result


def _stock_materialize(t, cases):
    t.restore({"path": str(STOCK_CODE), "sha256": STOCK_CODE_SHA, "bytes": 17867}, regular=True)
    association = t.read({"path": str(STOCK_ASSOC), "sha256": STOCK_ASSOC_SHA, "bytes": 5562})
    fixed = t.read(association["original_fixed_ref"])
    original = t.read(fixed["original_Stock15_fixed_ref"])
    catalog = t.read(fixed["catalog_ref"])
    for key in ("original_period_provider_ref", "original_cash_provider_ref"):
        t.restore(fixed[key], regular=True)
    for key in ("accepted84_ref", "retained36_ref", "actual_Pure_result_ref", "original_Source68_mandate_ref"):
        t.restore(association[key])
    config = cases[0]["native_provider"]["config"]
    auth = t.read(config["Root_source_permission_ref"])
    for r in auth["Root_actual_input_value_and_provider_read_refs"]:
        t.restore(r)
    common = t.read(config["common_result_ref"])
    t.restore(config["native_formation_calendar_ref"])
    # Do not create the manifest's parent before linking the complete snapshot.
    manifest_ref = common["candidate_manifest_ref"]
    manifest = json.loads(t.source(manifest_ref).read_bytes())
    snapshot = Path(common["snapshot_root"]) / "stocks"
    physical = t.out / "snapshots/stock-common19/stocks"
    if not snapshot.exists():
        physical.mkdir(parents=True, exist_ok=True)
        for entry in manifest["entries"].values():
            r = {"path": str(snapshot / entry["file"]), "sha256": entry["sha256"]}
            source = t.source(r)
            target = physical / entry["file"]
            if not target.exists():
                with target.open("xb") as dest, source.open("rb") as stream:
                    shutil.copyfileobj(stream, dest, 1024 * 1024)
            _checked({"path": str(target), "sha256": entry["sha256"]})
        if not (physical / "manifest.json").exists():
            shutil.copyfile(t.source(manifest_ref), physical / "manifest.json")
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        snapshot.symlink_to(physical, target_is_directory=True)
    t.restore(manifest_ref)
    for entry in manifest["entries"].values():
        t.restore({"path": str(snapshot / entry["file"]), "sha256": entry["sha256"]})
    definition = next(v for v in catalog["items"].values() if v["experiment"]["item_id"] == "EMN54-01")
    for row in definition["directions"].values():
        for table in ("targets", "receipt"):
            t.restore(catalog["files"][row["tables"][table]])
        for name in ("frozen_targets", "formation_receipt"):
            t.restore(row["original_refs"][name])
    t.restore(config["source_control_targets_ref"])
    annual = next(v for v in original["annual_daily_original_refs"] if v["cohort"] == "cash_start_2020")
    transports = {r["sha256"]: r["actual_ref"] for r in original["target_receipt_transport"]}
    for name in ("targets_ref", "receipt_ref"):
        t.restore(transports[annual[name]["sha256"]])
    t.restore(annual["decisions_ref"])
    mandate = json.loads(t.restore(association["original_Source68_mandate_ref"]).read_bytes())
    for case in cases:
        case["native_request"] = {"lane": "equity_market_neutral", "window": case["window"],
            "execution": mandate["execution"], "constraints": mandate["constraints"],
            "mandate": mandate, "experiment": definition["experiment"], "require_dependency_modules": True}
        # Only request fields actually consumed by prepare are needed; the full
        # immutable mandate remains a strict input ref, not duplicated 32 MB.
        case["native_request"].pop("mandate")
        case["native_request"]["mandate_ref"] = association["original_Source68_mandate_ref"]
    return fixed


def _trend_path(r):
    text = r["path"].replace("\\", "/")
    prefix = "D:/git/quant-research-worktrees/trend-continuous/"
    return ROOT / text[len(prefix):] if text.startswith(prefix) else Path(r["path"])


def _restore_trend(t, r):
    # The original strings remain in requests. Restore their actual old paths.
    return t.restore(r)


def _framework_materialize(t, case):
    workload = _read(case["request_builder"]["source_workload_ref"])
    for key in ("quote_ref", "actions_ref", "runtime_ref", "parent_admission_ref"):
        _restore_trend(t, workload[key])
    parent = json.loads(Path(workload["parent_admission_ref"]["path"]).read_bytes())
    gate = t.read(parent["source_admission_ref"])
    for r in gate.get("preparations", [])[:1]:
        t.restore(r)
    contract = _read(case["request_builder"]["contract_ref"])
    specs = [r for r in workload["records"] if r["definition_id"] == "T42-01"]
    for record in specs:
        t.restore(record["targets_ref"])
    case["frozen_workload"] = workload
    case["frozen_records"] = specs
    case["frozen_contract_ref"] = case["request_builder"]["contract_ref"]
    case["cohort"] = next(c for c in contract["cohorts"] if c["window_id"] == "nonoverlap_01")


def _special_materialize(t, case):
    w = _read(case["request_builder"]["source_workload_ref"])
    contract = _read(case["request_builder"]["actual_batch_contract_ref"])
    runtime = t.read(w["runtime_ref"])
    for r in runtime["sources"].values():
        t.restore(r)
    t.restore(case["targets_ref"])
    t.restore(case["context_ref"])
    if case["model_kind"].startswith("I11"):
        t.restore(contract["option_quotes_ref"])
    for r in case["native_provider"]["dependency_mappings"]:
        t.restore(r, regular=True)
    case["frozen_workload"] = w
    case["frozen_contract"] = contract
    case["native_dependency_refs"] = _original_scripts(case)


def _fire_materialize(t, case):
    provider = case["native_provider"]
    t.restore(provider["entrypoint"], regular=True)
    for r in provider["dependency_modules"].values():
        t.restore(r, regular=True)
    c = provider["config"]
    for value in c.values():
        if isinstance(value, dict) and {"path", "sha256"} <= value.keys():
            t.restore(value)
    old = t.read(c["native197_Source50_descriptor_ref"])
    t.restore(old["entrypoint"], regular=True)
    adoption = t.read(c["native197_parent_route_adoption_ref"])
    for r in adoption["formula_source_evidence_refs"]:
        t.restore(r)
    event = t.read(c["share_exchange_ref"])
    for key in ("protocol_ref", "source_ref", "market_admission_ref"):
        t.restore(event[key])
    catalog = t.read(c["target_catalog_ref"])
    definition = catalog["items"][c["representative_item"]]
    manifest_ref = {"path": str(Path(c["snapshot_root"]) / "fire/manifest.json"),
        "sha256": "06a6e07fd1749a25972f0b7b247b2b1ff87e0473c2029bffeb11b7e65ba748d2", "bytes": 1059}
    t.snapshot(Path(c["snapshot_root"]) / "fire", manifest_ref, "fire-source51")
    for direction in definition["directions"].values():
        for key in ("targets_ref", "receipt_ref"):
            t.restore(direction[key])
    case["native_request"] = {"lane": "bank_fire_cashflow", "execution": {"initial_cash": 1000000.},
        "window": {"start": "2025-01-02", "end": "2025-12-31"},
        "experiment": definition["experiment"], "config": c}


def materialize_inputs(out_NAS, case_ids=None):
    """Restore exact declared inputs only. No replay, test, or Central call."""
    cases = enumerate_cases()
    if case_ids is not None:
        cases = [c for c in cases if c["case_id"] in set(case_ids)]
    t = _Transport(out_NAS)
    stock = [c for c in cases if c["lane"] == "equity_market_neutral"]
    try:
        if stock:
            t.used = set()
            _stock_materialize(t, stock)
            for c in stock:
                c["input_refs"] = [t.rows[k]["logical_ref"] for k in sorted(t.used)]
        for case in cases:
            if case["case_id"].startswith("trend-framework"):
                t.used = set()
                _framework_materialize(t, case)
            elif case["model_kind"].startswith(("I11", "I29")):
                t.used = set()
                _special_materialize(t, case)
            elif case["lane"] == "bank_fire_cashflow":
                t.used = set()
                _fire_materialize(t, case)
            elif case["lane"] != "equity_market_neutral":
                raise NotImplementedError("Next implementation stage: " + case["case_id"])
            if case["lane"] != "equity_market_neutral":
                case["input_refs"] = [t.rows[k]["logical_ref"] for k in sorted(t.used)]
            small = [case["native_provider"]["entrypoint"]]
            builder = case["request_builder"]
            for name in ("source", "source_code", "source_workload_ref", "contract_ref", "actual_batch_contract_ref"):
                if isinstance(builder.get(name), dict) and {"path", "sha256"} <= builder[name].keys():
                    small.append(builder[name])
            # Main relative file refs are actual exact inputs, not logical aliases.
            for r in small:
                _checked(r)
                if r not in case["input_refs"]:
                    case["input_refs"].append(r)
            for r in case.get("native_dependency_refs", []):
                _checked(r)
                if r not in case["input_refs"]:
                    case["input_refs"].append(r)
            if case["lane"] == "trend_following":
                # Exact functions imported by these specific bridges; shared
                # quant_research core is also bound by the harness runtime.
                names = (["trend_framework_account", "trend_history_framework_worker",
                          "trend_account", "trend_review", "trend_funded_packages",
                          "trend_history_inventory", "trend_history_worker"]
                         if case["case_id"].startswith("trend-framework") else
                         ["trend_history_targets", "trend_history_inventory", "trend_account",
                          "trend_routed_account", "trend_option_account", "trend_option_cash"])
                case["input_refs"].extend(_tool_code_refs(names))
            case["input_refs"] = _unique_refs(case["input_refs"])
        payload = {"schema": "offline_native_provider_materialized_inputs_v1", "cases": cases,
                   "source_refs": list(t.rows.values()), "bridge_ref": _ref(__file__),
                   "replay_calls": 0, "Central_calls": 0, "research_authority": False}
        return _json(Path(out_NAS) / "inputs.json", payload)
    except BaseException as exc:
        _json(Path(out_NAS) / "materialization-failure.json", {
            "error": repr(exc), "source_refs": list(t.rows.values()), "replay_calls": 0,
            "Central_calls": 0, "research_authority": False})
        raise


def _module(path, name):
    if name in sys.modules:
        if Path(sys.modules[name].__file__).resolve() != Path(path).resolve():
            raise ValueError("A different original module is already mounted: " + name)
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    try:
        spec.loader.exec_module(m)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return m


def _original_scripts(case):
    refs = case["native_provider"]["dependency_mappings"]
    original = Path(refs[0]["path"]).parents[3]
    # These are actual, existing source paths, not fabricated module filenames.
    if str(original) not in sys.path:
        sys.path.append(str(original))
    for name, path in (("scripts", original / "scripts"),
                       ("scripts.research", original / "scripts/research"),
                       ("scripts.research.trend_following", original / "scripts/research/trend_following")):
        if name not in sys.modules:
            package = ModuleType(name)
            package.__path__ = [str(path)]
            sys.modules[name] = package
    for r in refs:
        _checked(r)
        _module(r["path"], "scripts.research.trend_following." + Path(r["path"]).stem)
    # Imported native helper modules are themselves frozen in the prepare
    # source_refs, including their real paths and bytes (no MySQL instantiation).
    return [_ref(m.__file__) for m in tuple(sys.modules.values())
            if getattr(m, "__file__", None) and str(m.__file__).lower().startswith(str(original).lower())
            and str(m.__file__).endswith(".py")]


class FrozenFrameworkBenchmarkBridge:
    """Explicit new engineering NI; original T42 replay and audit are unchanged."""
    lane = "trend_following"
    is_fire = False
    initial_cash = 100000.
    computation_dependencies = ()

    def __init__(self, case):
        import pandas as pd
        from quant_research.continuity.contracts import verify_ref
        self.native = __import__("trend_framework_account")
        self.loader = __import__("trend_history_framework_worker")
        self.case = case
        w = case["frozen_workload"]
        runtime = json.loads(Path(w["runtime_ref"]["path"]).read_bytes())
        cal = pd.DatetimeIndex(runtime["dates"])
        c = case["cohort"]
        self.sessions = cal[(cal >= c["formation_start"]) & (cal <= c["end_date"])]
        if len(self.sessions) != c["expected_return_sessions"] + 1:
            raise ValueError("Original full cohort changed")
        self.frames = {}
        self.loaded = {}
        source = pd.read_parquet(verify_ref(w["quote_ref"], ROOT))
        source.trade_date = pd.to_datetime(source.trade_date)
        actions = json.loads(Path(w["actions_ref"]["path"]).read_bytes())
        self.target_directions = {}
        self.account_jobs = []
        for direction, record in enumerate(case["frozen_records"]):
            role = record["role"]
            self.target_directions[role] = direction
            formations = pd.read_parquet(verify_ref(record["targets_ref"], ROOT)).set_index("formation_date")
            target, decisions = self.loader.cohort_targets(formations, self.sessions)
            symbols = list(formations.columns)
            projection, receipt = self.loader.scoped_source(source, symbols, self.sessions, w)
            quotes, session = self.native.market_inputs(projection, self.sessions, symbols)
            event_actions = self.loader.scoped_actions(actions, symbols, self.sessions)
            details = {"receipt": receipt, "decisions": decisions, "role": role}
            self.frames[direction] = target, details
            self.loaded[role] = quotes, session, event_actions
            for suffix, cost, delay in (("", 1., 1), ("_cost", 2., 1), ("_delay", 1., 2)):
                self.account_jobs.append((role + suffix, role, cost, delay, False))
        self.keys = ["T42-01"]
        self.account_window = {"start": str(self.sessions[0].date()), "end": str(self.sessions[-1].date())}
        self.sources = {"bridge": _sha(__file__), "workload": case["request_builder"]["source_workload_ref"]["sha256"],
                        "complete_case_input_graph": _input_identity(case)}
        self.session = {"engineering_bridge": type(self).__name__, "cohort": c}

    @property
    def evaluation_sessions(self):
        return self.sessions

    def targets(self, key, direction):
        return self.frames[direction]

    def preflight(self, targets, details):
        return {"status": "passed", "scope": "original frozen full cohort loaded; no replay or financial admission"}

    def replay(self, targets, details, *, cost, delay, withdrawal, account_id):
        if withdrawal:
            raise ValueError("Original T42 has no withdrawal mode")
        quotes, session, actions = self.loaded[details["role"]]
        tables, checked = self.native.replay(targets, quotes, session, actions, item_id="T42-01",
            decisions=details["decisions"], cost=cost, delay=delay, initial_cash=self.initial_cash)
        tables["execution_source_scope"] = details["receipt"].copy()
        return tables, checked

    def audit(self, tables, targets, cost=1.):
        import pandas as pd
        from quant_research.markets.etf_account import DIVIDEND_COLUMNS
        role = next(d["role"] for t, d in self.frames.values() if t.equals(targets))
        quotes, session, actions = self.loaded[role]
        contract = tables["execution_contract"].iloc[0]
        return self.native.audit(tables, quotes, session,
            pd.DataFrame(actions["dividends"], columns=DIVIDEND_COLUMNS), actions["splits"],
            actions["dividend_share_actions"], cost=cost, delay=int(contract["delay"]), initial_cash=self.initial_cash)


class FrozenSpecialBenchmarkBridge:
    """Original I11/I29 functions; related controls run sequentially in one job."""
    lane = "trend_following"
    is_fire = False
    initial_cash = 100000.
    computation_dependencies = ()

    def __init__(self, case):
        import pandas as pd
        self.extra_refs = _original_scripts(case)
        self.native = importlib.import_module("trend_option_account" if case["model_kind"].startswith("I11") else "trend_routed_account")
        self.kind = "option" if case["model_kind"].startswith("I11") else "routing"
        self.case = case
        self._normal_routes = None
        w = case["frozen_workload"]
        runtime = _read(w["runtime_ref"])
        cal = pd.DatetimeIndex(runtime["dates"])
        cohort = case["cohort"]
        self.sessions = cal[(cal >= cohort["formation_start"]) & (cal <= cohort["end_date"])]
        if len(self.sessions) != cohort["expected_return_sessions"] + 1:
            raise ValueError("Original special cohort changed")
        item = case["native_provider"]["config"]["item_id"]
        record = next(r for r in w["records"] if r["definition_id"] == item)
        self.record = record
        self.symbols = record["symbol_order"]
        self.quotes = pd.read_parquet(_checked(runtime["sources"]["quotes"]))
        self.quotes = self.quotes[self.quotes.source_admitted & self.quotes.ts_code.isin(self.symbols)].copy()
        self.quotes.trade_date = pd.to_datetime(self.quotes.trade_date)
        self.events = [e for e in _read(runtime["sources"]["events"]) if e["symbol"] in self.symbols]
        self.context = pd.read_pickle(_checked(case["context_ref"]))
        # Exactly the original cohort target loader used by the actual worker.
        loader = importlib.import_module("trend_history_targets")
        parent = dict(w["original_parent_record"], targets_ref=case["targets_ref"], source_end=cohort["end_date"])
        daily, decisions = loader.cohort_targets(parent, cohort, cal, ROOT)
        self.weights = daily.loc[decisions].reindex(columns=self.symbols)
        self.options = pd.read_parquet(_checked(case["frozen_contract"]["option_quotes_ref"])) if self.kind == "option" else None
        roles = ["candidate", *record["controls"]]
        self.target_directions = {role: i for i, role in enumerate(roles)}
        self.account_jobs = [(role + suffix, role, cost, delay, False) for role in roles
                             for suffix, cost, delay in (("", 1., 1), ("_cost", 2., 1), ("_delay", 1., 2))]
        self.keys = [item]
        self.session = {"engineering_bridge": type(self).__name__, "cohort": cohort,
                        "controls_dependency": "candidate normal then original route_permutation"}
        self.sources = {"bridge": _sha(__file__), "workload": case["request_builder"]["source_workload_ref"]["sha256"],
                        "complete_case_input_graph": _input_identity(case)}
        self.account_window = {"start": str(self.sessions[0].date()), "end": str(self.sessions[-1].date())}

    @property
    def evaluation_sessions(self):
        return self.sessions

    def targets(self, key, direction):
        import pandas as pd
        role = next(k for k, v in self.target_directions.items() if v == direction)
        return self.weights, {"role": role, "decisions": self.weights.index,
            "receipt": pd.DataFrame({"formation_date": self.weights.index,
                "frozen_original_target_sha256": self.case["targets_ref"]["sha256"]})}

    def preflight(self, targets, details):
        return {"status": "passed", "scope": "original complete cohort and frozen inputs; no replay or admission"}

    def replay(self, targets, details, *, cost, delay, withdrawal, account_id):
        if withdrawal:
            raise ValueError("Original special account has no withdrawal mode")
        role = details["role"]
        item = self.record.get("strategy_id", self.record["definition_id"]) if role == "candidate" else role
        if self.kind == "option":
            tables, audit = self.native.replay(self.quotes, self.events, self.sessions, targets, self.options,
                item, cost=cost, delay=delay, initial_cash=self.initial_cash, symbol_order=self.symbols)
        else:
            routes = permutation = None
            if role == "route_permutation":
                if self._normal_routes is None:
                    raise ValueError("Original candidate normal must precede its route_permutation control")
                if self._normal_routes.empty:
                    import pandas as pd
                    routes, permutation = {}, pd.DataFrame()
                else:
                    engine = importlib.import_module("scripts.research.trend_following.trend_iter29_execution_routing_engine")
                    routes, permutation = engine.build_permuted_control_routes(self._normal_routes,
                        parent_item_id=self.record["definition_id"])
            tables, audit = self.native.replay(self.quotes, self.events, self.sessions, targets, self.context,
                self.record.get("strategy_id", self.record["definition_id"]), cost=cost, delay=delay,
                initial_cash=self.initial_cash, control_routes=routes)
            if role == "candidate" and cost == 1. and delay == 1:
                self._normal_routes = tables["route_audit"].copy()
            if role == "route_permutation":
                tables["route_permutation_evidence"] = permutation.copy()
        return tables, {"status": "passed", **audit}

    def audit(self, tables, targets, cost=1.):
        checked = self.native.audit(tables, self.quotes, self.events, self.options) if self.kind == "option" else self.native.audit(tables, self.quotes, self.events)
        return {"status": "passed", **checked}


class NativeRoleBundleBenchmarkBridge:
    """One pool task keeps original role order and returns every original book.

    The bridge has its own NI. Native per-role identities and audits remain
    visible; a namespace bundle is never represented as an old saved account.
    """
    computation_dependencies = ()

    def __init__(self, native, jobs, case):
        self.original_adapter = native
        self.role_jobs = jobs
        self.case_id = case["case_id"]
        self.lane, self.is_fire = native.lane, native.is_fire
        self.initial_cash = native.initial_cash
        self.account_window = native.account_window
        self.sources = {**native.sources, "offline_role_bundle_bridge": _sha(__file__),
                        "complete_case_input_graph": _input_identity(case)}
        self.execution_rules = native.execution_rules
        self.session = {"engineering_bridge": type(self).__name__, "case_id": self.case_id,
                        "native_session": native.session, "full_original_role_order": [j["name"] for j in jobs]}
        self.scenarios = []
        for j in jobs:
            combination = (j["cost"], j["delay"], j["withdrawal"])
            if combination not in [(s["cost"], s["delay"], s["withdrawal"]) for s in self.scenarios]:
                label = {(1., 1, False): "normal", (2., 1, False): "cost",
                         (1., 2, False): "delay", (1., 1, True): "withdrawal",
                         (2., 1, True): "withdrawal_cost"}[combination]
                self.scenarios.append({"name": label,
                    "cost": combination[0], "delay": combination[1], "withdrawal": combination[2]})
        self._last_specs = []

    @property
    def evaluation_sessions(self):
        return self.original_adapter.evaluation_sessions

    def preflight(self, targets, details):
        return {job["name"]: self.original_adapter.preflight(job["targets"], job["details"])
                for job in self.role_jobs}

    @staticmethod
    def _checked_audit(audit):
        if not isinstance(audit, dict) or ("status" in audit and audit["status"] != "passed"):
            raise ValueError("Original role audit did not pass: " + repr(audit))
        return audit

    def replay(self, targets, details, *, cost, delay, withdrawal, account_id):
        from quant_research.runner import account_identity
        native = self.original_adapter
        selected = [j for j in self.role_jobs if (j["cost"], j["delay"], j["withdrawal"]) == (cost, delay, withdrawal)]
        if not selected:
            raise ValueError("Scenario absent from original account_jobs")
        specs = []
        if isinstance(native, FrozenSpecialBenchmarkBridge) and native.kind == "routing" and any(j["role"] == "route_permutation" for j in selected) and (cost, delay) != (1., 1):
            normal = next(j for j in self.role_jobs if j["role"] == "candidate" and (j["cost"], j["delay"], j["withdrawal"]) == (1., 1, False))
            specs.append({**normal, "name": "dependency_candidate_normal"})
        specs.extend(selected)
        result, audits, identities = {}, {}, {}
        primary = None
        for job in specs:
            ni = account_identity(native, job["targets"], job["details"], cost=job["cost"],
                                  delay=job["delay"], withdrawal=job["withdrawal"])
            tables, checked = native.replay(job["targets"], job["details"], cost=job["cost"],
                delay=job["delay"], withdrawal=job["withdrawal"], account_id=account_id + ":" + job["name"])
            for name, frame in tables.items():
                result[job["name"] + "__" + name] = frame
            audits[job["name"]] = self._checked_audit(checked)
            identities[job["name"]] = ni
            if primary is None and job["name"] != "dependency_candidate_normal":
                primary = tables["daily_equity"]
        result["daily_equity"] = primary
        self._last_specs = specs
        self._last_identities = identities
        return result, {"status": "passed", "engineering_bundle_not_old_NI": True,
            "original_audits": audits, "native_full_NI": identities,
            "replay_calls": len(specs), "account_cache_reuse": 0,
            "role_order": [j["name"] for j in specs]}

    def audit(self, tables, targets, cost=1.):
        checks = {}
        for job in self._last_specs:
            prefix = job["name"] + "__"
            book = {name[len(prefix):]: value for name, value in tables.items() if name.startswith(prefix)}
            checks[job["name"]] = self._checked_audit(
                self.original_adapter.audit(book, job["targets"], job["cost"]))
        return {"status": "passed", "engineering_bundle_not_old_NI": True,
            "original_audits": checks, "native_full_NI": self._last_identities,
            "replay_calls": len(self._last_specs), "account_cache_reuse": 0,
            "role_order": [j["name"] for j in self._last_specs]}


def prepare(request):
    """Standard provider shape; an explicit materialized input ref is required."""
    config = request.get("config", request)
    r = config["inputs_manifest_ref"]
    inputs = _read(r)
    if inputs["bridge_ref"] != _ref(__file__):
        raise ValueError("Bridge changed after immutable input freezing")
    case = next(c for c in inputs["cases"] if c["case_id"] == config["case_id"])
    for input_ref in case["input_refs"]:
        _checked(input_ref)
    if str(ROOT / "tools") not in sys.path:
        sys.path.insert(0, str(ROOT / "tools"))
    if case["lane"] == "equity_market_neutral":
        from quant_research.continuity.contracts import runtime_identity
        association = json.loads(STOCK_ASSOC.read_bytes())
        fixed = _read(association["original_fixed_ref"])
        _module(fixed["original_cash_provider_ref"]["path"], "original_emn_cash_provider")
        _module(fixed["original_period_provider_ref"]["path"], fixed["original_module_name"])
        native = _module(STOCK_CODE, "_offline_exact_common19_provider")
        req = copy.deepcopy(case["native_request"])
        req["mandate"] = _read(req.pop("mandate_ref"))
        req["runtime"] = runtime_identity()
        req["config"] = case["native_provider"]["config"]
        result = getattr(native, case["native_provider"]["function"])(req)
        result["adapter"].preflight(result["targets"], result["details"])
    elif case["case_id"].startswith("trend-framework"):
        a = FrozenFrameworkBenchmarkBridge(case)
        target, details = a.targets(a.keys[0], a.target_directions["candidate"])
        result = {"adapter": a, "targets": target, "details": details, "sessions": a.sessions}
    elif case["model_kind"].startswith(("I11", "I29")):
        a = FrozenSpecialBenchmarkBridge(case)
        target, details = a.targets(a.keys[0], a.target_directions["candidate"])
        result = {"adapter": a, "targets": target, "details": details, "sessions": a.sessions}
    elif case["lane"] == "bank_fire_cashflow":
        p = case["native_provider"]
        for name, dependency in p["dependency_modules"].items():
            _module(dependency["path"], name)
        native = _module(p["entrypoint"]["path"], "_offline_original_Source51_provider")
        result = getattr(native, p["function"])(case["native_request"])
        result["adapter"].preflight(result["targets"], result["details"])
    else:
        raise NotImplementedError(case["case_id"])
    result["source_refs"] = list(case["input_refs"]) + [_ref(__file__), r]
    result["source_refs"].extend(getattr(result["adapter"], "extra_refs", []))
    result["source_refs"] = _unique_refs(result["source_refs"])
    a = result["adapter"]
    jobs = []
    if case["case_id"].endswith("genuine-dailyBase"):
        plan = [("base" + suffix, "deployed_base", cost, delay, False)
                for suffix, cost, delay in (("", 1., 1), ("_cost", 2., 1), ("_delay", 1., 2))]
    else:
        plan = list(a.account_jobs)
        if case["lane"] == "bank_fire_cashflow":
            combinations = list(dict.fromkeys((j[2], j[3], j[4]) for j in plan))
            plan.extend(("deployed_base_%s" % i, "deployed_base", cost, delay, withdrawal)
                        for i, (cost, delay, withdrawal) in enumerate(combinations))
    for name, role, cost, delay, withdrawal in plan:
        if role == "deployed_base":
            targets, details = result["targets"], result["details"]
        else:
            targets, details = a.targets(a.keys[0], a.target_directions[role])
        jobs.append({"name": name, "role": role, "cost": cost, "delay": delay,
                     "withdrawal": withdrawal, "targets": targets, "details": details})
    result["jobs"] = jobs
    a.execution_rules = _execution_rules(a, jobs, case)
    result["original_adapter"] = a
    if not config.get("return_original_adapter", False):
        result["adapter"] = NativeRoleBundleBenchmarkBridge(a, jobs, case)
    result["job_order_sequential"] = True
    result["engineering_only"] = True
    return result
