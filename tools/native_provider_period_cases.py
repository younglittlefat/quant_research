"""Exact, offline period-case transport and a named native adapter bridge.

``materialize_inputs`` only checks/copies archived inputs; it never prepares a
provider or replays an account. ``prepare`` is a separate engineering-fixture
entry for the existing native AER and legacy Trend adapters. Neither entry
registers research, supplies authority, or publishes a comparison.
"""

from __future__ import annotations

from copy import deepcopy
import hashlib
import importlib
import json
from pathlib import Path
import sys
from uuid import uuid4

from native_provider_benchmark_cases import _Transport, _checked, _ref, _json, _unique_refs


ROOT = Path(__file__).resolve().parents[1]
PERIOD = ROOT / "tools/research/all-lane-period-coverage-20261006"
S = Path(r"\\fnos\backtesting_archive\quant_research\working\all-lane-period-coverage-20261006\storage-nas-first-20261018")
AER_REPORT = ROOT / "reports/all-lane-period-coverage-20261006/native-progress-AER24201-2024-actual-closure-original-campaign-repair-NAS-20261020/references.json"
AER_CATALOG = {"path": r"D:\git\quant-research-period-coverage-20261006\artifacts\all-lane-period-coverage-20261006\aer-period-delivery-v3\catalog.json",
               "sha256": "bdc51dc6476fe1367500235f9524bb06bc27d456e676f18e6ddd828329246ac2", "bytes": 16977380}
AER_SNAPSHOT_MANIFEST = {"path": r"D:\git\quant-research-period-coverage-20261006\artifacts\all-lane-period-coverage-20261006\aer-execution-snapshot\etf\manifest.json",
                         "sha256": "14d2752b5260c207d6e4f856de71f0d18b473a4100c3d0fef0b2f787fffe5d25", "bytes": 2852}
TREND_CONFIG = {"path": r"D:\git\quant-research-period-coverage-20261006\artifacts\all-lane-period-coverage-20261006\legacy-trend-combined-delivery-v7\provider-config.json",
                "sha256": "8d6b73efd9da39401771ae14e0835ca4e557be7749a4f5f70ed140ec2ff5b0a6", "bytes": 271}
TREND_CATALOG = {"path": r"D:\git\quant-research-period-coverage-20261006\artifacts\all-lane-period-coverage-20261006\legacy-trend-combined-delivery-v7\catalog.json",
                 "sha256": "40428b5d0ac1cfd122b3615d8baa3199487752dd88d1272aef536177b8d6e912", "bytes": 18974136}


def _factory_refs(model):
    paths = ([PERIOD / "aer_period_provider.py", ROOT / "src/quant_research/lanes/aer_actual.py"]
             if model == "PeriodAER" else
             [ROOT / "tools/trend_provider.py", PERIOD / "trend_period_provider.py",
              PERIOD / "legacy_trend_period_provider.py",
              PERIOD / "legacy_trend_period_provider_v2.py",
              PERIOD / "legacy_trend_period_provider_v3.py"])
    return {path.name: _ref(path) for path in paths}


def _import_factory(model, frozen_refs):
    """Load only the pinned Main factory graph, independent of launcher PYTHONPATH."""
    _require(frozen_refs == _factory_refs(model), "current factory bytes differ from frozen case")
    names = ({"aer_period_provider": "aer_period_provider.py",
              "quant_research.lanes.aer_actual": "aer_actual.py"}
             if model == "PeriodAER" else
             {"original_trend_bridge": "trend_provider.py",
              "trend_period_provider": "trend_period_provider.py",
              "legacy_trend_period_provider": "legacy_trend_period_provider.py",
              "legacy_trend_period_provider_v2": "legacy_trend_period_provider_v2.py",
              "legacy_trend_period_provider_v3": "legacy_trend_period_provider_v3.py"})

    def checked_loaded(name, filename):
        module = sys.modules.get(name)
        if module is None:
            return
        ref = frozen_refs[filename]
        _require(Path(module.__file__).resolve() == Path(ref["path"]).resolve(),
                 "already loaded factory came from another path: " + name)
        _checked(ref)

    for name, filename in names.items():
        checked_loaded(name, filename)
    directory = str(PERIOD.resolve())
    if directory not in sys.path:
        sys.path.insert(0, directory)
    target = "aer_period_provider" if model == "PeriodAER" else "legacy_trend_period_provider_v3"
    imported = importlib.import_module(target)
    for name, filename in names.items():
        _require(name in sys.modules, "factory dependency was not imported: " + name)
        checked_loaded(name, filename)
    return imported


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _unique(refs):
    result = {}
    for ref in refs:
        key = str(Path(ref["path"]).absolute()).casefold()
        if key in result and result[key]["sha256"] != ref["sha256"]:
            raise ValueError("conflicting frozen path identity: " + ref["path"])
        result[key] = ref
    return list(result.values())


