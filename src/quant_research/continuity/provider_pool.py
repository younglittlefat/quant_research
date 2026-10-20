"""Bounded process transport for exact frozen provider/account jobs.

The pool does not select a strategy, create a Central session, register a
comparison, review economics, or publish a result. Its gate only controls
compute dispatch; a completed compute result is not research closure.
"""

from __future__ import annotations

from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from contextlib import contextmanager, nullcontext, redirect_stderr, redirect_stdout
from datetime import datetime, timezone
import atexit
import hashlib
import json
import math
import multiprocessing
import os
from pathlib import Path
import re
import socket
import time
import traceback
import uuid

from ..adapters.performance_gate import DispatchBlocked, PerformanceGate
from ..adapters.storage import RunStore, file_hash, json_value, timing_context, write_json
from ..core.experiment import canonical_hash
from ..core.nas_paths import resolved_nas_unc
from ..runner import account_identity, computation_identity, execute_account
from .contracts import environment_identity, runtime_identity, verify_provider


SHA = re.compile(r"[0-9a-f]{64}\Z")
NAME = re.compile(r"[A-Za-z0-9_-]{1,80}\Z")
_WORKER_SCOPE = None


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _nas(path, message):
    absolute = resolved_nas_unc(path)
    _require(absolute is not None, message)
    return absolute


def _strict_ref(value):
    _require(isinstance(value, dict) and set(value) == {"path", "sha256", "bytes"},
             "a saved input needs exactly path/sha256/bytes")
    _require(isinstance(value["path"], str) and Path(value["path"]).is_absolute(),
             "saved input path must be absolute")
    _require(isinstance(value["sha256"], str) and SHA.fullmatch(value["sha256"]),
             "saved input needs a complete lower-case SHA256")
    _require(type(value["bytes"]) is int and value["bytes"] >= 0, "saved input needs byte length")
    return value


def _read_ref(value):
    ref = _strict_ref(value)
    path = Path(ref["path"])
    raw = path.read_bytes()
    _require(len(raw) == ref["bytes"] and hashlib.sha256(raw).hexdigest() == ref["sha256"],
             "saved input bytes changed")
    return raw


def _json_ref(value):
    result = json.loads(_read_ref(value))
    _require(isinstance(result, dict), "saved JSON input must be an object")
    return result


def _file_ref(path):
    return {"path": str(path.resolve()), "sha256": file_hash(path), "bytes": path.stat().st_size}


def _nested_refs(value):
    if isinstance(value, dict):
        if {"path", "sha256"} <= set(value):
            yield (value["path"], value["sha256"])
        for child in value.values():
            yield from _nested_refs(child)
    elif isinstance(value, list):
        for child in value:
            yield from _nested_refs(child)


def _contract(job):
    return {name: job[name] for name in
            ("provider", "request", "selection", "scenarios", "computation_mode")}


