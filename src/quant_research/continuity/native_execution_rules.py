"""Project pinned rules from actual native engines without changing their NI.

Capability projection does not grant source, research or financial authority.
An engineering bundle is never a production native identity adapter.
"""
from contextlib import contextmanager
from contextvars import ContextVar
import sys
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from ..core.nas_paths import resolved_nas_unc

REGISTRY_SHA = "faadf459234c566ce9e66ceebf748d0f75fdc0f93426abe5ef92eb697c605f71"


def _sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _fail(message):
    raise ValueError("native execution rules: " + message)


def _registry():
    path = Path(__file__).with_name("native_execution_rule_profiles.json")
    if _sha(path) != REGISTRY_SHA:
        _fail("reviewed model registry changed")
    return json.loads(path.read_bytes())


def _function_ref(method):
    function = getattr(method, "__func__", method)
    code = getattr(function, "__code__", None)
    if code is None or not Path(code.co_filename).is_file():
        _fail("actual method source unavailable")
    return {"qualname": function.__qualname__, "sha256": _sha(code.co_filename)}


def _profile(adapter, registry):
    # Match the actual class definition's bytes, not just a class-name string.
    # Native providers loaded from immutable CAS need not retain an old D path.
    matches = []
    for profile in registry["profiles"]:
        for cls in (type(adapter),):
            initializer = cls.__dict__.get("__init__")
            code = getattr(initializer, "__code__", None)
            if code is None:
                continue
            for anchor in profile["class_anchors"]:
                if cls.__name__ == anchor["class_name"] and _sha(code.co_filename) == anchor["source_ref"]["sha256"]:
                    matches.append(profile)
    keys = {p["model"] for p in matches}
    # Most-specific reviewed class wins over its also-reviewed parent.
    for model in ("StockCommon15", "StockPeriod", "LegacyTrend", "HistoricalRecent54", "PeriodFIRE", "PeriodAER", "PeriodTrend", "TrendAccount"):
        if model in keys:
            profile = next(p for p in matches if p["model"] == model)
            for name in ("preflight", "replay", "audit"):
                method = _function_ref(getattr(adapter, name))
                if method["sha256"] not in profile["method_source_sha256"][name]:
                    _fail("unreviewed actual " + model + "." + name)
            if adapter.lane != profile["lane"]:
                _fail("native class/lane mismatch")
            return profile
    _fail("unknown/unreviewed native class; no generic StockResearch/is_fire fallback")


def _policy(policy):
    if policy is None:
        return None
    if not isinstance(policy, dict):
        _fail("original execution policy is not a mapping")
    known = {"minimum_order_notional", "min_notional", "preserve_odd_lot_residue", "symbol_order"}
    if set(policy) - known:
        _fail("unclassified execution-policy fields: " + repr(sorted(set(policy) - known)))
    result = {k: deepcopy(v) for k, v in policy.items() if k != "symbol_order"}
    if "symbol_order" in policy:
        result["symbol_count"] = len(policy["symbol_order"])
        result["symbol_order_rule"] = "original complete NI/input order; no reordering"
    return result


def native_execution_rules(prepared, job):
    """Pure JSON projection. Caller retains existing handwritten rules unchanged."""
    adapter, details = prepared["adapter"], prepared["details"]
    registry = _registry()
    profile = _profile(adapter, registry)
    if type(adapter).__name__ in registry["engineering_classes_rejected"]:
        _fail("engineering bundle cannot stand in for an original native NI")
    for reference in profile["shared_execution_refs"]:
        if _sha(reference["path"]) != reference["sha256"]:
            _fail("reviewed shared execution code changed; new rules/baseline review required")
    if profile["model"] == "HistoricalRecent54":
        inner = getattr(adapter, "inner", None)
        if inner is None or type(inner).__name__ != "HistoricalWeightAccount":
            _fail("original HistoricalWeightAccount inner is required")
        for name in ("replay", "audit"):
            expected = profile['inner_method_source_refs'][name]
            if (_sha(expected['path']) != expected['sha256'] or
                    Path(expected['path']).stat().st_size != expected['bytes'] or
                    _function_ref(getattr(inner, name))['sha256'] != expected['sha256']):
                _fail("unreviewed actual Historical inner " + name)
    config = getattr(adapter, "config", {})
    # Only fixed execution settings; targets, strategy IDs, dates, symbols,
    # financial hand/CP, and all data/path values stay in full NI/job authority.
    config_keys = ("execution_units", "slot_limit", "liquidity_mode", "reserve_fraction", "minimum_order_notional")
    execution_config = {k: deepcopy(config[k]) for k in config_keys if k in config}
    clock = getattr(adapter, "clock", None)
    clock_json = ({k: getattr(clock, k) for k in ("decision_time", "execution_time", "timezone")} if clock is not None else None)
    policy = details.get("execution_policy", getattr(adapter, "policy", None))
    rules = {"schema": "native_production_execution_rules_v1", "model": profile["model"],
        "method_code": {k: _function_ref(getattr(adapter, k)) for k in ("preflight", "replay", "audit")},
        "reviewed_shared_execution_code_sha256": profile["shared_execution_sha256"],
        "initial_cash": adapter.initial_cash,
        "execution_units": getattr(adapter, "execution_units", None),
        "slot_limit": getattr(adapter, "slot_limit", None),
        "execution_config": execution_config, "clock": clock_json,
        "original_execution_policy": _policy(policy),
        "selected_mode": details.get("decision_mode", details.get("mode")),
        "scenario_mechanics": [{k: s[k] for k in ("cost", "delay", "withdrawal")} for s in job["scenarios"]],
        "mechanics": deepcopy(profile["mechanics"])}
    jobs = getattr(adapter, "account_jobs", None)
    if jobs is not None:
        # A label containing a strategy ID is not a stable execution rule.
        known = {"candidate", "control", "reverse", "deployed_base", "base_source_version", "parent", "true_base"}
        rules["ordered_role_mechanics"] = [{"ordinal": n, "role_type": r if r in known else "original_control",
            "cost": c, "delay": d, "withdrawal": w} for n, (_, r, c, d, w) in enumerate(jobs)]
    if profile["model"] == "PeriodFIRE":
        daily = details.get("mode") == "deployed_daily_carry"
        rules["target_policy"] = "DailyCarryPolicy" if daily else "TargetPolicy"
        rules["effective_slot_limit"] = 100000 if daily else 14
        rules["preflight_reserve_fraction"] = .08
        event = getattr(adapter, "share_exchange", None)
        if event is not None:
            # Security identities are fixed here because they are the actual
            # frozen corporate-event protocol endpoints, not a strategy universe.
            rules["share_exchange"] = {k: getattr(event, k) for k in
                ("old_code", "new_code", "endpoint", "protocol_sha", "source_sha")}
    if profile["model"] == "LegacyTrend":
        replay = getattr(adapter.replay, "__func__", adapter.replay)
        owner = getattr(replay, "__globals__", {})
        if "CACHE" not in owner:
            _fail("actual Legacy replay has no reviewed cache owner")
        anchor = resolved_nas_unc(owner["CACHE"])
        if anchor is None:
            _fail("Legacy execution contract must be derived inside explicit NAS scope")
        rules["pure_replay_cache"] = {
            "actual_resolved_anchor": str(anchor),
            "identity_key": "unchanged original replay_identity",
            "audit_every_hit": True,
            "anchor_change_requires_new_execution_baseline": True,
        }
    # Refuse non-JSON values instead of silently dropping financial settings.
    json.dumps(rules, allow_nan=False, sort_keys=True)
    return rules