def _role_labels(controls):
    return ["candidate", "control", "reverse", *("original_" + name for name in controls[2:])]


def _role_record(catalog, item_id, cohort, label, *, aer):
    item = catalog["items"][item_id]
    controls = list(item["controls"])
    if aer and len(controls) == 1:
        controls.append("deployed_base")
    labels = _role_labels(controls)
    roles = ["candidate", *controls]
    _require(label in labels, "role absent from original adapter order")
    direction = labels.index(label)
    role = roles[direction]
    if aer and role == "deployed_base":
        return direction, role, None
    provider_id = item["providers"][role]
    record = catalog["cohorts"][cohort]["providers"][provider_id]
    _require(record["status"] == "prepared", "original role has a saved Source gap: " + role)
    return direction, role, record


def _role_refs(record):
    return [record[name] for name in ("target_ref", "details_ref", "receipt_ref")]


def _aer_case(transport):
    report = transport.read(_ref(AER_REPORT))
    fixed_ref = report["references"]["Root_actual_fixed_Source_Pure_NI"]
    fixed = transport.read(fixed_ref)
    _require(fixed["ordinary_catalog_ref"]["sha256"] == AER_CATALOG["sha256"],
             "AER fixed source selects another catalog")
    catalog = transport.read(AER_CATALOG)
    cohort, item_id = "cash_start_2024", "AER242-01"
    window = catalog["cohorts"][cohort]["window"]
    _require(window == {"start": "2024-01-02", "end": "2024-12-31"}, "AER cohort changed")
    _require(catalog["items"][item_id]["controls"] == ["matched"], "AER controls changed")
    selected = [AER_CATALOG, catalog["base_targets_ref"], catalog["base_receipt_ref"],
                catalog["prefix_config_ref"], catalog["cohorts"][cohort]["manifest_ref"]]
    snapshot = transport.snapshot(catalog["snapshot_root"], AER_SNAPSHOT_MANIFEST, "aer24201-original-snapshot")
    selected.append(AER_SNAPSHOT_MANIFEST)
    for entry in snapshot["entries"].values():
        selected.append({"path": str(Path(catalog["snapshot_root"]) / entry["file"]),
                         "sha256": entry["sha256"]})
    labels = _role_labels(["matched", "deployed_base"])
    jobs = []
    for index, label in enumerate(labels):
        direction, role, record = _role_record(catalog, item_id, cohort, label, aer=True)
        refs = [] if record is None else _role_refs(record)
        selected.extend(refs)
        for scenario, suffix, cost, delay in (("normal", "", 1., 1), ("cost", "_cost", 4., 1),
                                             ("delay", "_delay", 1., 2)):
            jobs.append({"name": f"r{index:02d}_{scenario}", "original_job_name": label + suffix,
                         "role": label, "original_role": role,
                         "direction": direction, "cost": cost, "delay": delay,
                         "withdrawal": False, "role_refs": refs, "alias_of": None})
    # The original runner's delivery contract has three additional Base roles.
    # Here reverse already selects the same true deployed Base target and NI.
    for scenario, suffix, cost, delay in (("normal", "", 1., 1), ("cost", "_cost", 4., 1),
                                         ("delay", "_delay", 1., 2)):
        jobs.append({"name": "base_candidate_" + scenario,
                     "original_job_name": "base:candidate" + suffix,
                     "role": "true_base", "original_role": "deployed_base", "direction": 2,
                     "cost": cost, "delay": delay, "withdrawal": False, "role_refs": [],
                     "alias_of": "r02_" + scenario})
    for ref in _unique(selected):
        transport.restore(ref)
    factory_refs = _factory_refs("PeriodAER")
    return {"schema": "native_provider_period_case_v1", "case_id": "original_AER24201_cash_start_2024",
            "lane": "adaptive_etf_rotation", "model": "PeriodAER",
            "model_key": "period_aer_2024", "item_id": item_id,
            "cohort": cohort, "window": window, "initial_cash": 50000.,
            "original_catalog_ref": AER_CATALOG, "original_fixed_ref": fixed_ref,
            "snapshot_manifest_ref": AER_SNAPSHOT_MANIFEST, "role_jobs": jobs,
            "factory_refs": factory_refs,
            "input_refs": _unique_refs([*[_ref(Path(r["path"])) for r in _unique(selected)],
                                         *factory_refs.values(), _ref(__file__)]),
            "source_scope": "original full 2024 cohort, candidate/matched/true deployed Base",
            "bridge_status": "engineering_fixture_only_new_NI"}