def _validate_job(job, core, authorization, *, rehash_inputs):
    required = {"schema", "job_id", "cell_id", "model_key", "lane", "provider",
                "provider_sha256", "request", "selection", "scenarios",
                "computation_mode", "financial_contract_sha256", "input_refs"}
    _require(isinstance(job, dict) and set(job) == required and
             job["schema"] == "provider_pool_job_v1", "unknown provider-pool job schema")
    _require(all(isinstance(job[k], str) and NAME.fullmatch(job[k]) for k in
                 ("job_id", "model_key")) and isinstance(job["cell_id"], str) and job["cell_id"],
             "invalid job/model/cell identity")
    model = core["approved_models"].get(job["model_key"])
    _require(isinstance(model, dict) and model.get("lane") == job["lane"], "unknown lane/model")
    _require(isinstance(authorization, dict) and set(authorization) ==
             {"provider_sha256", "financial_contract_sha256"},
             "model lacks finite task authorization")
    _require(job["lane"] == job["request"].get("lane") and
             job["request"].get("mandate", {}).get("purpose") == core["purpose"],
             "request lane or purpose differs from execution profile")
    _require(job["request"].get("runtime") == core["runtime"] and
             job["request"].get("environment") == core["environment"],
             "request runtime/environment differs from execution profile")
    shared_cache = job["request"].get("account_cache")
    mandated_cache = job["request"]["mandate"].get("account_cache")
    if core["purpose"] == "research":
        _require(shared_cache == mandated_cache,
                 "research account cache differs from frozen mandate")
    else:
        _require(shared_cache is None and mandated_cache is None,
                 "engineering fixture cannot reuse a shared account cache")
    provider_sha = canonical_hash(job["provider"])
    _require(job["provider_sha256"] == provider_sha and
             provider_sha in authorization["provider_sha256"],
             "frozen provider is not approved for this model")
    _require(job["financial_contract_sha256"] == canonical_hash(_contract(job)) and
             job["financial_contract_sha256"] in authorization["financial_contract_sha256"],
             "job financial contract differs from approved model")
    _require(job["computation_mode"] in ("native", "continuity"), "unknown computation identity mode")
    selection = job["selection"]
    _require(selection is None or (isinstance(selection, dict) and set(selection) == {"key", "direction"}
                                and isinstance(selection["key"], (str, int))
                                and type(selection["direction"]) is int), "invalid target selection")
    scenarios = job["scenarios"]
    _require(isinstance(scenarios, list) and scenarios,
             "scenario list is empty")
    for scenario in scenarios:
        _require(isinstance(scenario, dict) and set(scenario) ==
                 {"name", "cost", "delay", "withdrawal", "expected_identity"},
                 "scenario must freeze exact execution and expected NI")
        _require(isinstance(scenario["name"], str) and NAME.fullmatch(scenario["name"]) and
                 type(scenario["cost"]) in (int, float) and math.isfinite(scenario["cost"]) and scenario["cost"] > 0 and
                 type(scenario["delay"]) is int and scenario["delay"] >= 1 and
                 type(scenario["withdrawal"]) is bool and isinstance(scenario["expected_identity"], dict),
                 "invalid scenario execution or expected NI")
    _require(len({s["name"] for s in scenarios}) == len(scenarios),
             "scenario names repeat")
    declared = job["input_refs"]
    _require(isinstance(declared, list) and declared, "each job needs its complete input graph")
    _require(all(_strict_ref(r) for r in declared), "invalid job input reference")
    # Membership compares the same literal logical file across Windows slash
    # spellings. Do not resolve symlinks or alter any frozen reference bytes.
    path_sha = lambda path, sha: (str(Path(path).absolute()).casefold(), sha)
    pairs = [path_sha(r["path"], r["sha256"]) for r in declared]
    _require(len(pairs) == len(set(pairs)) and
             {path_sha(path, sha) for path, sha in _nested_refs(_contract(job))} <= set(pairs),
             "provider/request/scenario reference absent from complete input graph")
    if rehash_inputs:
        for reference in declared:
            _read_ref(reference)


def derive_execution_contract(prepared, job, rule_paths):
    """Fingerprint actual prepared account mechanics, excluding cell input values.

    The reviewed rule paths are mandatory.  In particular a per-cell provider
    config is not silently treated as an execution rule merely because it is a
    JSON input: its complete bytes are separately authorized on that job.
    """
    adapter = prepared["adapter"]
    nodes = [adapter]
    original = getattr(adapter, "original_adapter", None)
    if original is not None and original is not adapter:
        nodes.append(original)

    def callable_code(method):
        function = getattr(method, "__func__", method)
        code = getattr(function, "__code__", None)
        _require(code is not None and Path(code.co_filename).is_file(),
                 "actual account method source is unavailable")
        return {"module": function.__module__, "qualname": function.__qualname__,
                "sha256": file_hash(code.co_filename)}

    def value_at(path):
        _require(isinstance(path, str) and re.fullmatch(
                 r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)*", path),
                 "invalid reviewed execution-rule path")
        value = adapter
        for part in path.split("."):
            if isinstance(value, dict):
                _require(part in value, "reviewed execution rule is absent: " + path)
                value = value[part]
            else:
                _require(hasattr(value, part), "reviewed execution rule is absent: " + path)
                value = getattr(value, part)
        _require(not callable(value), "reviewed execution rule cannot be callable")
        return json_value(value)

    mechanics = []
    for node in nodes:
        session = getattr(node, "session", None)
        config = getattr(node, "config", None)
        code_ref = config.get("account_code_ref") if isinstance(config, dict) else None
        if code_ref is not None:
            _require(isinstance(code_ref, dict) and isinstance(code_ref.get("sha256"), str) and
                     SHA.fullmatch(code_ref["sha256"]), "actual account engine has no pinned SHA")
        modules = {}
        for name in ("native", "loader", "engine"):
            module = getattr(node, name, None)
            path = getattr(module, "__file__", None)
            if path is not None:
                _require(Path(path).is_file(), "actual engine module source is unavailable")
                modules[name] = {"module": module.__name__, "sha256": file_hash(path)}
        mechanics.append({
            "type": type(node).__module__ + "." + type(node).__qualname__,
            "replay": callable_code(node.replay), "audit": callable_code(node.audit),
            "preflight": callable_code(node.preflight),
            "account_code_sha256": code_ref["sha256"] if code_ref is not None else None,
            "engine_modules": modules,
            "initial_cash": json_value(node.initial_cash),
            "is_fire": node.is_fire,
            "execution_units": json_value(getattr(node, "execution_units", None)),
            "slot_limit": json_value(getattr(node, "slot_limit", None)),
            "session_clock": json_value(session.get("clock") if isinstance(session, dict) else None),
            "mode": json_value(getattr(node, "mode", None)),
            "account_tables": json_value(getattr(node, "account_tables", None)),
            "role_count": len(node.role_jobs) if hasattr(node, "role_jobs") else
                          len(node.account_jobs) if hasattr(node, "account_jobs") else 1,
            "computation_dependencies": json_value(getattr(node, "computation_dependencies", ())),
        })
    provider = job["provider"]
    mapped_modules = provider.get("dependency_modules", {})
    _require(isinstance(mapped_modules, dict), "provider dependency modules must be named")
    if rule_paths == ["execution_rules"] and not hasattr(adapter, "execution_rules"):
        from .native_execution_rules import native_execution_rules
        rule_values = {"execution_rules": native_execution_rules(prepared, job)}
    else:
        rule_values = {path: value_at(path) for path in rule_paths}
    _require(rule_paths == ["execution_rules"] and
             isinstance(rule_values["execution_rules"], dict) and
             bool(rule_values["execution_rules"]),
             "prepared adapter must expose nonempty actual execution_rules")
    return {"schema": "provider_pool_execution_contract_v1",
            "rule_paths": list(rule_paths),
            "rule_values": rule_values,
            "provider_code": {"entrypoint_sha256": provider["entrypoint"]["sha256"],
                              "function": provider["function"],
                              "dependency_sha256": [ref["sha256"] for ref in provider["dependencies"]],
                              "dependency_mode": provider.get("dependency_mode", "verify"),
                              "dependency_modules": {name: ref["sha256"] for name, ref in
                                                     sorted(mapped_modules.items())}},
            "mechanics": mechanics,
            "calendar_length": len(prepared["sessions"]),
            "scenario_settings": [{name: scenario[name] for name in
                                   ("cost", "delay", "withdrawal")}
                                  for scenario in job["scenarios"]],
            "cache_mode": json_value(getattr(adapter, "cache_scope", None)),
            "shared_account_cache": job["request"].get("account_cache") is not None}


