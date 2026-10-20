"""UNEXECUTED post-AB INSTALLED-MAIN native projection driver v2. No replay.

Uses actual original classes taken from original constructor/prepare paths,
never an engineering bundle as the model. StockPeriod remains Source STOP.
"""
import argparse
from contextlib import redirect_stdout, redirect_stderr
from copy import copy, deepcopy
from datetime import datetime, timezone
import hashlib
import importlib.util
from importlib.machinery import SourceFileLoader
import json
from pathlib import Path
import sys
import time
import traceback

PLAN_REF = {"path": r"\\fnos\backtesting_archive\quant_research\maintenance\native-provider-benchmark-preparation-20261020\actual-native-eight-projection-driver-NAS-DRAFT-v1\plan.json", "sha256": "aa653c7a33882f81374ef1ad8194278d366b4102d8eee860a8abee70d29b7048", "bytes": 5547}
INSTALLED_KEYS = {"native", "registry", "execution", "pool", "helper", "stock_entry", "stock_test", "stock_template"}


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def checked(ref):
    path = Path(ref["path"])
    if sha(path) != ref["sha256"] or ("bytes" in ref and path.stat().st_size != ref["bytes"]):
        raise ValueError("pinned source/input drift: " + str(path))
    return path


def read(ref):
    return json.loads(checked(ref).read_bytes())


def ref(path):
    path = Path(path).absolute()
    return {"path": str(path), "sha256": sha(path), "bytes": path.stat().st_size}


