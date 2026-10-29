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
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        # Archived logical inputs retain their original path/SHA/bytes contract.
        # Use the existing registered evidence reader only for an absent file;
        # changed local bytes still fail below, without a CAS fallback.
        from ..adapters.central import resolve_evidence
        path = resolve_evidence(ref, Path.cwd())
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


def _resume_financial_projection(job):
    """Compare old/new work without treating a code-only runtime as economics."""
    request = dict(job["request"])
    request.pop("runtime", None)
    scenarios = []
    for row in job["scenarios"]:
        scenario = dict(row)
        if job["computation_mode"] == "continuity":
            identity = dict(scenario["expected_identity"])
            identity.pop("computation_files", None)
            scenario["expected_identity"] = identity
        scenarios.append(scenario)
    return {"cell_id": job["cell_id"], "lane": job["lane"],
            "provider": job["provider"], "provider_sha256": job["provider_sha256"],
            "request": request, "selection": job["selection"],
            "scenarios": scenarios, "computation_mode": job["computation_mode"]}


def _typed_equal(left, right):
    return canonical_hash(json_value(left)) == canonical_hash(json_value(right))


def _contained(path, root):
    _require(Path(path).resolve().is_relative_to(Path(root).resolve()),
             "saved result leaves its original frozen output root")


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
             type(core["max_workers"]) is int and 1 <= core["max_workers"] <= 5,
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