def _trend_case(transport, out_nas):
    config = transport.read(TREND_CONFIG)
    _require(config["catalog_ref"]["sha256"] == TREND_CATALOG["sha256"],
             "Trend config selects another catalog")
    catalog = transport.read(TREND_CATALOG)
    cohort, item_id = "cash_start_2021", "I10-A05"
    period = catalog["cohorts"][cohort]
    window = period["window"]
    _require(window == {"start": "2021-01-04", "end": "2021-12-31"}, "Trend cohort changed")
    controls = catalog["items"][item_id]["controls"]
    _require(len(controls) == 10, "Trend original control set changed")
    admission = transport.read(period["admission_ref"])
    runtime = transport.read(admission["runtime_ref"])
    # PeriodTrend selects the admitted engine by digest, then TrendAccount
    # verifies that *selected logical path*.  The catalog path is a separate
    # alias and does not materialize the admission path for an offline run.
    engine_refs = [ref for ref in admission["account_code_refs"]
                   if ref["sha256"] == catalog["account_code_ref"]["sha256"]]
    _require(bool(engine_refs), "original admitted account engine is absent")
    selected = [TREND_CONFIG, TREND_CATALOG, period["admission_ref"], admission["runtime_ref"],
                catalog["account_code_ref"], *engine_refs, catalog["base_protocol_ref"],
                catalog["native_inputs_ref"], catalog["policies_ref"],
                catalog["items"][item_id]["definition_ref"], period["target_manifest_ref"],
                *runtime["sources"].values()]
    labels = _role_labels(controls)
    jobs = []
    for index, label in enumerate(labels):
        direction, role, record = _role_record(catalog, item_id, cohort, label, aer=False)
        refs = _role_refs(record)
        selected.extend(refs)
        for scenario, suffix, cost, delay in (("normal", "", 1., 1), ("cost", "_cost", 2., 1),
                                             ("delay", "_delay", 1., 2)):
            jobs.append({"name": f"r{index:02d}_{scenario}", "original_job_name": label + suffix,
                         "role": label, "original_role": role,
                         "direction": direction, "cost": cost, "delay": delay,
                         "withdrawal": False, "role_refs": refs, "alias_of": None})
    for name, cost, delay in (("normal", 1., 1), ("cost", 2., 1), ("delay", 1., 2)):
        tables = period["base_accounts"][name]
        _require(len(tables) == 8, "Trend saved true Base table set changed")
        selected.extend(tables.values())
        jobs.append({"name": "true_base_" + name,
                     "original_job_name": "base:candidate" + ("" if name == "normal" else "_" + name),
                     "role": "true_base",
                     "original_role": "saved_deployed_base", "direction": None,
                     "cost": cost, "delay": delay, "withdrawal": False,
                     "role_refs": list(tables.values()), "alias_of": None})
    for ref in _unique(selected):
        transport.restore(ref)
    cache_root = Path(out_nas) / "legacy-trend-v3-warm-pure-cache"
    _require(str(cache_root).startswith("\\\\"), "legacy cache must be NAS-bound")
    factory_refs = _factory_refs("LegacyPeriodTrendV3")
    return {"schema": "native_provider_period_case_v1", "case_id": "original_I10A05_cash_start_2021_warm",
            "lane": "trend_following", "model": "LegacyPeriodTrendV3",
            "model_key": "legacy_trend_warm", "item_id": item_id,
            "cohort": cohort, "window": window, "initial_cash": 100000.,
            "original_config_ref": TREND_CONFIG, "original_catalog_ref": TREND_CATALOG,
            "nas_legacy_cache_root": str(cache_root), "cache_scope": "warm_shared",
            "role_jobs": jobs,
            "factory_refs": factory_refs,
            "input_refs": _unique_refs([*[_ref(Path(r["path"])) for r in _unique(selected)],
                                         *factory_refs.values(), _ref(__file__)]),
            "source_scope": "original full 2021 cohort, eleven original roles and three saved true Base scenarios",
            "bridge_status": "engineering_fixture_only_new_NI"}