def _validate_execution_contract(prepared, job, expected):
    actual = derive_execution_contract(prepared, job, expected["rule_paths"])
    _require(json_value(actual) == json_value(expected),
             "actual prepared financial execution contract drifted")
    return actual


def _validate_core(core, envelope, *, require_nas):
    _require(isinstance(core, dict) and set(core) ==
             {"schema", "purpose", "runtime", "environment", "max_workers",
              "approved_models"} and
             core["schema"] == "provider_pool_execution_v2", "unknown execution-core schema")
    _require(core["purpose"] in ("engineering_fixture", "research") and
             type(core["max_workers"]) is int and 1 <= core["max_workers"] <= 3,
             "invalid execution purpose or worker bound")
    _require(isinstance(envelope["output_root"], str) and Path(envelope["output_root"]).is_absolute(),
             "pool output must be absolute")
    if require_nas:
        _nas(envelope["output_root"], "pool output must be NAS UNC")
    if core["purpose"] == "research":
        _read_ref(envelope["parent_writer_authority_ref"])
    else:
        _require(envelope["parent_writer_authority_ref"] is None, "fixture cannot inherit a writer authority")
    _require(isinstance(core["approved_models"], dict) and core["approved_models"],
             "execution core has no approved models")
    from ..lanes.adapters import REGISTRY
    for model_key, model in core["approved_models"].items():
        _require(isinstance(model_key, str) and NAME.fullmatch(model_key) and
                 isinstance(model, dict) and set(model) ==
                 {"lane", "execution_contract"} and
                 model["lane"] in REGISTRY, "unknown lane/model specification")
        contract = model["execution_contract"]
        _require(isinstance(contract, dict) and set(contract) ==
                 {"schema", "rule_paths", "rule_values", "provider_code", "mechanics",
                  "calendar_length", "scenario_settings", "cache_mode", "shared_account_cache"} and
                 contract["schema"] == "provider_pool_execution_contract_v1" and
                 contract.get("rule_paths") == ["execution_rules"] and
                 set(contract["rule_values"]) == set(contract["rule_paths"]) and
                 isinstance(contract["rule_values"]["execution_rules"], dict) and
                 bool(contract["rule_values"]["execution_rules"]) and
                 isinstance(contract["mechanics"], list) and contract["mechanics"] and
                 type(contract["calendar_length"]) is int and contract["calendar_length"] >= 2 and
                 isinstance(contract["scenario_settings"], list) and contract["scenario_settings"],
                 "model needs a frozen actual execution contract and explicit rule paths")
    _require(isinstance(envelope["authorizations"], dict) and
             envelope["authorizations"].keys() == core["approved_models"].keys(),
             "authorization must cover exactly the approved models")
    for authorization in envelope["authorizations"].values():
        _require(isinstance(authorization, dict) and set(authorization) ==
                 {"provider_sha256", "financial_contract_sha256"},
                 "unknown finite job authorization")
        for name in ("provider_sha256", "financial_contract_sha256"):
            values = authorization[name]
            _require(isinstance(values, list) and values and len(values) == len(set(values)) and
                     all(isinstance(v, str) and SHA.fullmatch(v) for v in values),
                     "model needs exact provider and financial-contract SHA lists")
    _require(envelope["groups"].keys() == core["approved_models"].keys(),
             "every approved model needs one separate comparable gate group")
    _require(len({(g["lane"], g["comparable_key"]) for g in envelope["groups"].values()}) ==
             len(envelope["groups"]), "distinct models cannot share one timing baseline")
    for model_key, group in envelope["groups"].items():
        _require(isinstance(group, dict) and set(group) ==
                 {"lane", "comparable_key", "stage", "acceptance_ref", "baseline_ref"} and
                 group["lane"] == core["approved_models"][model_key]["lane"] and
                 group["stage"] == "compute" and isinstance(group["comparable_key"], str) and
                 group["comparable_key"], "invalid model-specific compute gate")
        _read_ref(group["acceptance_ref"])
        if group["baseline_ref"] is not None:
            _read_ref(group["baseline_ref"])