def _selected_original_implementation_check(prepared, job, targets, details):
    """Recreate the original runner's check on the selected native target.

    Expected NI is only a required-field guard here; the check itself comes
    from the actual selected target, receipt, sessions and frozen admission.
    """
    if job["computation_mode"] != "native" or not job["request"].get("implementation_checks"):
        return details
    choice = job["selection"]
    if choice is None:
        return details
    adapter = prepared["adapter"]
    directions = getattr(adapter, "target_directions", {})
    candidate = (isinstance(directions, dict) and
                 choice["direction"] == directions.get("candidate") and
                 choice["key"] == adapter.keys[0])
    declaration = details.get("implementation")
    inactive = isinstance(declaration, dict) and declaration.get("signal_start", "absent") is None
    if not candidate and not inactive:
        return details
    _require(all("implementation_check" in row["expected_identity"] for row in job["scenarios"]),
             "selected original implementation check absent from frozen expected NI")
    historical = job["request"].get("historical_admission")
    inactive_evidence = None
    if inactive:
        _require(historical is not None and callable(getattr(adapter, "historical_inactive_evidence", None)),
                 "inactive historical target lacks its original admission and evidence method")
        inactive_evidence = adapter.historical_inactive_evidence(choice["key"], job["request"]["mandate"])
    from .implementation import prepare_check
    details["_implementation_check"] = prepare_check(
        adapter, targets, details, prepared["sessions"], job["request"]["constraints"],
        historical_admission=historical, historical_inactive_rule=inactive_evidence)
    return details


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
                    details = _selected_original_implementation_check(prepared, job, targets, details)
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
             "worker_PID": os.getpid(), "worker_parent_PID": os.getppid(),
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
        self._batch_executor = None
        self._batch_id = None

    @contextmanager
    def batch(self):
        """Reuse at most three workers; each run still authorizes and gates its jobs."""
        _require(not self.fresh and self._batch_executor is None, "nested/fresh worker batches are forbidden")
        batch_id = uuid.uuid4().hex
        tick = time.perf_counter()
        started = datetime.now(timezone.utc).isoformat()
        status = "failed"
        try:
            with ProcessPoolExecutor(max_workers=self.core["max_workers"],
                    mp_context=multiprocessing.get_context("spawn"), initializer=_worker_initialize) as executor:
                self._batch_executor, self._batch_id = executor, batch_id
                yield self
                status = "completed"
        finally:
            self._batch_executor = self._batch_id = None
            write_json(Path(self.envelope["output_root"]) / ("batch-" + batch_id + ".clock.json"),
                {"schema": "provider_pool_batch_clock_v1", "batch_id": batch_id,
                 "started_at_utc": started, "finished_at_utc": datetime.now(timezone.utc).isoformat(),
                 "outer_wall_seconds": time.perf_counter() - tick, "status": status,
                 "includes_executor_shutdown": True, "max_workers": self.core["max_workers"],
                 "research_closure": False, "automatic_retry": False})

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
                from .resource_control import current_policy
                resource = current_policy()
                if resource is not None:
                    resource.observe_error(exc, stage="validation")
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
        binding_ref = _strict_ref(task["provider_execution_ref"])
        binding = _json_ref(binding_ref)
        comparison_id = _validate_binding(binding, self.profile_ref, job_refs, jobs, pilot,
                                          self.core, self.envelope["groups"], self.entry_version)
        return comparison_id, binding_ref

    def _saved_resume(self, resume_ref, job_refs, job_pairs, comparison_id,
                      live_binding_ref, pilot, validate):
        """Revalidate old completed books; never reserve or observe their cells."""
        jobs = [job for _, job in job_pairs]
        _require(self.core["purpose"] == "research" and not self.fresh and
                 comparison_id is not None, "saved resume requires the full live research batch")
        resume = _json_ref(resume_ref)
        fields = {"schema", "author", "comparison_id", "original_comparison_id",
                  "original_profile_ref",
                  "original_binding_ref", "original_pool_run_ref", "repaired_profile_ref",
                  "repaired_binding_ref", "repair_ref", "validation_ref",
                  "base_technical_link_ref", "saved"}
        _require(set(resume) == fields and resume["schema"] == "provider_pool_saved_resume_v1" and
                 resume["author"] == "Root" and resume["comparison_id"] == comparison_id and
                 isinstance(resume["original_comparison_id"], str) and
                 resume["original_comparison_id"] and
                 resume["repaired_profile_ref"] == self.profile_ref and
                 resume["repaired_binding_ref"] == live_binding_ref,
                 "unknown or unbound Root saved-resume evidence")
        old_profile_ref = _strict_ref(resume["original_profile_ref"])
        old_profile = _json_ref(old_profile_ref)
        _require(old_profile.get("schema") == "provider_pool_profile_v2" and
                 old_profile["output_root"] != self.envelope["output_root"],
                 "saved attempt must retain a distinct original output root")
        _nas(old_profile["output_root"], "original saved output must be NAS UNC")
        old_core_ref = _strict_ref(old_profile["execution_ref"])
        old_core = _json_ref(old_core_ref)
        old_binding = _json_ref(resume["original_binding_ref"])
        new_binding = _json_ref(resume["repaired_binding_ref"])
        _require(_validate_binding(new_binding, self.profile_ref, job_refs, jobs, pilot,
                                   self.core, self.envelope["groups"], self.entry_version) == comparison_id,
                 "repair binding differs from the live full batch")
        old_inventory = _json_ref(old_binding["jobs_ref"])
        old_comparison = old_inventory["comparisons"].get(resume["original_comparison_id"])
        _require(isinstance(old_comparison, dict), "old comparison absent from frozen inventory")
        old_refs = list(old_comparison["jobs"].values())
        old_jobs = [_json_ref(ref) for ref in old_refs]
        for original in old_jobs:
            _validate_job(original, old_core,
                          old_profile["authorizations"].get(original["model_key"]),
                          rehash_inputs=False)
        _require(_validate_binding(old_binding, old_profile_ref, old_refs, old_jobs, pilot,
                                   old_core, old_profile["groups"], old_core_ref["sha256"]) ==
                 resume["original_comparison_id"],
                 "old comparison/profile/binding linkage differs")
        by_cell = {job["cell_id"]: (ref, job) for ref, job in zip(old_refs, old_jobs)}
        _require(len(by_cell) == len(old_jobs) == len(jobs),
                 "old and new full batches need unique equal cell inventories")
        _require(set(by_cell) == {job["cell_id"] for job in jobs},
                 "repair changed the economic cell inventory")
        old_ids = {job["job_id"] for job in old_jobs}
        _require(len(old_ids) == len(old_jobs), "old job IDs repeat")
        base_changed = False
        for job in jobs:
            _, original = by_cell[job["cell_id"]]
            _require(_typed_equal(_resume_financial_projection(original),
                                  _resume_financial_projection(job)),
                     "repaired batch changed a job's financial projection")
            if job["computation_mode"] == "native":
                _require(all(_typed_equal(a["expected_identity"], b["expected_identity"]) for a, b in
                             zip(original["scenarios"], job["scenarios"])),
                         "repaired native job changed its complete NI")
            else:
                base_changed |= not _typed_equal(original["scenarios"], job["scenarios"])
        if base_changed:
            link = _json_ref(resume["base_technical_link_ref"])
            _require(link.get("author") == "/root" and link.get("status") == "passed" and
                     link.get("all_ten_tables_typed_exact") is True and
                     isinstance(link.get("records"), list) and link["records"],
                     "changed Base technical NI lacks the Root's full typed link")
            pairs = {(canonical_hash(row["original_identity"]),
                      canonical_hash(row["current_identity"])) for row in link["records"]}
            for job in jobs:
                if job["computation_mode"] != "continuity":
                    continue
                old = by_cell[job["cell_id"]][1]
                for a, b in zip(old["scenarios"], job["scenarios"]):
                    _require((canonical_hash(a["expected_identity"]),
                              canonical_hash(b["expected_identity"])) in pairs,
                             "Base NI pair absent from Root's complete technical link")
        else:
            _require(resume["base_technical_link_ref"] is None or
                     _strict_ref(resume["base_technical_link_ref"]),
                     "invalid optional Base technical link")
        repair, validation = _json_ref(resume["repair_ref"]), _json_ref(resume["validation_ref"])
        _require(repair.get("schema") == "performance_gate_repair_v1" and
                 validation.get("schema") == "performance_gate_validation_v1" and
                 validation.get("repair_ref") == resume["repair_ref"] and
                 repair.get("new_entry_version") == self.entry_version and
                 validation.get("new_entry_version") == self.entry_version and
                 validation.get("correctness_passed") is True and
                 validation.get("observation_complete") is True and
                 validation.get("limited_validation") is True and
                 validation.get("performance_recovered") is True,
                 "Root repair and finite validation do not bind this recovered entry")
        recovered = [(key, group) for key, group in self.envelope["groups"].items()
                     if group["lane"] == repair.get("lane") and
                     group["comparable_key"] == repair.get("comparable_key") and
                     group["stage"] == repair.get("stage")]
        _require(len(recovered) == 1 and
                 all(validation.get(name) == repair.get(name) for name in
                     ("lane", "comparable_key", "stage")) and
                 repair.get("old_entry_version") == old_core_ref["sha256"] and
                 validation.get("old_entry_version") == old_core_ref["sha256"] and
                 repair.get("block_id") == validation.get("block_id") and
                 repair.get("new_acceptance_ref") == recovered[0][1]["acceptance_ref"],
                 "repair changed its blocked compute group or old/new entry")
        old_run = _json_ref(resume["original_pool_run_ref"])
        _require(old_run.get("schema") == "provider_pool_run_result_v1" and
                 old_run.get("entry_version") == old_core_ref["sha256"] and
                 old_run.get("parent_comparison_id") == resume["original_comparison_id"] and
                 isinstance(old_run.get("results"), list),
                 "old pool run is not the frozen partial comparison")
        old_results = {row.get("job_id"): row for row in old_run["results"]}
        _require(len(old_results) == len(old_run["results"]), "old run repeated a job result")
        _require(isinstance(resume["saved"], list) and resume["saved"],
                 "saved resume needs an explicit completed subset")
        new_by_ref = {canonical_hash(ref): job for ref, job in job_pairs}
        declared_saved_ids = set()
        for row in resume["saved"]:
            _require(isinstance(row, dict) and isinstance(row.get("new_job_ref"), dict),
                     "invalid saved job reference")
            job = new_by_ref.get(canonical_hash(row["new_job_ref"]))
            _require(job is not None, "saved result is absent from the new full batch")
            declared_saved_ids.add(job["job_id"])
        _require(declared_saved_ids == {job_id for job_id, row in old_results.items()
                                       if row.get("status") == "completed"} and
                 set(old_results) <= old_ids,
                 "resume omitted or replaced an old completed cell")
        gate_decisions = {}
        expected_successes = {}
        for row in resume["saved"]:
            job = new_by_ref.get(canonical_hash(row["new_job_ref"]))
            group = self.envelope["groups"][job["model_key"]]
            key = (group["lane"], group["comparable_key"])
            expected_successes[key] = expected_successes.get(key, 0) + 1
        for lane, comparable_key in expected_successes:
            decision = self.gate.check(lane, comparable_key, self.entry_version)
            _require(decision["allowed"] and decision["pending_count"] == 0 and
                     decision["successful_cells"] >= expected_successes[(lane, comparable_key)],
                     "saved success cannot be reused while its original gate is blocked, reset or pending")
            gate_decisions[(lane, comparable_key)] = decision
        saved_rows, saved_keys = [], set()
        for row in resume["saved"]:
            _require(isinstance(row, dict) and set(row) ==
                     {"new_job_ref", "old_job_ref", "old_result_ref",
                      "old_observation_ref", "old_validation_ref"},
                     "unknown saved-job resume row")
            new_ref, old_ref = _strict_ref(row["new_job_ref"]), _strict_ref(row["old_job_ref"])
            key = canonical_hash(new_ref)
            _require(key in new_by_ref and key not in saved_keys,
                     "saved result is absent from or repeated in the new full batch")
            job = new_by_ref[key]
            expected_old_ref, original = by_cell[job["cell_id"]]
            _require(old_ref == expected_old_ref and job["computation_mode"] == "native" and
                     job["job_id"] == original["job_id"],
                     "saved job must retain its exact old native identity and job ID")
            previous = old_results.get(original["job_id"])
            _require(isinstance(previous, dict) and previous.get("status") == "completed" and
                     previous.get("result_ref") == row["old_result_ref"] and
                     previous.get("observation_ref") == row["old_observation_ref"] and
                     previous.get("validation_ref") == row["old_validation_ref"] and
                     type(previous.get("gate_decision", {}).get("allowed")) is bool,
                     "saved job is not a completed old result with a gate decision")
            result = _json_ref(row["old_result_ref"])
            _require(result.get("schema") == "provider_pool_job_result_v1" and
                     result.get("status") == "completed_compute_only" and
                     result.get("job_id") == original["job_id"] and
                     result.get("cell_id") == original["cell_id"] and
                     result.get("job_ref") == old_ref and
                     result.get("research_closure") is False and
                     isinstance(result.get("accounts"), dict) and
                     set(result["accounts"]) == {s["name"] for s in original["scenarios"]},
                     "old completed worker result changed")
            _contained(row["old_result_ref"]["path"],
                       Path(old_profile["output_root"]) / original["job_id"])
            _contained(row["old_observation_ref"]["path"],
                       Path(old_profile["output_root"]) / original["job_id"])
            observed = _json_ref(row["old_observation_ref"])
            group = old_profile["groups"][original["model_key"]]
            current_group = self.envelope["groups"][job["model_key"]]
            _require(all(group[name] == current_group[name] for name in
                         ("lane", "comparable_key", "stage")),
                     "saved success moved to another compute gate group")
            _require(all(_typed_equal(observed.get(k), v) for k, v in
                         {"schema": "performance_gate_observation_v1",
                          "lane": group["lane"], "comparable_key": group["comparable_key"],
                          "stage": group["stage"], "entry_version": old_core_ref["sha256"],
                          "cell_id": original["cell_id"], "status": "completed",
                          "correctness_passed": True, "observation_complete": True,
                          "job_result_ref": row["old_result_ref"],
                          "validation_ref": row["old_validation_ref"]}.items()),
                     "old successful gate observation differs from the frozen result")
            prior_validation = _json_ref(row["old_validation_ref"])
            _require(prior_validation.get("status") == "passed" and
                     isinstance(prior_validation.get("accounts"), dict),
                     "saved result lacks its old parent validation")
            old_store = RunStore(Path(row["old_result_ref"]["path"]).parent)
            validated = set()
            for scenario in original["scenarios"]:
                account = result["accounts"][scenario["name"]]
                identity = scenario["expected_identity"]
                account_id = canonical_hash(identity)
                _require(account.get("account_id") == account_id and
                         _typed_equal(account.get("identity"), identity) and
                         account.get("audit", {}).get("status") == "passed",
                         "saved account differs from its complete frozen NI or audit")
                manifest = old_store.verify_account_files(account_id, identity)
                _require(file_hash(old_store.root / "accounts" / account_id / "manifest.json") ==
                         account.get("manifest_sha256") and
                         _typed_equal(manifest.get("identity"), identity) and
                         len(manifest["tables"]) == 10 and
                         account_id in prior_validation["accounts"] and
                         _typed_equal(prior_validation["accounts"][account_id].get("identity"), identity) and
                         prior_validation["accounts"][account_id].get("audit", {}).get("status") == "passed" and
                         _typed_equal(prior_validation["accounts"][account_id].get("tables"),
                                      manifest["tables"]),
                         "saved ten-table account differs from the old parent proof")
                validated.add(account_id)
            _require(set(prior_validation["accounts"]) == validated,
                     "old parent proof contains another account")
            # The unmodified parent callback reloads books, audits current
            # targets, publishes the shared cache and saves a new proof.
            outcome = {"status": "completed", "job_id": job["job_id"],
                       "cell_id": job["cell_id"], "model_key": job["model_key"],
                       "result_ref": row["old_result_ref"]}
            current_validation = validate(outcome)
            _require(isinstance(current_validation, dict) and
                     set(current_validation) == {"correctness_passed", "observation_complete",
                                                 "validation_ref"} and
                     current_validation["correctness_passed"] is True and
                     current_validation["observation_complete"] is True,
                     "saved result failed current parent validation")
            current_proof_ref = _strict_ref(current_validation["validation_ref"])
            _require(current_proof_ref != row["old_validation_ref"],
                     "current parent validation must save a fresh proof")
            _nas(current_proof_ref["path"], "current parent validation must be NAS UNC")
            current_proof = _json_ref(current_proof_ref)
            _require(current_proof.get("status") == "passed" and
                     set(current_proof.get("accounts", {})) == validated,
                     "current parent validation did not preserve the saved accounts")
            for account_id in validated:
                current_account = current_proof["accounts"][account_id]
                old_account = prior_validation["accounts"][account_id]
                _require(_typed_equal(current_account.get("identity"), old_account["identity"]) and
                         _typed_equal(current_account.get("audit"), old_account["audit"]) and
                         _typed_equal(current_account.get("tables"), old_account["tables"]),
                         "current parent validation changed a saved account")
            decision = gate_decisions[(current_group["lane"], current_group["comparable_key"])]
            saved_rows.append({"job_id": job["job_id"], "status": "completed",
                               "saved_completed": True, "result_ref": row["old_result_ref"],
                               "observation_ref": row["old_observation_ref"],
                               "old_validation_ref": row["old_validation_ref"],
                               "validation_ref": current_proof_ref,
                               "validation_failure_ref": None, "gate_decision": decision})
            saved_keys.add(key)
        pending = []
        saved_ids = {row["job_id"] for row in saved_rows}
        for ref, job in job_pairs:
            if canonical_hash(ref) in saved_keys:
                continue
            old = by_cell[job["cell_id"]][1]
            _require(job["job_id"] != old["job_id"] and job["job_id"] not in old_ids and
                     old_results.get(old["job_id"], {}).get("status") != "completed" and
                     job["job_id"] not in saved_ids,
                     "unfinished cell needs a new attempt ID; completed cell cannot dispatch")
            pending.append((ref, job))
        _require(len(saved_rows) + len(pending) == len(jobs),
                 "resume must account for every authorized job exactly once")
        return saved_rows, pending

    def run(self, job_refs, validate=None, pilot=False, resume_ref=None):
        """Return compute-only records and an outer clock through executor shutdown."""
        started_at = datetime.now(timezone.utc).isoformat()
        started = time.perf_counter()
        clock_path = Path(self.envelope["output_root"]) / ("pool-run-" + uuid.uuid4().hex + ".clock.json")
        status = "failed"
        batch_id = getattr(self, "_batch_id", None)
        try:
            result = self._run(job_refs, validate=validate, pilot=pilot, resume_ref=resume_ref)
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
                       "status": status, "includes_executor_shutdown": batch_id is None,
                       "batch_id": batch_id,
                       "includes_validation": True, "research_closure": False})
        result["outer_clock_ref"] = _file_ref(clock_path)
        return result

    def _run(self, job_refs, validate=None, pilot=False, resume_ref=None):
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
        parent = self._authorize_parent(job_refs, [job for _, job in jobs], pilot)
        comparison_id, live_binding_ref = parent if parent is not None else (None, None)
        for model_key in {j["model_key"] for _, j in jobs}:
            group = self.envelope["groups"][model_key]
            self.gate.register(group["lane"], group["comparable_key"], self.entry_version,
                               group["acceptance_ref"], stage=group["stage"],
                               max_inflight=self.core["max_workers"], baseline_ref=group["baseline_ref"])

        if resume_ref is None:
            results, dispatch_jobs = [], jobs
        else:
            results, dispatch_jobs = self._saved_resume(
                _strict_ref(resume_ref), job_refs, jobs, comparison_id,
                live_binding_ref, pilot, validate)
        saved_count = len(results)
        pending = {}
        stopped_reason = None
        from .resource_control import current_policy
        resource = current_policy()
        # The gate itself admits parallel baseline pilots only when its saved
        # acceptance explicitly permits them.  A pilot flag never silently
        # changes the measured worker count relative to this entry version.
        limit = 1 if self.fresh else self.core["max_workers"]
        if resource is not None:
            from .batch_policy import collecting_is_record_only
            if collecting_is_record_only():
                # The original registered count is retained with its baseline.
                # Current Root pipeline capacity is supplied separately by spec.
                limit = min(5, resource.target)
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
                                            max_inflight=min(limit, resource.target) if resource is not None else limit)
            started = time.perf_counter()
            try:
                future = executor.submit(_execute_job, reference,
                                         self.profile_ref, str(self.workspace))
            except BaseException as exc:
                if resource is not None:
                    resource.observe_error(exc, stage="dispatch")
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
                    if resource is not None:
                        resource.observe_error(exc, stage="worker_transport")
                    root = Path(self.envelope["output_root"]) / job["job_id"]
                    root.mkdir(exist_ok=True)
                    write_json(root / "transport-failure.json", {"schema": "provider_pool_transport_failure_v1",
                               "error": {"type": type(exc).__name__, "message": str(exc)},
                               "automatic_retry": False})
                    outcome = {"status": "failed", "error": {"type": type(exc).__name__},
                               "result_ref": _file_ref(root / "transport-failure.json")}
                else:
                    if resource is not None and outcome["status"] != "completed":
                        resource.observe_error(outcome.get("error", {}), stage="worker")
                results.append(self._observe(reservation, job, outcome, started, validate))

        if self.fresh:
            for reference, job in dispatch_jobs:
                try:
                    while resource is not None and resource.decision(0)["cap"] < 1:
                        resource.wait_for_capacity()
                    with ProcessPoolExecutor(max_workers=1, mp_context=context,
                                             initializer=_worker_initialize) as executor:
                        if dispatch(executor, reference, job):
                            if resource is not None:
                                resource.dispatched()
                            collect()
                except DispatchBlocked as exc:
                    stopped_reason = str(exc)
                    break
                if not results[-1]["gate_decision"]["allowed"]:
                    stopped_reason = results[-1]["gate_decision"]["reason"]
                    break
        elif resource is not None:
            # Do not retain idle spawned workers after the live cap falls: they
            # can themselves consume the reserve needed for the next dispatch.
            # Existing tasks are always collected before a graceful shutdown.
            _require(getattr(self, "_batch_executor", None) is None,
                     "resource-controlled work cannot use an externally held executor")
            executor = None
            executor_limit = 0
            index = 0
            blocked = False
            dispatch_error = None
            try:
                while index < len(dispatch_jobs) or pending:
                    if not blocked and index < len(dispatch_jobs):
                        cap = min(limit, resource.decision(len(pending))["cap"])
                        if not pending and cap != executor_limit:
                            if executor is not None:
                                executor.shutdown(wait=True)
                                executor, executor_limit = None, 0
                                # Worker exit can restore dispatch headroom.
                                cap = min(limit, resource.decision(0)["cap"])
                            if cap:
                                executor = ProcessPoolExecutor(max_workers=cap, mp_context=context,
                                                               initializer=_worker_initialize)
                                executor_limit = cap
                        if executor is not None and len(pending) < min(cap, executor_limit):
                            next_job = dispatch_jobs[index]
                            index += 1
                            try:
                                sent = dispatch(executor, *next_job)
                                if sent:
                                    resource.dispatched()
                                elif not results[-1]["gate_decision"]["allowed"]:
                                    blocked = True
                                    stopped_reason = results[-1]["gate_decision"]["reason"]
                            except DispatchBlocked as exc:
                                blocked = True
                                stopped_reason = str(exc)
                            except BaseException as exc:
                                dispatch_error = exc
                                blocked = True
                            continue
                    if pending:
                        collect()
                        if any(not row["gate_decision"]["allowed"] for row in results):
                            blocked = True
                            stopped_reason = next(row["gate_decision"]["reason"] for row in results
                                                  if not row["gate_decision"]["allowed"])
                    elif blocked:
                        break
                    elif index < len(dispatch_jobs):
                        resource.wait_for_capacity()
            finally:
                if executor is not None:
                    executor.shutdown(wait=True)
            if dispatch_error is not None:
                raise dispatch_error
        else:
            active = getattr(self, "_batch_executor", None)
            with (nullcontext(active) if active is not None else
                  ProcessPoolExecutor(max_workers=limit, mp_context=context,
                                      initializer=_worker_initialize)) as executor:
                iterator = iter(dispatch_jobs)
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
        result = {"schema": "provider_pool_run_result_v1", "entry_version": self.entry_version,
                "submitted": len(results), "requested": len(jobs), "results": results,
                "dispatch_stopped_reason": stopped_reason,
                "parent_comparison_id": comparison_id, "research_closure": False,
                "automatic_retry": False}
        if resume_ref is not None:
            result["saved_completed"] = saved_count
            result["new_dispatch_count"] = len(results) - saved_count
        return result