def materialize_inputs(out_nas):
    """Stage only exact original inputs to NAS/old-path links, with no replay."""
    transport = _Transport(out_nas)
    aer, trend_warm = _aer_case(transport), _trend_case(transport, out_nas)
    trend_cold = deepcopy(trend_warm)
    trend_cold.update(case_id="original_I10A05_cash_start_2021_cold",
                      model_key="legacy_trend_cold", cache_scope="per_job_cold",
                      nas_legacy_cache_root=str(Path(out_nas) / "legacy-trend-v3-cold-cache-anchor"))
    cases = [aer, trend_warm, trend_cold]
    manifest = {"schema": "offline_native_provider_materialized_inputs_v1", "cases": cases,
                "source_refs": list(transport.rows.values()), "bridge_ref": _ref(__file__),
                "research_authority": False, "replay_calls": 0, "Central_calls": 0,
                "new_bridge_account_identity": True}
    return _json(Path(out_nas) / "inputs.json", manifest)


class PeriodRoleBundleBridge:
    """Namespace every original role while delegating its engine and audit."""

    computation_dependencies = ()

    def __init__(self, native, jobs, case, cache_runtime_root=None):
        self.original_adapter = native
        self.role_jobs = jobs
        self.case_id = case["case_id"]
        self.cache_scope = case.get("cache_scope")
        self.cache_runtime_root = cache_runtime_root
        self.factory_refs = case["factory_refs"]
        self.lane, self.is_fire = native.lane, native.is_fire
        self.initial_cash = native.initial_cash
        self.account_window = native.account_window
        self.session = getattr(native, "session", None)
        graph = hashlib.sha256(json.dumps(case["input_refs"], sort_keys=True,
                                     ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
        self.sources = {**native.sources, "offline_period_role_bundle_bridge": _ref(__file__)["sha256"],
                        "complete_case_input_graph": graph}
        self.scenarios = [{"name": name, "cost": cost, "delay": delay, "withdrawal": False}
                          for name, cost, delay in (("normal", 1., 1),
                                                    ("cost", 4. if case["model"] == "PeriodAER" else 2., 1),
                                                    ("delay", 1., 2))]
        original_settings = sorted({(float(cost), int(delay), bool(withdrawal))
                                    for _, _, cost, delay, withdrawal in native.account_jobs})
        account_ref = (native.config.get("account_code_ref")
                       if isinstance(getattr(native, "config", None), dict) else None)
        self.execution_rules = {
            "original_model": type(native).__name__,
            "original_account_code_sha256": account_ref["sha256"] if account_ref else None,
            "original_role_count": len(native.account_jobs),
            "bundle_role_count": len(jobs),
            "original_scenario_settings": [list(setting) for setting in original_settings],
            "bundle_scenario_settings": [[float(s["cost"]), int(s["delay"]), bool(s["withdrawal"])]
                                         for s in self.scenarios],
            "execution_units": getattr(native, "execution_units", None),
            "slot_limit": getattr(native, "slot_limit", None),
            "session_clock": (native.session.get("clock")
                              if isinstance(getattr(native, "session", None), dict) else None),
            "native_mode": getattr(native, "mode", None),
            "cache_scope": self.cache_scope,
        }
        self._last_specs = []

    @property
    def evaluation_sessions(self):
        return self.original_adapter.evaluation_sessions

    def preflight(self, targets, details):
        return {job["name"]: self.original_adapter.preflight(job["targets"], job["details"])
                for job in self.role_jobs}

    @staticmethod
    def _audit_passed(audit):
        if not isinstance(audit, dict) or ("status" in audit and audit["status"] != "passed"):
            raise ValueError("original period account audit failed: " + repr(audit))
        return audit

    def replay(self, targets, details, *, cost, delay, withdrawal, account_id):
        from quant_research.runner import account_identity
        native = self.original_adapter
        if self.cache_scope is not None:
            # The original V3 uses a module global. Rebind the exact module
            # owning this adapter's replay method, even if another case was
            # prepared later in the same process or sys.modules was restored.
            replay_globals = native.replay.__func__.__globals__
            ref = self.factory_refs["legacy_trend_period_provider_v3.py"]
            _require(Path(replay_globals["__file__"]).resolve() == Path(ref["path"]).resolve(),
                     "LegacyV3 replay method came from another source")
            _checked(ref)
            replay_globals["CACHE"] = self.cache_runtime_root
        selected = [job for job in self.role_jobs if
                    (job["cost"], job["delay"], job["withdrawal"]) == (cost, delay, withdrawal)]
        _require(selected, "original scenario absent from period bundle")
        tables_by_name, result, audits, identities = {}, {}, {}, {}
        for job in selected:
            identity = account_identity(native, job["targets"], job["details"],
                                        cost=cost, delay=delay, withdrawal=withdrawal)
            if job["alias_of"] is not None:
                tables = tables_by_name[job["alias_of"]]
                checked = native.audit(tables, job["targets"], cost)
            else:
                tables, checked = native.replay(job["targets"], job["details"],
                    cost=cost, delay=delay, withdrawal=withdrawal,
                    account_id=account_id + ":" + job["name"])
                if self.cache_scope is not None:
                    observation = ({"status": "saved_base_no_pure_cache"}
                                   if job["direction"] is None else
                                   dict(getattr(native, "last_replay_reuse")))
                    if job["direction"] is not None:
                        _require({"cache_key", "hit", "manifest_ref"} <= set(observation) and
                                 type(observation["hit"]) is bool,
                                 "original LegacyV3 omitted pure-cache hit/miss receipt")
                    print(json.dumps({"schema": "legacy_v3_pure_cache_observation_v1",
                                      "case_id": self.case_id,
                                      "original_job_name": job["original_job_name"],
                                      "cache_scope": self.cache_scope,
                                      "observation": observation},
                                     ensure_ascii=False, sort_keys=True), flush=True)
            tables_by_name[job["name"]] = tables
            audits[job["name"]] = self._audit_passed(checked)
            identities[job["name"]] = identity
            for table_name, frame in tables.items():
                result[job["name"] + "__" + table_name] = frame
        result["daily_equity"] = tables_by_name[selected[0]["name"]]["daily_equity"]
        self._last_specs, self._last_identities = selected, identities
        return result, {"status": "passed", "engineering_bundle_not_old_NI": True,
                        "original_audits": audits, "native_full_NI": identities,
                        "replay_calls": sum(job["alias_of"] is None for job in selected),
                        "alias_roles": [job["name"] for job in selected if job["alias_of"] is not None],
                        "role_order": [job["original_job_name"] for job in selected]}

    def audit(self, tables, targets, cost=1.):
        checks = {}
        for job in self._last_specs:
            prefix = job["name"] + "__"
            book = {name[len(prefix):]: frame for name, frame in tables.items()
                    if name.startswith(prefix)}
            checks[job["name"]] = self._audit_passed(
                self.original_adapter.audit(book, job["targets"], job["cost"]))
        return {"status": "passed", "engineering_bundle_not_old_NI": True,
                "original_audits": checks, "native_full_NI": self._last_identities,
                "role_order": [job["original_job_name"] for job in self._last_specs]}


def prepare(request):
    """Explicit engineering-only bridge to the original period account adapter."""
    _require(request.get("mandate", {}).get("purpose") == "engineering_fixture",
             "period bridge cannot authorize research")
    cfg = request["config"]
    _require(set(cfg) == {"inputs_manifest_ref", "case_id"},
             "period bridge needs one exact materialized case")
    manifest_ref = cfg["inputs_manifest_ref"]
    inputs = json.loads(_checked(manifest_ref).read_bytes())
    _require(inputs["bridge_ref"] == _ref(__file__), "period bridge changed after input freezing")
    case = next((row for row in inputs["cases"] if row["case_id"] == cfg["case_id"]), None)
    _require(case is not None, "unknown original period case")
    for reference in case["input_refs"]:
        _checked(reference)
    model, item_id, cohort = case["model"], case["item_id"], case["cohort"]
    _require(request["window"] == case["window"], "period request leaves frozen original cohort")
    _require(model in ("PeriodAER", "LegacyPeriodTrendV3"), "unknown original period model")
    if model == "PeriodAER":
        _require(item_id == "AER242-01" and cohort == "cash_start_2024" and
                 case["original_catalog_ref"]["sha256"] == AER_CATALOG["sha256"],
                 "AER bridge leaves original period or catalog")
        provider = _import_factory(model, case["factory_refs"])
        native = provider.PeriodAER({"catalog_ref": case["original_catalog_ref"]},
                                    request["window"], item_id=item_id, cohort=cohort)
    else:
        _require(item_id == "I10-A05" and cohort == "cash_start_2021" and
                 case["original_catalog_ref"]["sha256"] == TREND_CATALOG["sha256"],
                 "Trend bridge leaves original period or catalog")
        cache_root = Path(case["nas_legacy_cache_root"])
        _require(cache_root.is_absolute() and str(cache_root).startswith("\\\\"),
                 "legacy pure cache must be explicitly NAS-bound")
        scope = case["cache_scope"]
        _require(scope in ("warm_shared", "per_job_cold"), "unknown legacy pure-cache scope")
        provider = _import_factory(model, case["factory_refs"])
        # One new empty subroot per Pool job. Its random name is an output
        # location, never a frozen financial input or part of account NI.
        provider.CACHE = (cache_root if scope == "warm_shared" else
                          cache_root / "attempts" / uuid4().hex)
        cache_runtime_root = provider.CACHE
        native = provider.LegacyPeriodTrendV3({"catalog_ref": case["original_catalog_ref"]},
                                              request["window"], item_id=item_id, cohort=cohort)
        from quant_research.core.experiment import canonical_hash
        native.sources["offline_legacy_cache_binding"] = canonical_hash(
            {"original_provider": "LegacyPeriodTrendV3", "nas_cache_anchor": str(cache_root),
             "cache_scope": scope})
    original_jobs = [job for job in case["role_jobs"] if job["role"] != "true_base"]
    _require([(job["original_job_name"], job["role"], job["cost"], job["delay"], job["withdrawal"])
              for job in original_jobs] == list(native.account_jobs),
             "original native role order or scenarios changed")
    frames = {}
    jobs = []
    for spec in case["role_jobs"]:
        direction = spec["direction"]
        if direction not in frames:
            frames[direction] = (native.base_targets() if direction is None
                                 else native.targets(item_id, direction))
        targets, details = frames[direction]
        jobs.append({**spec, "targets": targets, "details": details})
    adapter = PeriodRoleBundleBridge(native, jobs, case,
                                     cache_runtime_root if model == "LegacyPeriodTrendV3" else None)
    candidate = jobs[0]
    return {"adapter": adapter, "targets": candidate["targets"],
            "details": candidate["details"], "sessions": adapter.evaluation_sessions,
            "source_refs": _unique_refs([*case["input_refs"], _ref(__file__), manifest_ref])}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Stage exact original period inputs only; no replay")
    parser.add_argument("--out-nas", required=True)
    args = parser.parse_args()
    result = materialize_inputs(args.out_nas)
    print(json.dumps(result, ensure_ascii=False))