@contextmanager
def _engineering_offline():
    from ..adapters.central import CentralStore
    from .central_ledger import MySQLResearchLedger
    old_store, old_ledger = CentralStore.__init__, MySQLResearchLedger.__init__
    old_create, old_connect = socket.create_connection, socket.socket.connect
    old_env = {name: os.environ.get(name) for name in
               ("QR_STORAGE_BACKEND", "QR_PROVIDER_POOL_OFFLINE", "MYSQL_HOST", "MYSQL_USER",
                "MYSQL_PASSWORD", "MYSQL_DATABASE")}

    def denied(*_args, **_kwargs):
        raise RuntimeError("engineering provider pool is offline; Central/network construction denied")

    try:
        CentralStore.__init__ = denied
        MySQLResearchLedger.__init__ = denied
        socket.create_connection = denied
        socket.socket.connect = denied
        os.environ["QR_STORAGE_BACKEND"] = "offline"
        os.environ["QR_PROVIDER_POOL_OFFLINE"] = "1"
        for name in ("MYSQL_HOST", "MYSQL_USER", "MYSQL_PASSWORD", "MYSQL_DATABASE"):
            os.environ.pop(name, None)
        yield
    finally:
        CentralStore.__init__, MySQLResearchLedger.__init__ = old_store, old_ledger
        socket.create_connection, socket.socket.connect = old_create, old_connect
        for name, value in old_env.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def _worker_initialize():
    """Keep the original verified-provider module cache inside one spawn child."""
    global _WORKER_SCOPE
    _require(_WORKER_SCOPE is None, "worker scope initialized twice")
    from .execution import provider_scope
    _WORKER_SCOPE = provider_scope()
    _WORKER_SCOPE.__enter__()
    atexit.register(_WORKER_SCOPE.__exit__, None, None, None)


def _comparison_models(comparison, schema):
    """Map finite parent roles to compute models; v1 remains one-model exact."""
    _require(schema in ('native_provider_execution_jobs_v1', 'native_provider_execution_jobs_v2') and
             isinstance(comparison, dict) and
             (set(comparison) == {'model_key', 'jobs'} or
              (schema == 'native_provider_execution_jobs_v2' and
               set(comparison) == {'model_key', 'jobs', 'job_models'})) and
             isinstance(comparison['model_key'], str) and NAME.fullmatch(comparison['model_key']) and
             isinstance(comparison['jobs'], dict) and comparison['jobs'],
             'invalid parent comparison job group')
    refs = comparison['jobs']
    _require(all(isinstance(role, str) and role and _strict_ref(ref)
                 for role, ref in refs.items()),
             'invalid parent comparison role/ref')
    declared = comparison.get('job_models')
    if declared is None:
        return {role: comparison['model_key'] for role in refs}
    _require(isinstance(declared, dict) and set(declared) == set(refs) and
             all(isinstance(model, str) and NAME.fullmatch(model)
                 for model in declared.values()) and
             comparison['model_key'] in declared.values(),
             'mixed comparison needs exact role-to-model mapping and primary model')
    return declared