_NATIVE_IO = ContextVar("native_pool_job_io", default=None)


@contextmanager
def native_worker_io_scope(job):
    """Enter BEFORE the real prepare; retain NAS binding through targets/replay."""
    if job["request"]["mandate"].get("purpose") != "research":
        yield
        return
    if _NATIVE_IO.get() is not None:
        _fail("nested production I/O scope")
    state = {"request": job["request"], "saved": [], "owners": set()}
    token = _NATIVE_IO.set(state)
    try:
        yield
    finally:
        for globals_, old in reversed(state["saved"]):
            globals_["CACHE"] = old
        _NATIVE_IO.reset(token)


def bind_native_prepare_module(module, provider, request):
    """Called after exact module load, BEFORE invoking original prepare.

    This does not import another economic model or construct an adapter.
    Current reviewed Legacy entry modules import their original class at module
    scope; frozen dependencies are also mounted before this hook. Unknown/lazy
    declared Legacy owners cannot pass merely on a path string.
    """
    if request.get("mandate", {}).get("purpose") != "research":
        return
    registry = _registry()
    profile = next(p for p in registry["profiles"] if p["model"] == "LegacyTrend")
    expected_sha = profile["class_anchors"][0]["source_ref"]["sha256"]
    modules = [module]
    modules.extend(sys.modules[n] for n in provider.get("dependency_modules", {}) if n in sys.modules)
    owners = {}
    for loaded in modules:
        for value in tuple(vars(loaded).values()):
            if not isinstance(value, type):
                continue
            for cls in value.__mro__:
                if cls.__name__ != "LegacyPeriodTrendV3":
                    continue
                replay = cls.__dict__.get("replay")
                code = getattr(replay, "__code__", None)
                if code is None or _sha(code.co_filename) != expected_sha:
                    _fail("unreviewed actual Legacy replay/cache owner")
                globals_ = replay.__globals__
                if "CACHE" not in globals_:
                    _fail("reviewed Legacy cache owner lost its CACHE")
                owners[id(globals_)] = globals_
    refs = [provider["entrypoint"], *provider.get("dependencies", []), *provider.get("dependency_modules", {}).values()]
    declares_legacy = any(r["sha256"] == expected_sha for r in refs)
    if declares_legacy and not owners:
        _fail("declared Legacy cache was not mounted before original prepare")
    if not owners:
        return
    state = _NATIVE_IO.get()
    if state is None:
        # Parent prepare/base_targets/preflight never touches the original Pure CACHE.
        # Keep the verified owner intact; replay remains worker-only and scoped.
        return
    io = state["request"].get("native_execution_io")
    if not isinstance(io, dict) or set(io) != {"legacy_replay_cache_root"}:
        _fail("Legacy research requires explicit job-authorized NAS replay cache before prepare")
    path = resolved_nas_unc(io["legacy_replay_cache_root"])
    if path is None:
        _fail("Legacy cache must physically resolve to NAS; no D fallback")
    for owner_id, globals_ in owners.items():
        if owner_id not in state["owners"]:
            state["saved"].append((globals_, globals_["CACHE"]))
            state["owners"].add(owner_id)
        globals_["CACHE"] = path
@contextmanager
def native_preparation_io_scope(request):
    """Explicit parent/nonworker prepare/preflight scope, never funding authority.

    Keep this open through provider_call/prepare and every selected targets +
    preflight call. Returned native adapters retain their original identity;
    future replay must independently enter the worker's authorized job scope.
    A missing or D cache path is rejected by the exact Legacy-module hook
    before original prepare is invoked, not after an I/O-producing operation.
    """
    with native_worker_io_scope({"request": request}):
        yield