def load(path, name):
    if name == "quant_research" or name.startswith("quant_research."):
        raise ValueError("runtime modules must use normal installed Main import, never load/overlay")
    spec = importlib.util.spec_from_file_location(name, path, loader=SourceFileLoader(name, str(path)))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    exec(compile(Path(path).read_bytes(), str(path), "exec"), module.__dict__)
    return module


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-nas", required=True)
    parser.add_argument("--installed-runtime-manifest", required=True, help="Root-generated8 strict source refs AFTER installation; no NAS runtime substitution")
    args = parser.parse_args()
    output = Path(args.out_nas)
    if not str(output).startswith("\\\\"):
        raise ValueError("new output root must be NAS; no D fallback")
    output.mkdir(parents=True, exist_ok=False)
    started_UTC = datetime.now(timezone.utc).isoformat()
    started, CPU = time.perf_counter(), time.process_time()
    status = "failed_before_cases"
    rows = []
    with (output / "complete-stdout.log").open("x", encoding="utf-8") as stdout, (output / "complete-stderr.log").open("x", encoding="utf-8") as stderr:
      with redirect_stdout(stdout), redirect_stderr(stderr):
       try:
        # The original immutable plan supplies DATA references only. Its old
        # candidate code refs cannot be imported or overlaid by this driver.
        plan = read(PLAN_REF)
        workspace = Path(plan["workspace"]).resolve(strict=True)
        manifest_path = Path(args.installed_runtime_manifest)
        if manifest_path.stat().st_size > 65536:
            raise ValueError("installed runtime manifest must be a small JSON, not a session/body")
        manifest_ref = ref(manifest_path)
        installed = read(manifest_ref)
        if set(installed) != INSTALLED_KEYS:
            raise ValueError("installed manifest must contain exactly8 source refs")
        for key, reference in installed.items():
            if not isinstance(reference, dict) or set(reference) != {"path", "sha256", "bytes"}:
                raise ValueError("strict installed path/sha256/bytes required: " + key)
            if (not isinstance(reference["path"], str) or type(reference["bytes"]) is not int or reference["bytes"] < 0 or
                    not isinstance(reference["sha256"], str) or len(reference["sha256"]) != 64 or
                    any(c not in "0123456789abcdef" for c in reference["sha256"])):
                raise ValueError("noncanonical installed source reference: " + key)
            path = Path(reference["path"])
            if not path.is_absolute() or not path.is_relative_to(workspace):
                raise ValueError("installed source must be declared inside workspace: " + key)
            actual = checked(reference).resolve(strict=True)
            if not actual.is_relative_to(workspace):
                raise ValueError("installed source resolves outside workspace/NAS substitute: " + key)
        sys.path[:0] = [str(workspace / "src"), str(workspace / "tools")]
        import importlib
        native = importlib.import_module("quant_research.continuity.native_execution_rules")
        execution = importlib.import_module("quant_research.continuity.execution")
        pool = importlib.import_module("quant_research.continuity.provider_pool")
        installed_modules = {"native": native, "execution": execution, "pool": pool}

        def assert_installed_runtime():
            for key, module in installed_modules.items():
                expected = checked(installed[key]).resolve(strict=True)
                if (Path(module.__file__).resolve(strict=True) != expected or
                        Path(module.__spec__.origin).resolve(strict=True) != expected or
                        sys.modules.get(module.__name__) is not module or
                        importlib.import_module(module.__name__) is not module):
                    raise ValueError("actual normal-import Main module differs: " + key)
            registry_path = Path(native.__file__).resolve().with_name("native_execution_rule_profiles.json")
            if registry_path != checked(installed["registry"]).resolve(strict=True):
                raise ValueError("native actual adjacent Main registry differs")
            # Also execute the original pinned-registry SHA check; no monkeypatch.
            native._registry()

        assert_installed_runtime()
        helper = load(checked(installed["helper"]), "_installed_native_provider_checks_" + installed["helper"]["sha256"])
        if (Path(helper.__file__).resolve(strict=True) != checked(installed["helper"]).resolve(strict=True) or
                helper.native is not native or helper.prepare is not execution.prepare or
                helper.provider_call is not execution.provider_call or
                helper.derive_execution_contract is not pool.derive_execution_contract):
            raise ValueError("installed helper is bound to a candidate/foreign runtime")
        # Old v3 Root-envelope helper must be removed from the installed helper.
        # The installed v4 stock_test below owns the3 actual original-ref checks.
        if hasattr(helper, "check_stock67_missing_ref_STOP"):
            raise ValueError("obsolete v3 Stock envelope helper remains installed; install supplied removal delta")
        from quant_research.adapters.storage import json_value
        from quant_research.core.experiment import canonical_hash
        from quant_research.continuity.contracts import runtime_identity
        from quant_research.continuity.provider_pool import _engineering_offline, derive_execution_contract
        from quant_research.runner import computation_identity
        from quant_research.continuity.execution import provider_call

        def save(name, value):
            path = output / name
            if path.exists():
                raise FileExistsError(path)
            with path.open("x", encoding="utf-8", newline="\n") as stream:
                json.dump(json_value(value), stream, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
            return ref(path)

        def job_for(provider, request, scenarios):
            return {"provider": provider, "request": request, "scenarios": scenarios}

        def projection(model, prepared, provider, request, scenarios, label):
            assert_installed_runtime()
            # Some old engineering preparation adds only execution_rules to the
            # real native object. Strip that non-NI field on a shallow TEST copy,
            # never source/session/method/NI; verify NI against the real object.
            original = prepared["adapter"]
            adapter = copy(original)
            adapter.__dict__.pop("execution_rules", None)
            p = {**prepared, "adapter": adapter}
            assert native._profile(adapter, native._registry())["model"] == model
            adapter.preflight(p["targets"], p["details"])
            sources = json_value(deepcopy(adapter.sources))
            session = deepcopy(helper._identity(p, scenarios[0], computation_identity(adapter)).get("execution_session"))
            methods = {k: getattr(adapter, k).__func__ for k in ("preflight", "replay", "audit")}
            computation = computation_identity(adapter)
            before = [helper._identity(p, s, computation) for s in scenarios]
            actual_original = {**prepared, "adapter": original}
            assert [helper._identity(actual_original, s, computation) for s in scenarios] == before
            job = job_for(provider, request, scenarios)
            rules = native.native_execution_rules(p, job)
            assert json.loads(json.dumps(rules, allow_nan=False)) == rules
            after = [helper._identity(p, s, computation) for s in scenarios]
            assert before == after
            added = copy(adapter)
            added.execution_rules = rules
            assert [helper._identity({**p, "adapter": added}, s, computation) for s in scenarios] == before
            assert json_value(adapter.sources) == sources
            assert helper._identity(p, scenarios[0], computation).get("execution_session") == session
            assert all(getattr(adapter, k).__func__ is value for k, value in methods.items())
            assert type(adapter) is type(original)
            contract = derive_execution_contract(p, job, ["execution_rules"])
            assert contract["rule_values"]["execution_rules"] == rules
            added.execution_rules = {"schema": "explicit_existing_manual_rules_test", "value": 1}
            assert derive_execution_contract({**p, "adapter": added}, job, ["execution_rules"])["rule_values"]["execution_rules"] == added.execution_rules
            Unknown = type("UnreviewedMetadataOnlySubclass", (type(adapter),), {})
            unknown = object.__new__(Unknown)
            unknown.__dict__.update(adapter.__dict__)
            unknown_STOP = helper._reject(lambda: native._profile(unknown, native._registry()))
            registry = deepcopy(native._registry())
            for profile in registry["profiles"]:
                for anchor in profile["class_anchors"]:
                    anchor["source_ref"]["sha256"] = "0" * 64
            drift_STOP = helper._reject(lambda: native._profile(adapter, registry))
            policy_STOP = helper._reject(lambda: native._policy({"unclassified_fee_rule": .1}))
            return {"model": model, "label": label, "actual_class": type(original).__name__, "status": "passed_actual_native_projection_only",
                "full_NI": before, "full_NI_hashes": [canonical_hash(v) for v in before], "rules": rules, "contract": contract,
                "original_class_sources_session_methods_and_NI_unchanged": True, "unknown_class_STOP": unknown_STOP,
                "source_hash_drift_STOP": drift_STOP, "unknown_policy_STOP": policy_STOP, "replay_calls": 0}

        def run(label, function):
            began, cpu = time.perf_counter(), time.process_time()
            try:
                result = function()
                result_ref = save(label + ".json", result)
                row = {"label": label, "status": result.get("status", "finished_bounded_check"), "result_ref": result_ref}
            except Exception as error:
                # Original SOURCE/transport STOP is retained separately; this
                # never turns absence into a positive model or failed funds.
                row = {"label": label, "status": "STOP_requires_inspection_not_positive", "error_type": type(error).__name__,
                       "error": str(error), "traceback": traceback.format_exc()}
                save(label + "-STOP.json", row)
            row.update(wall_seconds=time.perf_counter() - began, CPU_seconds=time.process_time() - cpu, human_seconds=None)
            rows.append(row)
            print(json.dumps(row, sort_keys=True), flush=True)
            return row

        def req(case):
            cohort = case.get("cohort") if isinstance(case.get("cohort"), dict) else {}
            frozen = case.get("native_request", {})
            window = case.get("window") or frozen.get("window") or cohort.get("window")
            if window is None and {"start_date", "end_date"} <= set(cohort):
                window = {"start": cohort["start_date"], "end": cohort["end_date"]}
            if window is None:
                raise ValueError("original full window unavailable; no crop/default")
            capital = case.get("capital", case.get("initial_cash", frozen.get("execution", {}).get("initial_cash")))
            if capital is None:
                raise ValueError("original capital missing; no default")
            return {"lane": case["lane"], "window": window, "execution": {"initial_cash": capital},
                    "constraints": {"max_gross": 1.}, "mandate": {"purpose": "engineering_fixture"}, "workspace": str(workspace)}

        def raw_bridge(manifest_ref, case_id, original=False):
            manifest = read(manifest_ref)
            module = load(checked(manifest["bridge_ref"]), "_native_projection_frozen_bridge_" + manifest["bridge_ref"]["sha256"])
            case = next(c for c in manifest["cases"] if c["case_id"] == case_id)
            request = req(case)
            config = {"case_id": case_id, "inputs_manifest_ref": manifest_ref}
            if original:
                config["return_original_adapter"] = True
            request["config"] = config
            result = module.prepare(request)
            request["execution"]["initial_cash"] = result["adapter"].initial_cash
            return result, case, manifest, request

        with _engineering_offline():
            six = read(plan["six_manifest_ref"])
            period = read(plan["period_manifest_ref"])
            historical_manifest = read(plan["historical_manifest_ref"])
            period_bridge = load(checked(period["bridge_ref"]), "_native_projection_original_period_factories")
            scenarios3 = [{"name": n, "cost": c, "delay": d, "withdrawal": False} for n, c, d in (("normal", 1., 1), ("cost", 2., 1), ("delay", 1., 2))]

            # Original Common30a and FIRE source51 calls return their ACTUAL
            # native adapters, never the namespace bundle. Existing authority
            # fields are read verbatim by the frozen bridge; none is filled here.
            for model, prefix in (("StockCommon15", "stock-common19-EMN54-01-cash2020-candidate"), ("PeriodFIRE", "fire-source51-")):
              def check_six(model=model, prefix=prefix):
                case = next(c for c in six["cases"] if c["case_id"].startswith(prefix))
                raw, _, _, request = raw_bridge(plan["six_manifest_ref"], case["case_id"], True)
                assert raw["adapter"] is raw["original_adapter"]
                scenarios = []
                for j in raw["jobs"]:
                    settings = {"name": j["name"], "cost": j["cost"], "delay": j["delay"], "withdrawal": j["withdrawal"]}
                    if not any((s["cost"], s["delay"], s["withdrawal"]) == (settings["cost"], settings["delay"], settings["withdrawal"]) for s in scenarios):
                        scenarios.append(settings)
                checked_roles, seen = [], set()
                for j in raw["jobs"]:
                    if j["role"] in seen:
                        continue
                    seen.add(j["role"])
                    p = {**raw, "targets": j["targets"], "details": j["details"]}
                    checked_roles.append(projection(model, p, case["native_provider"], request, scenarios, j["role"]))
                return {"status": "passed_actual_native_projection_only", "model": model, "roles": checked_roles, "not_source_admission": True}
              run(model, check_six)

            # PeriodAER: exact original frozen factory and original selected
            # frames, including the separately prepared actual Base mode.
            def aer():
                c = next(c for c in period["cases"] if c["model"] == "PeriodAER")
                for r in c["input_refs"]:
                    checked(r)
                factory = period_bridge._import_factory(c["model"], c["factory_refs"])
                a = factory.PeriodAER({"catalog_ref": c["original_catalog_ref"]}, c["window"], item_id=c["item_id"], cohort=c["cohort"])
                provider = {"entrypoint": c["factory_refs"]["aer_period_provider.py"], "function": "prepare", "dependencies": []}
                scenarios = [{"name": n, "cost": cost, "delay": d, "withdrawal": False} for n, cost, d in (("normal", 1., 1), ("cost", 4., 1), ("delay", 1., 2))]
                results, seen = [], set()
                for j in c["role_jobs"]:
                    direction = j["direction"]
                    if direction in seen:
                        continue
                    seen.add(direction)
                    targets, details = a.base_targets() if direction is None else a.targets(c["item_id"], direction)
                    p = {"adapter": a, "targets": targets, "details": details, "sessions": a.evaluation_sessions}
                    results.append(projection("PeriodAER", p, provider, req(c), scenarios, str(direction)))
                return {"status": "passed_actual_native_projection_only", "model": "PeriodAER", "selected_original_roles": results}
            run("PeriodAER", aer)

            # Legacy: use actual factory BEFORE its original prepare/targets;
            # no engineering sources['offline_legacy_cache_binding'] injection.
            def legacy():
                c = next(c for c in period["cases"] if c["model"] == "LegacyPeriodTrendV3" and c["cache_scope"] == "warm_shared")
                for r in c["input_refs"]:
                    checked(r)
                factory = period_bridge._import_factory(c["model"], c["factory_refs"])
                provider = {"entrypoint": c["factory_refs"]["legacy_trend_period_provider_v3.py"], "function": "prepare", "dependencies": []}
                # This is only the candidate's explicit I/O-scope selector;
                # never passed as a new Root/source/financial authorization.
                io_request = {"mandate": {"purpose": "research"}, "native_execution_io": {"legacy_replay_cache_root": c["nas_legacy_cache_root"]}}
                projections = []
                def original_prepare_callback(unused):
                    a = factory.LegacyPeriodTrendV3({"catalog_ref": c["original_catalog_ref"]}, c["window"], item_id=c["item_id"], cohort=c["cohort"])
                    first, seen = None, set()
                    for j in c["role_jobs"]:
                        direction = j["direction"]
                        if direction in seen:
                            continue
                        seen.add(direction)
                        targets, details = a.base_targets() if direction is None else a.targets(c["item_id"], direction)
                        p = {"adapter": a, "targets": targets, "details": details, "sessions": a.evaluation_sessions}
                        projections.append(projection("LegacyTrend", p, provider, io_request, scenarios3, str(direction)))
                        first = first or p
                    return first
                early = helper.check_legacy_before_prepare(factory, provider, io_request, original_prepare_callback, c["nas_legacy_cache_root"])
                actual = early.pop("actual_prepared")
                anchor = helper.check_legacy_anchor_is_execution_contract(actual, job_for(provider, io_request, scenarios3), factory, provider,
                    io_request, c["nas_legacy_cache_root"], str(output / "different-anchor-contract-only-not-created"))
                return {"status": "passed_actual_native_projection_only", "model": "LegacyTrend", "roles": projections,
                        "parent_early_NAS_bind_and_finally_restore": early, "anchor_changes_contract_not_NI": anchor}
            run("LegacyTrend", legacy)

            # Real HistoricalPublicAccount/PeriodTrend objects from the frozen
            # full2025 original constructors used in the existing case13. Only
            # their original per-role objects enter projection, not the bundle.
            historical_raw = None
            def historical():
                nonlocal historical_raw
                case = historical_manifest["cases"][0]
                historical_raw, _, _, request = raw_bridge(plan["historical_manifest_ref"], case["case_id"])
                roles = [r for r in historical_raw["original_roles"] if type(r["adapter"]).__name__ == "HistoricalPublicAccount"]
                assert roles and all(type(r["adapter"].inner).__name__ == "HistoricalWeightAccount" for r in roles)
                provider = {"entrypoint": case["shim_ref"], "function": "prepare", "dependencies": []}
                results = [projection("HistoricalRecent54", {**r, "sessions": r["adapter"].sessions}, provider, request, scenarios3, r["role"]) for r in roles]
                return {"status": "passed_actual_native_projection_only", "model": "HistoricalRecent54", "roles": results,
                        "research_Pure_auth_not_fabricated": True}
            run("HistoricalRecent54", historical)

            def period_trend():
                if historical_raw is None:
                    raise ValueError("actual original Historical prepare stopped; no synthetic substitute Base")
                r = next(r for r in historical_raw["original_roles"] if type(r["adapter"]).__name__ == "PeriodTrend")
                c = historical_manifest["cases"][0]
                provider = {"entrypoint": c["base_code_ref"], "function": "prepare", "dependencies": []}
                return projection("PeriodTrend", {**r, "sessions": r["adapter"].sessions}, provider, req(c), scenarios3, "actual_saved_true_Base")
            run("PeriodTrend", period_trend)

            def trend_account():
                if historical_raw is None:
                    raise ValueError("actual original Base metadata unavailable; no replacement request")
                base = next(r["adapter"] for r in historical_raw["original_roles"] if type(r["adapter"]).__name__ == "PeriodTrend")
                c = historical_manifest["cases"][0]
                module = load(checked(c["base_bridge_ref"]), "_native_projection_original_TrendAccount")
                # Original documented TrendAccount.prepare native contract:
                # same admitted gate/code/full window/assets, and exact original
                # Base8 records from the actual period. No invented targets.
                request = deepcopy(base.request)
                request["config"] = {**request["config"], "mode": "native", "base_accounts": base.period["base_accounts"]}
                p = module.prepare(request)
                assert type(p["adapter"]).__name__ == "TrendAccount"
                provider = {"entrypoint": c["base_bridge_ref"], "function": "prepare", "dependencies": []}
                return projection("TrendAccount", p, provider, request, scenarios3, "original_native_Base_prepare_same_gate_and_saved8")
            run("TrendAccount", trend_account)

            def stock_period_negative():
                v4entry = load(checked(installed["stock_entry"]), "_native_projection_Stock36_v4")
                v4test = load(checked(installed["stock_test"]), "_native_projection_Stock36_v4_missing_refs")
                template = read(installed["stock_template"])
                expected_null_keys = ("actual_Source_ref", "actual_Pure_result_ref", "actual_true_Base_ref")
                assert all(template["config"][key] is None for key in expected_null_keys)
                assert "Root_Source_Pure_adoption_ref" not in template["config"]
                missing = v4test.check_missing_original_refs_STOP(v4entry, template)
                scope = read(plan["stock67_scope_ref"])
                module = load(checked(scope["original_period_module_ref"]), "_native_projection_original_Source67_PeriodEMN")
                config = read(scope["original_config_ref"])
                # Original four full-window saved source-gap representatives;
                # a missing transport file is a separate STOP, not passed source.
                negative_plan = read(plan["stock_negative_plan_ref"])
                actual = helper.check_four_original_stock67_source_stops(module, config, negative_plan, output / "StockPeriod-four-source-negatives")
                return {"status": "passed_original_missing_refs_and_source_negative_only", "model": "StockPeriod",
                        "v4_missing_refs": missing, "four_original_source_negatives": actual,
                        "positive_native_NI_projection": False, "complete36_source_acceptance": False}
            run("StockPeriod", stock_period_negative)

        assert_installed_runtime()
        positive = [r for r in rows if r["status"] == "passed_actual_native_projection_only"]
        stopped = [r for r in rows if r["status"] == "STOP_requires_inspection_not_positive"]
        negative = [r for r in rows if r["status"] == "passed_original_missing_refs_and_source_negative_only"]
        status = "finished_prepare_projection_only" if not stopped else "finished_with_retained_STOP_not_all_models_positive"
        save("result.json", {"status": status, "rows": rows, "actual_positive_models": len(positive),
            "installed_runtime_manifest_ref": manifest_ref, "installed_runtime_refs": installed, "normal_Main_import_verified": True,
            "NAS_candidate_module_overlay": False, "immutable_data_plan_ref": PLAN_REF,
            "expected_StockPeriod_negative_models": len(negative), "retained_STOP_models": len(stopped),
            "eight_positive_models_claimed": False, "Source_Root_authority_fields_filled": False,
            "original_financial_replay_methods_unchanged": True, "replay_calls": 0, "Source_Pure_M_N_PUBLIC_calls": 0,
            "scope": "actual original object prepare/preflight/fullNI/rule projection only, no financial or Source acceptance"})
       except BaseException:
        traceback.print_exc()
        raise
       finally:
        with (output / "inner-clock.json").open("x", encoding="utf-8") as stream:
            json.dump({"started_UTC": started_UTC, "finished_UTC": datetime.now(timezone.utc).isoformat(),
                "wall_seconds": time.perf_counter() - started, "CPU_seconds": time.process_time() - CPU, "human_seconds": None,
                "status": status, "scope": "installed-Main driver incl normal imports/prepare/metadata checks; no NAS runtime overlay; excludes interpreter startup; no speedup claim",
                "replay_calls": 0}, stream, indent=2)
    return 0 if status == "finished_prepare_projection_only" else 1


if __name__ == "__main__":
    raise SystemExit(main())