def _validate_binding(binding, profile_ref, job_refs, jobs, pilot, core, groups, entry_version):
    _require(isinstance(binding, dict) and set(binding) ==
             {"schema", "profile_ref", "jobs_ref", "closure_group", "pilot"} and
             binding["schema"] == "native_provider_execution_binding_v1",
             "unknown parent provider-execution binding")
    _require(_strict_ref(binding["profile_ref"]) == profile_ref and
             type(binding["pilot"]) is bool and binding["pilot"] == pilot,
             "parent task binds another profile or pilot mode")
    models = {job["model_key"] for job in jobs}
    closure = binding["closure_group"]
    _require(isinstance(closure, dict) and set(closure) ==
             {"lane", "model_key", "comparable_key", "entry_version", "acceptance_ref",
              "baseline_ref", "max_inflight", "output_root"},
             "unknown parent research-delivery closure group")
    primary = closure["model_key"]
    _require(primary in models and primary in groups,
             "parent primary compute model must be present in this cohort")
    group = groups[primary]
    _require(closure["lane"] == group["lane"] and
             closure["entry_version"] == entry_version and
             isinstance(closure["comparable_key"], str) and closure["comparable_key"] and
             (closure["lane"], closure["comparable_key"]) not in
             {(g["lane"], g["comparable_key"]) for g in groups.values()} and
             type(closure["max_inflight"]) is int and 1 <= closure["max_inflight"] <= 3 and
             isinstance(closure["output_root"], str) and Path(closure["output_root"]).is_absolute(),
             "parent research-delivery closure group must be separate from compute groups")
    _nas(closure["output_root"], "parent research-delivery closure output must be NAS UNC")
    _read_ref(closure["acceptance_ref"])
    if closure["baseline_ref"] is not None:
        _read_ref(closure["baseline_ref"])
    registered = json.loads(_read_ref(binding["jobs_ref"]))
    _require(isinstance(registered, dict) and set(registered) == {"schema", "comparisons"} and
             registered["schema"] in ("native_provider_execution_jobs_v1",
                                      "native_provider_execution_jobs_v2") and
             isinstance(registered["comparisons"], dict) and registered["comparisons"],
             "unknown parent provider-execution jobs schema")
    _require(len(job_refs) == len(jobs), "run job refs/results differ")
    by_ref = {canonical_hash(ref): job for ref, job in zip(job_refs, jobs)}
    _require(len(by_ref) == len(job_refs), "run job refs repeat")
    matches = []
    for comparison_id, comparison in registered["comparisons"].items():
        _require(isinstance(comparison_id, str) and comparison_id,
                 "invalid parent comparison identity")
        role_models = _comparison_models(comparison, registered["schema"])
        _require(comparison["model_key"] == primary and
                 all(model in groups and groups[model]["lane"] == closure["lane"]
                     for model in role_models.values()),
                 "parent comparison mixes unrelated compute models or lanes")
        refs = list(comparison["jobs"].values())
        if len({canonical_hash(ref) for ref in refs}) == len(job_refs) and                 {canonical_hash(ref) for ref in refs} == set(by_ref):
            _require(all(by_ref[canonical_hash(ref)]["model_key"] == role_models[role]
                         for role, ref in comparison["jobs"].items()),
                     "parent role uses another declared compute model")
            matches.append(comparison_id)
    _require(len(matches) == 1, "run jobs do not exactly match one parent comparison group")
    return matches[0]


