"""Fixture-only contract checks; these tests never import or run a provider."""

from concurrent.futures import Future, ProcessPoolExecutor
import hashlib
import json
import multiprocessing
from pathlib import Path

import pytest

from quant_research.continuity import provider_pool as pool
from quant_research.continuity import execution
from quant_research.core.experiment import canonical_hash


def saved(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")
    raw = path.read_bytes()
    return {"path": str(path), "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}


def fixture_provider_call(provider, workspace):
    try:
        return {"status": "passed", "marker": execution.provider_call(provider, {}, workspace)}
    except BaseException as exc:
        return {"status": "blocked", "error_type": type(exc).__name__, "message": str(exc)}


class FixtureAdapter:
    lane = "adaptive_etf_rotation"
    initial_cash = 50000.
    is_fire = False
    mode = "native"
    account_jobs = [("candidate", "candidate", 1., 1, False)]
    session = {"clock": "first_print"}
    execution_rules = {"cash_policy": "original_notional", "cost_policy": "original_fills"}

    def replay(self, *_args, **_kwargs):
        return None

    def audit(self, *_args, **_kwargs):
        return None

    def preflight(self, *_args, **_kwargs):
        return None


def fixture_job(tmp_path, name="cell1"):
    source = saved(tmp_path / "input.json", {"frozen": 1})
    provider = {"entrypoint": source, "function": "prepare", "config": {}, "dependencies": []}
    request = {"lane": "adaptive_etf_rotation", "mandate": {"purpose": "engineering_fixture"},
               "runtime": {"fixture": "runtime"}, "environment": {"fixture": "environment"},
               "data_refs": [source]}
    scenario = {"name": "normal", "cost": 1.0, "delay": 1, "withdrawal": False,
                "expected_identity": {"complete": "frozen"}}
    job = {"schema": "provider_pool_job_v1", "job_id": name, "cell_id": name,
           "model_key": "etf_fixture", "lane": "adaptive_etf_rotation", "provider": provider,
           "provider_sha256": canonical_hash(provider), "request": request, "selection": None,
           "scenarios": [scenario], "computation_mode": "continuity", "input_refs": [source]}
    job["financial_contract_sha256"] = canonical_hash(pool._contract(job))
    core = {"schema": "provider_pool_execution_v2", "purpose": "engineering_fixture",
            "runtime": request["runtime"], "environment": request["environment"],
            "max_workers": 2,
            "approved_models": {"etf_fixture": {"lane": "adaptive_etf_rotation",
                "execution_contract": pool.derive_execution_contract(
                    {"adapter": FixtureAdapter(), "sessions": [1, 2]}, job,
                    ["execution_rules"])}}}
    authorization = {"provider_sha256": [job["provider_sha256"]],
                     "financial_contract_sha256": [job["financial_contract_sha256"]]}
    envelope = {"schema": "provider_pool_profile_v2", "execution_ref": None,
                "gate_root": str(tmp_path / "gate"), "output_root": str(tmp_path / "outputs"),
                "parent_writer_authority_ref": None,
                "groups": {"etf_fixture": {"lane": "adaptive_etf_rotation",
                                          "comparable_key": "fixture-compute", "stage": "compute",
                                          "acceptance_ref": None, "baseline_ref": None}},
                "authorizations": {"etf_fixture": authorization}}
    return job, core, envelope


def test_exact_financial_contract_and_every_input_byte_are_required(tmp_path):
    job, core, envelope = fixture_job(tmp_path)
    authorization = envelope["authorizations"][job["model_key"]]
    pool._validate_job(job, core, authorization, rehash_inputs=True)
    changed = json.loads(json.dumps(job))
    changed["scenarios"][0]["cost"] = 2.0
    with pytest.raises(ValueError, match="financial contract"):
        pool._validate_job(changed, core, authorization, rehash_inputs=False)
    Path(job["input_refs"][0]["path"]).write_text('{"frozen": 2}', encoding="utf-8")
    with pytest.raises(ValueError, match="bytes changed"):
        pool._validate_job(job, core, authorization, rehash_inputs=True)


def test_graph_membership_accepts_windows_slash_spelling_without_changing_ref(tmp_path):
    job, core, envelope = fixture_job(tmp_path)
    original = job["provider"]["entrypoint"]["path"]
    job["provider"]["entrypoint"] = dict(job["provider"]["entrypoint"])
    job["provider"]["entrypoint"]["path"] = Path(original).as_posix()
    job["provider_sha256"] = canonical_hash(job["provider"])
    job["financial_contract_sha256"] = canonical_hash(pool._contract(job))
    envelope["authorizations"][job["model_key"]]["provider_sha256"] = [job["provider_sha256"]]
    envelope["authorizations"][job["model_key"]]["financial_contract_sha256"] = [
        job["financial_contract_sha256"]]
    pool._validate_job(job, core, envelope["authorizations"][job["model_key"]],
                       rehash_inputs=True)
    assert job["input_refs"][0]["path"] == original


def test_single_job_tamper_stops_before_prepare_or_account(tmp_path, monkeypatch):
    job, core, envelope = fixture_job(tmp_path)
    output = Path(envelope["output_root"])
    output.mkdir()
    job_ref = saved(tmp_path / "job.json", job)
    envelope["execution_ref"] = saved(tmp_path / "core.json", core)
    envelope["groups"][job["model_key"]]["acceptance_ref"] = saved(
        tmp_path / "acceptance.json", {"fixture": True})
    profile_ref = saved(tmp_path / "profile.json", envelope)
    Path(job["input_refs"][0]["path"]).write_text('{"frozen": 2}', encoding="utf-8")
    entered = []
    monkeypatch.setattr(execution, "prepare", lambda *_args: entered.append("prepare"))
    result = pool._execute_job(job_ref, profile_ref, str(tmp_path))
    assert result["status"] == "failed" and result["error"]["type"] == "ValueError"
    assert not entered and not (output / job["job_id"] / "accounts").exists()
    assert "saved input bytes changed" in Path(result["stderr_ref"]["path"]).read_text()


def test_fresh_uses_one_new_spawned_executor_per_job_persistent_reuses_one(tmp_path, monkeypatch):
    job, core, envelope = fixture_job(tmp_path)
    second = json.loads(json.dumps(job))
    second["job_id"] = second["cell_id"] = "cell2"
    refs = [saved(tmp_path / "job1.json", job), saved(tmp_path / "job2.json", second)]
    Path(envelope["output_root"]).mkdir()
    executors = []
    reservations = []

    class Executor:
        def __init__(self, **kwargs):
            executors.append(kwargs)

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def submit(self, fn, reference, execution_ref, workspace):
            future = Future()
            name = json.loads(Path(reference["path"]).read_text())["job_id"]
            root = Path(envelope["output_root"]) / name
            root.mkdir()
            result = saved(root / "result.json", {"status": "completed_compute_only"})
            future.set_result({"status": "completed", "result_ref": result})
            return future

    class Gate:
        def register(self, *_args, **_kwargs):
            return {"allowed": True}

        def check(self, *_args):
            return {"pilot_only": True}

        def reserve(self, lane, comparable_key, task_id, entry_version, *, cell_id, **_kwargs):
            reservations.append(dict(_kwargs))
            return {"lane": lane, "comparable_key": comparable_key, "task_id": task_id,
                    "cell_id": cell_id, "token": "fixture"}

        def observe(self, *_args, **_kwargs):
            return {"allowed": True}

    monkeypatch.setattr(pool, "ProcessPoolExecutor", Executor)
    monkeypatch.setattr(pool, "runtime_identity", lambda: core["runtime"])
    monkeypatch.setattr(pool, "environment_identity", lambda: core["environment"])

    def validation(outcome):
        proof = saved(tmp_path / (Path(outcome["result_ref"]["path"]).parent.name + "-proof.json"),
                      {"correctness": "passed"})
        return {"correctness_passed": True, "observation_complete": True,
                "validation_ref": proof}

    instance = pool.ProviderPool.__new__(pool.ProviderPool)
    instance.core = core
    envelope["execution_ref"] = saved(tmp_path / "core.json", core)
    instance.envelope = envelope
    instance.profile_ref = saved(tmp_path / "profile.json", envelope)
    instance.entry_version = instance.envelope["execution_ref"]["sha256"]
    instance.gate = Gate()
    instance.workspace = tmp_path
    instance.fresh = True
    result = instance.run(refs, validate=validation, pilot=False)
    assert result["submitted"] == 2 and len(executors) == 2
    assert all(item["max_workers"] == 1 for item in executors)

    for path in Path(envelope["output_root"]).iterdir():
        if path.is_file():
            continue
        for file in path.iterdir():
            file.unlink()
        path.rmdir()
    executors.clear()
    instance.fresh = False
    result = instance.run(refs, validate=validation, pilot=False)
    assert result["submitted"] == 2 and len(executors) == 1
    assert executors[0]["max_workers"] == 2

    for path in Path(envelope["output_root"]).iterdir():
        if path.is_file():
            continue
        for file in path.iterdir():
            file.unlink()
        path.rmdir()
    executors.clear()
    reservations.clear()
    result = instance.run(refs, validate=validation, pilot=True)
    assert result["submitted"] == 2 and len(executors) == 1
    assert executors[0]["max_workers"] == core["max_workers"]
    assert all(row["pilot"] is True and row["max_inflight"] == core["max_workers"]
               for row in reservations)


def test_fresh_pilot_arm_switches_remaining_jobs_after_fifth_baseline_sample(tmp_path, monkeypatch):
    first, core, envelope = fixture_job(tmp_path)
    core["max_workers"] = 1
    refs = []
    for index in range(8):
        job = json.loads(json.dumps(first))
        job["job_id"] = job["cell_id"] = f"cell{index + 1}"
        refs.append(saved(tmp_path / f"job{index + 1}.json", job))
    Path(envelope["output_root"]).mkdir()
    observed_pilot = []
    executors = []

    class Executor:
        def __init__(self, **kwargs):
            executors.append(kwargs)

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def submit(self, _fn, reference, _profile_ref, _workspace):
            future = Future()
            job = json.loads(Path(reference["path"]).read_text(encoding="utf-8"))
            root = Path(envelope["output_root"]) / job["job_id"]
            root.mkdir()
            result_ref = saved(root / "result.json", {"status": "completed_compute_only"})
            future.set_result({"status": "completed", "result_ref": result_ref})
            return future

    class Gate:
        successes = 0

        def register(self, *_args, **_kwargs):
            return {"allowed": True}

        def check(self, *_args):
            return {"pilot_only": self.successes < 5}

        def reserve(self, lane, comparable_key, task_id, _entry_version, *, cell_id,
                    pilot, max_inflight):
            observed_pilot.append(pilot)
            assert pilot is (self.successes < 5) and max_inflight == 1
            return {"lane": lane, "comparable_key": comparable_key, "task_id": task_id,
                    "cell_id": cell_id, "token": "fixture"}

        def observe(self, *_args, **_kwargs):
            self.successes += 1
            return {"allowed": True}

    monkeypatch.setattr(pool, "ProcessPoolExecutor", Executor)
    monkeypatch.setattr(pool, "runtime_identity", lambda: core["runtime"])
    monkeypatch.setattr(pool, "environment_identity", lambda: core["environment"])
    instance = pool.ProviderPool.__new__(pool.ProviderPool)
    envelope["execution_ref"] = saved(tmp_path / "core.json", core)
    instance.envelope = envelope
    instance.profile_ref = saved(tmp_path / "profile.json", envelope)
    instance.core = core
    instance.entry_version = envelope["execution_ref"]["sha256"]
    instance.gate = Gate()
    instance.workspace = tmp_path
    instance.fresh = True

    def validation(outcome):
        proof = saved(tmp_path / (Path(outcome["result_ref"]["path"]).parent.name + "-proof.json"),
                      {"correctness": "passed"})
        return {"correctness_passed": True, "observation_complete": True,
                "validation_ref": proof}

    result = instance.run(refs, validate=validation, pilot=True)
    assert result["submitted"] == result["requested"] == 8
    assert observed_pilot == [True] * 5 + [False] * 3
    assert len(executors) == 8 and all(item["max_workers"] == 1 for item in executors)


def test_spawn_child_scope_reuses_verified_module_across_separate_jobs(tmp_path, monkeypatch):
    source = tmp_path / "fixture_provider.py"
    source.write_text("import uuid\nMARKER = uuid.uuid4().hex\ndef prepare(request):\n    return MARKER\n",
                      encoding="utf-8")
    provider = {"entrypoint": {"path": str(source),
                                "sha256": hashlib.sha256(source.read_bytes()).hexdigest()},
                "function": "prepare", "config": {}, "dependencies": []}
    monkeypatch.setattr(pool.atexit, "register", lambda *_args: None)
    pool._worker_initialize()
    try:
        with execution.provider_scope():
            first_job_marker = execution.provider_call(provider, {}, tmp_path)
        with execution.provider_scope():
            second_job_marker = execution.provider_call(provider, {}, tmp_path)
        assert first_job_marker == second_job_marker
    finally:
        pool._WORKER_SCOPE.__exit__(None, None, None)
        pool._WORKER_SCOPE = None


def test_actual_spawn_child_reuses_module_but_reverifies_source_each_job(tmp_path):
    counter = tmp_path / "module-load-count.txt"
    source = tmp_path / "fixture_provider.py"
    source.write_text("from pathlib import Path\nCOUNT=Path(" + repr(str(counter)) + ")\n"
                      "n=int(COUNT.read_text()) if COUNT.exists() else 0\n"
                      "COUNT.write_text(str(n+1))\n"
                      "def prepare(request):\n    return n+1\n", encoding="utf-8")
    provider = {"entrypoint": {"path": str(source),
                                "sha256": hashlib.sha256(source.read_bytes()).hexdigest()},
                "function": "prepare", "config": {}, "dependencies": []}
    with ProcessPoolExecutor(max_workers=1, mp_context=multiprocessing.get_context("spawn"),
                             initializer=pool._worker_initialize) as executor:
        assert executor.submit(fixture_provider_call, provider, str(tmp_path)).result() == \
            {"status": "passed", "marker": 1}
        assert executor.submit(fixture_provider_call, provider, str(tmp_path)).result() == \
            {"status": "passed", "marker": 1}
        assert counter.read_text() == "1"
        source.write_text(source.read_text(encoding="utf-8") + "# tampered\n", encoding="utf-8")
        failed = executor.submit(fixture_provider_call, provider, str(tmp_path)).result()
        assert failed["status"] == "blocked" and "changed" in failed["message"]
        assert counter.read_text() == "1"


def test_parent_binding_requires_exact_one_model_comparison_and_profile(tmp_path):
    first, core, _envelope = fixture_job(tmp_path)
    second = json.loads(json.dumps(first))
    second["job_id"] = second["cell_id"] = "cell2"
    refs = [saved(tmp_path / "first-job.json", first), saved(tmp_path / "second-job.json", second)]
    profile_ref = saved(tmp_path / "profile.json", {"immutable": "profile"})
    jobs_ref = saved(tmp_path / "jobs.json", {"schema": "native_provider_execution_jobs_v1",
        "comparisons": {"comparison-1": {"model_key": "etf_fixture",
                                       "jobs": {"candidate": refs[0], "base": refs[1]}}}})
    group = {"lane": "adaptive_etf_rotation", "comparable_key": "etf-fixture",
             "stage": "compute", "acceptance_ref": None, "baseline_ref": None}
    delivery_acceptance = saved(tmp_path / "delivery-acceptance.json", {"stage": "research_delivery"})
    closure = {"lane": group["lane"], "model_key": "etf_fixture",
               "comparable_key": "etf-fixture-research-delivery", "entry_version": "a" * 64,
               "acceptance_ref": delivery_acceptance, "baseline_ref": None,
               "max_inflight": core["max_workers"],
               "output_root": r"\\fnos\backtesting_archive\quant_research\maintenance\native-provider-execution-20261020\fixture-delivery"}
    binding = {"schema": "native_provider_execution_binding_v1", "profile_ref": profile_ref,
               "jobs_ref": jobs_ref, "closure_group": closure, "pilot": False}
    assert pool._validate_binding(binding, profile_ref, refs, [first, second], False,
                                  core, {"etf_fixture": group}, "a" * 64) == "comparison-1"
    with pytest.raises(ValueError, match="jobs do not exactly match"):
        pool._validate_binding(binding, profile_ref, refs[:1], [first], False,
                               core, {"etf_fixture": group}, "a" * 64)
    changed = json.loads(json.dumps(binding))
    changed["closure_group"]["entry_version"] = "b" * 64
    with pytest.raises(ValueError, match="closure group"):
        pool._validate_binding(changed, profile_ref, refs, [first, second], False,
                               core, {"etf_fixture": group}, "a" * 64)
    same_compute_key = json.loads(json.dumps(binding))
    same_compute_key["closure_group"]["comparable_key"] = group["comparable_key"]
    with pytest.raises(ValueError, match="separate from compute groups"):
        pool._validate_binding(same_compute_key, profile_ref, refs, [first, second], False,
                               core, {"etf_fixture": group}, "a" * 64)
    mixed = json.loads(json.dumps(second))
    mixed["model_key"] = "other_fixture"
    with pytest.raises(ValueError, match="another declared compute model"):
        pool._validate_binding(binding, profile_ref, refs, [first, mixed], False,
                               core, {"etf_fixture": group}, "a" * 64)


def test_validator_exception_saves_typed_failure_before_gate_observation(tmp_path):
    job, core, envelope = fixture_job(tmp_path)
    root = Path(envelope["output_root"]) / job["job_id"]
    root.mkdir(parents=True)
    result_ref = saved(root / "result.json", {"status": "completed_compute_only"})
    observations = []

    class Gate:
        def observe(self, *_args, **kwargs):
            observations.append(kwargs)
            return {"allowed": False, "reason": "validation failed"}

    instance = pool.ProviderPool.__new__(pool.ProviderPool)
    instance.core = core
    instance.envelope = envelope
    instance.entry_version = "a" * 64
    instance.gate = Gate()

    def invalid(_outcome):
        raise RuntimeError("typed accounts differ at period 2024-06")

    recorded = instance._observe({"lane": job["lane"], "comparable_key": "fixture-compute",
                                  "task_id": job["job_id"], "cell_id": job["cell_id"],
                                  "token": "fixture"}, job,
                                 {"status": "completed", "result_ref": result_ref},
                                 pool.time.perf_counter(), invalid)
    assert recorded["status"] == "failed"
    failure_ref = recorded["validation_failure_ref"]
    assert failure_ref["sha256"] == hashlib.sha256(Path(failure_ref["path"]).read_bytes()).hexdigest()
    failure = json.loads(Path(failure_ref["path"]).read_text(encoding="utf-8"))
    assert failure["error_type"] == "RuntimeError"
    assert failure["error_message"] == "typed accounts differ at period 2024-06"
    assert "raise RuntimeError(\"typed accounts differ at period 2024-06\")" in failure["traceback"]
    assert observations[0]["failure_code"] == "validation_error_RuntimeError"
    assert json.loads(Path(observations[0]["evidence_ref"]["path"]).read_text(
        encoding="utf-8"))["validation_failure_ref"] == failure_ref


def test_research_profile_cannot_switch_to_fresh_workers(tmp_path):
    job, core, envelope = fixture_job(tmp_path)
    core["purpose"] = "research"
    envelope["parent_writer_authority_ref"] = saved(tmp_path / "parent-authority.json", {"fixture": True})
    core_ref = saved(tmp_path / "research-core.json", core)
    acceptance_ref = saved(tmp_path / "compute-acceptance.json", {"fixture": True})
    envelope["execution_ref"] = core_ref
    envelope["groups"][job["model_key"]]["acceptance_ref"] = acceptance_ref
    profile_ref = saved(tmp_path / "research-profile.json", envelope)
    with pytest.raises(ValueError, match="persistent spawned workers"):
        pool.ProviderPool(profile_ref, tmp_path, fresh=True, require_nas=False)
    assert not Path(envelope["output_root"]).exists()


def test_two_distinct_authorized_cells_share_one_stable_entry_version(tmp_path):
    first, core, envelope = fixture_job(tmp_path)
    core_ref = saved(tmp_path / "stable-core.json", core)
    envelope["execution_ref"] = core_ref
    envelope["groups"][first["model_key"]]["acceptance_ref"] = saved(
        tmp_path / "compute-acceptance.json", {"fixture": True})
    profile_one = saved(tmp_path / "profile-one.json", envelope)
    second = json.loads(json.dumps(first))
    second["job_id"] = second["cell_id"] = "cell2"
    other_input = saved(tmp_path / "other-input.json", {"frozen": 2})
    second["provider"]["config"] = {"cell_input_ref": other_input}
    second["request"]["data_refs"] = [other_input]
    second["request"]["window"] = {"start": "2025-01-02", "end": "2025-01-03"}
    second["scenarios"][0]["expected_identity"] = {"complete": "other frozen cell"}
    second["input_refs"] = [first["input_refs"][0], other_input]
    second["provider_sha256"] = canonical_hash(second["provider"])
    second["financial_contract_sha256"] = canonical_hash(pool._contract(second))
    updated = json.loads(json.dumps(envelope))
    updated["authorizations"][first["model_key"]]["provider_sha256"].append(
        second["provider_sha256"])
    updated["authorizations"][first["model_key"]]["financial_contract_sha256"].append(
        second["financial_contract_sha256"])
    profile_two = saved(tmp_path / "profile-two.json", updated)
    assert profile_one["sha256"] != profile_two["sha256"]
    assert updated["execution_ref"] == core_ref
    assert pool.ProviderPool(profile_one, tmp_path, require_nas=False).entry_version == \
           pool.ProviderPool(profile_two, tmp_path, require_nas=False).entry_version == core_ref["sha256"]
    for job in (first, second):
        pool._validate_job(job, core, updated["authorizations"][job["model_key"]],
                           rehash_inputs=True)
        pool._validate_execution_contract({"adapter": FixtureAdapter(), "sessions": [1, 2]},
                                          job, core["approved_models"][job["model_key"]]["execution_contract"])


def test_actual_engine_rules_workload_and_worker_bound_cannot_share_baseline(tmp_path):
    job, core, envelope = fixture_job(tmp_path)
    expected = core["approved_models"][job["model_key"]]["execution_contract"]

    class ChangedRules(FixtureAdapter):
        execution_rules = {"cash_policy": "different settlement", "cost_policy": "original_fills"}

    class ChangedEngine(FixtureAdapter):
        def replay(self, *_args, **_kwargs):
            return {"changed": True}

    for adapter, sessions in ((ChangedRules(), [1, 2]),
                              (ChangedEngine(), [1, 2]),
                              (FixtureAdapter(), [1, 2, 3])):
        with pytest.raises(ValueError, match="execution contract drifted"):
            pool._validate_execution_contract({"adapter": adapter, "sessions": sessions}, job, expected)
    class MissingRules(FixtureAdapter):
        execution_rules = None

    with pytest.raises(ValueError, match="nonempty actual execution_rules"):
        pool._validate_execution_contract({"adapter": MissingRules(), "sessions": [1, 2]},
                                          job, expected)
    changed = json.loads(json.dumps(core))
    changed["max_workers"] = 3
    assert canonical_hash(changed) != canonical_hash(core)
    envelope["execution_ref"] = saved(tmp_path / "pinned-core.json", core)
    envelope["groups"][job["model_key"]]["acceptance_ref"] = saved(
        tmp_path / "acceptance.json", {"fixture": True})
    profile = saved(tmp_path / "pinned-profile.json", envelope)
    Path(envelope["execution_ref"]["path"]).write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(ValueError, match="saved input bytes changed"):
        pool.ProviderPool(profile, tmp_path, require_nas=False)


def test_one_original_cohort_can_bind_two_explicit_same_lane_compute_models(tmp_path):
    """One delivery closure, exact v2 role map, separate compute baselines."""
    from copy import deepcopy

    candidate, core, _envelope = fixture_job(tmp_path)
    base = deepcopy(candidate)
    base['job_id'] = base['cell_id'] = 'actual-base'
    base['model_key'] = 'etf_base_fixture'
    candidate_ref = saved(tmp_path/'candidate.job.json', candidate)
    base_ref = saved(tmp_path/'base.job.json', base)
    refs = [candidate_ref, base_ref]
    profile_ref = saved(tmp_path/'profile.json', {'immutable': 'two approved engines'})
    acceptance = saved(tmp_path/'delivery-acceptance.json', {'stage': 'research_delivery'})
    core['approved_models']['etf_base_fixture'] = deepcopy(core['approved_models']['etf_fixture'])
    group_a = {'lane': 'adaptive_etf_rotation', 'comparable_key': 'candidate-compute',
               'stage': 'compute', 'acceptance_ref': None, 'baseline_ref': None}
    group_b = {'lane': 'adaptive_etf_rotation', 'comparable_key': 'base-compute',
               'stage': 'compute', 'acceptance_ref': None, 'baseline_ref': None}
    groups = {'etf_fixture': group_a, 'etf_base_fixture': group_b}
    closure = {'lane': 'adaptive_etf_rotation', 'model_key': 'etf_fixture',
               'comparable_key': 'original-cohort-delivery', 'entry_version': 'a'*64,
               'acceptance_ref': acceptance, 'baseline_ref': None, 'max_inflight': 2,
               'output_root': r'\\fnos\backtesting_archive\quant_research\maintenance\native-provider-execution-20261020\fixture-delivery'}
    comparison = {'model_key': 'etf_fixture',
                  'jobs': {'candidate': candidate_ref, 'base:candidate': base_ref},
                  'job_models': {'candidate': 'etf_fixture', 'base:candidate': 'etf_base_fixture'}}

    def validate_comparison(value, *, schema='native_provider_execution_jobs_v2',
                            selected=refs, loaded=None, compute_groups=groups):
        inventory = saved(tmp_path/f'inventory-{len(list(tmp_path.glob("inventory-*")))}.json',
                          {'schema': schema, 'comparisons': {'original': value}})
        binding = {'schema': 'native_provider_execution_binding_v1',
                   'profile_ref': profile_ref, 'jobs_ref': inventory,
                   'closure_group': closure, 'pilot': False}
        return pool._validate_binding(binding, profile_ref, selected,
            [candidate, base] if loaded is None else loaded, False, core,
            compute_groups, 'a'*64)

    assert validate_comparison(comparison) == 'original'
    old_single = {'model_key': 'etf_fixture', 'jobs': {'candidate': candidate_ref}}
    assert validate_comparison(old_single, schema='native_provider_execution_jobs_v1',
                               selected=[candidate_ref], loaded=[candidate]) == 'original'
    with pytest.raises(ValueError, match='another declared compute model'):
        validate_comparison({key: value for key, value in comparison.items() if key != 'job_models'},
                            schema='native_provider_execution_jobs_v1')

    bad = deepcopy(comparison); bad['job_models'].pop('base:candidate')
    with pytest.raises(ValueError, match='role-to-model'):
        validate_comparison(bad)
    bad = deepcopy(comparison); bad['job_models']['base:candidate'] = 'etf_fixture'
    with pytest.raises(ValueError, match='another declared compute model'):
        validate_comparison(bad)
    bad = deepcopy(comparison); bad['job_models']['base:candidate'] = 'unapproved_model'
    with pytest.raises(ValueError, match='unrelated compute models'):
        validate_comparison(bad)
    bad = deepcopy(comparison); bad['jobs']['base:candidate'] = candidate_ref
    with pytest.raises(ValueError, match='do not exactly match'):
        validate_comparison(bad)
    other_lane = deepcopy(groups)
    other_lane['etf_base_fixture'] = {**group_b, 'lane': 'equity_market_neutral'}
    with pytest.raises(ValueError, match='unrelated compute models'):
        validate_comparison(comparison, compute_groups=other_lane)

# Append to tests/test_provider_pool.py; reuse fixture_job/FixtureAdapter/saved.
# Offline sentinels only; no real provider or financial account.
@pytest.mark.parametrize("actual_value,signed_value", [(1.0, 1), (False, 0)])
def test_worker_typed_NI_mismatch_precedes_every_execute(
        tmp_path, monkeypatch, actual_value, signed_value):
    from copy import deepcopy
    job, core, envelope = fixture_job(tmp_path)
    actual = {"complete": "frozen", "typed": actual_value}
    assert actual == {"complete": "frozen", "typed": signed_value}
    assert canonical_hash(actual) != canonical_hash(
        {"complete": "frozen", "typed": signed_value})
    job["scenarios"] = [
        {"name": name, "cost": 1.0, "delay": 1, "withdrawal": False,
         "expected_identity": deepcopy(actual)}
        for name in ("normal", "cost", "delay")]
    job["scenarios"][-1]["expected_identity"]["typed"] = signed_value
    core["approved_models"][job["model_key"]]["execution_contract"] = pool.derive_execution_contract(
        {"adapter": FixtureAdapter(), "sessions": [1, 2]}, job, ["execution_rules"])
    job["financial_contract_sha256"] = canonical_hash(pool._contract(job))
    envelope["authorizations"][job["model_key"]]["financial_contract_sha256"] = [
        job["financial_contract_sha256"]]
    Path(envelope["output_root"]).mkdir()
    envelope["execution_ref"] = saved(tmp_path / "core.json", core)
    envelope["groups"][job["model_key"]]["acceptance_ref"] = saved(
        tmp_path / "acceptance.json", {"fixture": True})
    profile_ref = saved(tmp_path / "profile.json", envelope)
    job_ref = saved(tmp_path / "job.json", job)
    entered, identities = [], []
    monkeypatch.setattr(pool, "runtime_identity", lambda: core["runtime"])
    monkeypatch.setattr(pool, "environment_identity", lambda: core["environment"])
    monkeypatch.setattr(pool, "verify_provider", lambda *a: None)
    monkeypatch.setattr(execution, "prepare", lambda *a: {
        "adapter": FixtureAdapter(), "targets": object(), "details": {},
        "sessions": [1, 2]})
    def actual_identity(*a, **k):
        identities.append(True)
        return deepcopy(actual)
    monkeypatch.setattr(pool, "account_identity", actual_identity)
    def forbidden_execute(*a, **k):
        entered.append("execute")
        raise AssertionError("no account should execute")
    monkeypatch.setattr(pool, "execute_account", forbidden_execute)
    result = pool._execute_job(job_ref, profile_ref, str(tmp_path))
    assert result["status"] == "failed"
    assert result["error"]["type"] == "ValueError"
    assert "actual complete NI differs" in result["error"]["message"]
    assert len(identities) == 3 and entered == []