def _execute_job(job_ref, profile_ref, workspace):
    """Same child entry for fresh A and persistent B; no account data crosses IPC."""
    started_at = datetime.now(timezone.utc).isoformat()
    started = time.perf_counter()
    envelope = _json_ref(profile_ref)
    core = _json_ref(envelope["execution_ref"])
    _validate_core(core, envelope, require_nas=core["purpose"] == "research")
    job = _json_ref(job_ref)
    root = Path(envelope["output_root"]) / job["job_id"]
    root.mkdir(parents=False, exist_ok=False)
    stdout_path, stderr_path = root / "stdout.log", root / "stderr.log"
    status, result_ref, error = "failed", None, None
    with stdout_path.open("x", encoding="utf-8", buffering=1) as out, \
         stderr_path.open("x", encoding="utf-8", buffering=1) as err, \
         redirect_stdout(out), redirect_stderr(err):
        try:
            _validate_job(job, core, envelope["authorizations"].get(job["model_key"]),
                          rehash_inputs=True)
            _require(runtime_identity() == core["runtime"] and
                     environment_identity() == core["environment"],
                     "worker runtime/environment drifted")
            if core["purpose"] == "research":
                _read_ref(envelope["parent_writer_authority_ref"])
            scope = _engineering_offline() if core["purpose"] == "engineering_fixture" else nullcontext()
            with scope:
                from .execution import prepare, provider_scope
                verify_provider(job["provider"], workspace)
                from .native_execution_rules import native_worker_io_scope
                with provider_scope(), native_worker_io_scope(job):
                    prepared = prepare(job["provider"], job["request"], workspace)
                    adapter, targets, details = prepared["adapter"], prepared["targets"], prepared["details"]
                    if job["selection"] is not None:
                        choice = job["selection"]
                        _require(hasattr(adapter, "keys") and choice["key"] in adapter.keys,
                                 "selection key differs from native adapter")
                        if hasattr(adapter, "target_directions"):
                            _require(choice["direction"] in adapter.target_directions.values(),
                                     "selection direction differs from native adapter")
                        targets, details = adapter.targets(choice["key"], choice["direction"])
                        adapter.preflight(targets, details)
                    expected_contract = core["approved_models"][job["model_key"]]["execution_contract"]
                    _validate_execution_contract({**prepared, "targets": targets, "details": details}, job, expected_contract)
                    computation = (computation_identity(adapter) if job["computation_mode"] == "native"
                                   else {**job["request"]["runtime"], "provider": canonical_hash(job["provider"])})
                    store = RunStore(root)
                    frozen_accounts = []
                    for scenario in job["scenarios"]:
                        identity = account_identity(adapter, targets, details,
                                                    cost=scenario["cost"], delay=scenario["delay"],
                                                    withdrawal=scenario["withdrawal"], computation_files=computation)
                        _require(json_value(identity) == json_value(scenario["expected_identity"]) and
                                 canonical_hash(identity) == canonical_hash(scenario["expected_identity"]),
                                 "actual complete NI differs from the frozen expected identity")
                        frozen_accounts.append((scenario, identity, canonical_hash(identity)))
                    accounts = {}
                    for scenario, identity, account_id in frozen_accounts:
                        _, account_ref = execute_account(adapter, store, store, account_id, identity,
                            targets, details, cost=scenario["cost"], delay=scenario["delay"],
                            withdrawal=scenario["withdrawal"],
                            shared_cache=job["request"].get("account_cache")
                            if core["purpose"] == "research" else None)
                        accounts[scenario["name"]] = account_ref
                    result = {"schema": "provider_pool_job_result_v1", "job_id": job["job_id"],
                              "cell_id": job["cell_id"], "model_key": job["model_key"],
                              "status": "completed_compute_only", "job_ref": job_ref,
                              "accounts": accounts, "research_closure": False}
                    write_json(root / "result.json", result)
                    result_ref = _file_ref(root / "result.json")
                    status = "completed"
        except BaseException as exc:
            error = {"type": type(exc).__name__, "message": str(exc)}
            traceback.print_exc()
            write_json(root / "failure.json", {"schema": "provider_pool_job_failure_v1",
                       "job_ref": job_ref, "error": error, "automatic_retry": False})
            result_ref = _file_ref(root / "failure.json")
    clock = {"started_at_utc": started_at, "finished_at_utc": datetime.now(timezone.utc).isoformat(),
             "worker_wall_seconds": time.perf_counter() - started, "status": status}
    write_json(root / "clock.json", clock)
    return {"job_id": job["job_id"], "cell_id": job["cell_id"], "model_key": job["model_key"],
            "status": status, "result_ref": result_ref, "clock_ref": _file_ref(root / "clock.json"),
            "stdout_ref": _file_ref(stdout_path), "stderr_ref": _file_ref(stderr_path), "error": error}


class ProviderPool:
    """Reserve exact model cells, compute in spawned processes, then observe."""

    def __init__(self, profile_ref, workspace, *, fresh=False, require_nas=True):
        self.profile_ref = _strict_ref(profile_ref)
        self.workspace = Path(workspace).resolve()
        self.fresh = fresh
        self.require_nas = require_nas
        _require(type(fresh) is bool and type(require_nas) is bool, "invalid pool switches")
        envelope = _json_ref(profile_ref)
        _require(set(envelope) == {"schema", "execution_ref", "gate_root", "groups",
                                   "output_root", "parent_writer_authority_ref",
                                   "authorizations"} and
                 envelope["schema"] == "provider_pool_profile_v2", "unknown pool profile envelope")
        core = _json_ref(envelope["execution_ref"])
        _validate_core(core, envelope, require_nas=require_nas)
        _require(not (core["purpose"] == "research" and fresh),
                 "research pool requires persistent spawned workers; fresh is fixture-only")
        if require_nas:
            _nas(envelope["gate_root"], "performance gate must be NAS UNC")
            _nas(envelope["output_root"], "pool outputs must be NAS UNC")
        self.envelope, self.core = envelope, core
        self.entry_version = envelope["execution_ref"]["sha256"]
        Path(envelope["output_root"]).mkdir(parents=True, exist_ok=True)
        self.gate = PerformanceGate(envelope["gate_root"], require_nas=require_nas)

    def _observe(self, reservation, job, outcome, started, validate):
        status, correctness, complete, failure_code, validation_ref = "failed", False, True, None, None
        validation_failure_ref = None
        if outcome["status"] == "completed":
            try:
                validation = validate(outcome)
                _require(isinstance(validation, dict) and set(validation) ==
                         {"correctness_passed", "observation_complete", "validation_ref"},
                         "validator must return explicit correctness, completeness and saved proof")
                validation_ref = _strict_ref(validation["validation_ref"])
                _read_ref(validation_ref)
                correctness, complete = validation["correctness_passed"], validation["observation_complete"]
                _require(type(correctness) is bool and type(complete) is bool, "validator flags must be bool")
                if correctness and complete:
                    status = "completed"
                else:
                    failure_code = "validation_failed"
            except BaseException as exc:
                failure_code = "validation_error_" + type(exc).__name__
                path = Path(self.envelope["output_root"]) / job["job_id"] / "validation-failure.json"
                write_json(path, {"schema": "provider_pool_validation_failure_v1",
                           "job_id": job["job_id"], "job_result_ref": outcome["result_ref"],
                           "error_type": type(exc).__name__, "error_message": str(exc),
                           "traceback": traceback.format_exc(), "automatic_retry": False})
                validation_failure_ref = _file_ref(path)
        else:
            failure_code = "worker_" + outcome.get("error", {}).get("type", "unknown")
        elapsed = max(time.perf_counter() - started, 1e-9)
        group = self.envelope["groups"][job["model_key"]]
        observation = {"schema": "performance_gate_observation_v1", **reservation,
                       "stage": group["stage"], "entry_version": self.entry_version,
                       "status": status, "wall_seconds": elapsed,
                       "correctness_passed": correctness, "observation_complete": complete,
                       "failure_code": failure_code, "job_result_ref": outcome["result_ref"],
                       "validation_ref": validation_ref,
                       "validation_failure_ref": validation_failure_ref}
        path = Path(self.envelope["output_root"]) / job["job_id"] / "gate-observation.json"
        write_json(path, observation)
        decision = self.gate.observe(reservation, status=status, wall_seconds=elapsed,
                                     correctness_passed=correctness, observation_complete=complete,
                                     evidence_ref=_file_ref(path), failure_code=failure_code)
        return {"job_id": job["job_id"], "status": status, "result_ref": outcome["result_ref"],
                "observation_ref": _file_ref(path), "validation_ref": validation_ref,
                "validation_failure_ref": validation_failure_ref,
                "gate_decision": decision}

    def _authorize_parent(self, job_refs, jobs, pilot):
        if self.core["purpose"] != "research":
            return None
        from .central_ledger import MySQLResearchLedger
        from .session import require_session
        lane = jobs[0]["lane"]
        _require(all(job["lane"] == lane for job in jobs), "research batch mixes lanes")
        ledger = MySQLResearchLedger(lane, workspace=self.workspace)
        state = ledger.status()["state"]
        task = require_session(ledger, state, batch=True)
        _require(timing_context().get("root_run_id") == task["run_id"],
                 "parent task timing context differs from active research session")
        binding = _json_ref(_strict_ref(task["provider_execution_ref"]))
        return _validate_binding(binding, self.profile_ref, job_refs, jobs, pilot,
                                 self.core, self.envelope["groups"], self.entry_version)

    def run(self, job_refs, validate=None, pilot=False):
        """Return compute-only records and an outer clock through executor shutdown."""
        started_at = datetime.now(timezone.utc).isoformat()
        started = time.perf_counter()
        clock_path = Path(self.envelope["output_root"]) / ("pool-run-" + uuid.uuid4().hex + ".clock.json")
        status = "failed"
        try:
            result = self._run(job_refs, validate=validate, pilot=pilot)
            status = ("dispatch_stopped" if result["submitted"] < result["requested"] or
                      result.get("dispatch_stopped_reason") or
                      any(not row["gate_decision"]["allowed"] for row in result["results"])
                      else "completed" if all(row["status"] == "completed" for row in result["results"])
                      else "completed_with_failed_attempts")
        finally:
            write_json(clock_path, {"schema": "provider_pool_outer_clock_v1",
                       "started_at_utc": started_at,
                       "finished_at_utc": datetime.now(timezone.utc).isoformat(),
                       "outer_wall_seconds": max(time.perf_counter() - started, 1e-9),
                       "status": status, "includes_executor_shutdown": True,
                       "includes_validation": True, "research_closure": False})
        result["outer_clock_ref"] = _file_ref(clock_path)
        return result

    def _run(self, job_refs, validate=None, pilot=False):
        _require(callable(validate), "a saved independent validation callback is required before dispatch")
        _require(type(pilot) is bool and isinstance(job_refs, (list, tuple)) and job_refs,
                 "run needs explicit job refs and pilot flag")
        _require(runtime_identity() == self.core["runtime"] and
                 environment_identity() == self.core["environment"],
                 "parent runtime/environment drifted from execution profile")
        jobs = []
        for reference in job_refs:
            job = _json_ref(reference)
            # The parent checks the complete frozen graph declaration. The child
            # hashes actual input bytes once, immediately before native prepare.
            _validate_job(job, self.core, self.envelope["authorizations"].get(job["model_key"]),
                          rehash_inputs=False)
            _require(not (Path(self.envelope["output_root"]) / job["job_id"]).exists(),
                     "job output already exists; automatic retry is forbidden")
            jobs.append((reference, job))
        _require(len({j["job_id"] for _, j in jobs}) == len(jobs) and
                 len({j["cell_id"] for _, j in jobs}) == len(jobs),
                 "batch repeats a task or cell")
        comparison_id = self._authorize_parent(job_refs, [job for _, job in jobs], pilot)
        for model_key in {j["model_key"] for _, j in jobs}:
            group = self.envelope["groups"][model_key]
            self.gate.register(group["lane"], group["comparable_key"], self.entry_version,
                               group["acceptance_ref"], stage=group["stage"],
                               max_inflight=self.core["max_workers"], baseline_ref=group["baseline_ref"])

        results, pending = [], {}
        stopped_reason = None
        # The gate itself admits parallel baseline pilots only when its saved
        # acceptance explicitly permits them.  A pilot flag never silently
        # changes the measured worker count relative to this entry version.
        limit = 1 if self.fresh else self.core["max_workers"]
        context = multiprocessing.get_context("spawn")

        def dispatch(executor, reference, job):
            group = self.envelope["groups"][job["model_key"]]
            # A caller may authorize one bounded pilot arm containing more than
            # the five cells needed to freeze its baseline.  Once the gate has
            # frozen that baseline, the remaining cells use its ordinary
            # non-pilot path; reserve remains the atomic dispatch authority.
            decision = self.gate.check(group["lane"], group["comparable_key"],
                                       self.entry_version)
            reservation = self.gate.reserve(group["lane"], group["comparable_key"],
                                            job["job_id"], self.entry_version,
                                            cell_id=job["cell_id"],
                                            pilot=pilot and decision["pilot_only"],
                                            max_inflight=limit)
            started = time.perf_counter()
            try:
                future = executor.submit(_execute_job, reference,
                                         self.profile_ref, str(self.workspace))
            except BaseException as exc:
                root = Path(self.envelope["output_root"]) / job["job_id"]
                root.mkdir(exist_ok=True)
                write_json(root / "dispatch-failure.json", {"schema": "provider_pool_dispatch_failure_v1",
                           "job_ref": reference, "error": {"type": type(exc).__name__,
                           "message": str(exc)}, "automatic_retry": False})
                outcome = {"status": "failed", "error": {"type": type(exc).__name__},
                           "result_ref": _file_ref(root / "dispatch-failure.json")}
                results.append(self._observe(reservation, job, outcome, started, validate))
                return False
            pending[future] = (job, reservation, started)
            return True

        def collect():
            done, _ = wait(pending, return_when=FIRST_COMPLETED)
            for future in done:
                job, reservation, started = pending.pop(future)
                try:
                    outcome = future.result()
                except BaseException as exc:
                    root = Path(self.envelope["output_root"]) / job["job_id"]
                    root.mkdir(exist_ok=True)
                    write_json(root / "transport-failure.json", {"schema": "provider_pool_transport_failure_v1",
                               "error": {"type": type(exc).__name__, "message": str(exc)},
                               "automatic_retry": False})
                    outcome = {"status": "failed", "error": {"type": type(exc).__name__},
                               "result_ref": _file_ref(root / "transport-failure.json")}
                results.append(self._observe(reservation, job, outcome, started, validate))

        if self.fresh:
            for reference, job in jobs:
                try:
                    with ProcessPoolExecutor(max_workers=1, mp_context=context,
                                             initializer=_worker_initialize) as executor:
                        if dispatch(executor, reference, job):
                            collect()
                except DispatchBlocked as exc:
                    stopped_reason = str(exc)
                    break
                if not results[-1]["gate_decision"]["allowed"]:
                    stopped_reason = results[-1]["gate_decision"]["reason"]
                    break
        else:
            with ProcessPoolExecutor(max_workers=limit, mp_context=context,
                                     initializer=_worker_initialize) as executor:
                iterator = iter(jobs)
                blocked = False
                dispatch_error = None
                while True:
                    while not blocked and len(pending) < limit:
                        next_job = next(iterator, None)
                        if next_job is None:
                            blocked = True
                            break
                        try:
                            sent = dispatch(executor, *next_job)
                            if not sent and not results[-1]["gate_decision"]["allowed"]:
                                blocked = True
                                stopped_reason = results[-1]["gate_decision"]["reason"]
                        except DispatchBlocked as exc:
                            blocked = True
                            stopped_reason = str(exc)
                        except BaseException as exc:
                            dispatch_error = exc
                            blocked = True
                    if not pending:
                        break
                    collect()
                    if any(not row["gate_decision"]["allowed"] for row in results):
                        blocked = True  # Already running work is still drained.
                        stopped_reason = next(row["gate_decision"]["reason"] for row in results
                                              if not row["gate_decision"]["allowed"])
                if dispatch_error is not None:
                    raise dispatch_error
        return {"schema": "provider_pool_run_result_v1", "entry_version": self.entry_version,
                "submitted": len(results), "requested": len(jobs), "results": results,
                "dispatch_stopped_reason": stopped_reason,
                "parent_comparison_id": comparison_id, "research_closure": False,
                "automatic_retry": False}
