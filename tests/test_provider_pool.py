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


def test_selected_native_candidate_recomputes_original_historical_check(monkeypatch):
    from quant_research.continuity import implementation

    class Adapter:
        keys = ["original_key"]
        target_directions = {"candidate": 1, "control": 0}

    adapter = Adapter()
    target = {"source": "actual_original_asset"}
    details = {"implementation": {"signal_start": "2024-03-28"}}
    sessions = ["2024-01-02", "2024-12-31"]
    constraints = {"max_gross": 1.0}
    admission = {"original": "frozen"}
    expected = {"implementation_check": {"source": "actual_original_asset"}}
    job = {"computation_mode": "native", "selection": {"key": "original_key", "direction": 1},
           "request": {"implementation_checks": True, "constraints": constraints,
                       "historical_admission": admission},
           "scenarios": [{"expected_identity": expected}]}
    calls = []

    def original_check(actual_adapter, actual_target, actual_details, actual_sessions,
                       actual_constraints, *, historical_admission, historical_inactive_rule):
        calls.append((actual_adapter, actual_target, actual_details, actual_sessions,
                      actual_constraints, historical_admission, historical_inactive_rule))
        return {"source": actual_target["source"]}

    monkeypatch.setattr(implementation, "prepare_check", original_check)
    actual = pool._selected_original_implementation_check(
        {"adapter": adapter, "sessions": sessions}, job, target, details)
    assert actual["_implementation_check"] == expected["implementation_check"]
    assert calls == [(adapter, target, details, sessions, constraints, admission, None)]


def test_selected_control_and_true_base_do_not_gain_candidate_check(monkeypatch):
    from quant_research.continuity import implementation

    class Adapter:
        keys = ["original_key"]
        target_directions = {"candidate": 1, "control": 0}

    def forbidden(*_args, **_kwargs):
        raise AssertionError("unselected control/Base must not call prepare_check")

    monkeypatch.setattr(implementation, "prepare_check", forbidden)
    prepared = {"adapter": Adapter(), "sessions": [1, 2]}
    for mode in ("native", "continuity"):
        job = {"computation_mode": mode,
               "selection": {"key": "original_key", "direction": 0 if mode == "native" else 1},
               "request": {"implementation_checks": True},
               "scenarios": [{"expected_identity": {"source": "frozen"}}]}
        details = {"implementation": {"signal_start": "2024-03-28"}}
        assert pool._selected_original_implementation_check(prepared, job, object(), details) is details
        assert "_implementation_check" not in details


def test_selected_candidate_never_copies_fake_expected_check_or_missing_field(monkeypatch):
    from quant_research.continuity import implementation

    class Adapter:
        keys = ["original_key"]
        target_directions = {"candidate": 1}

    monkeypatch.setattr(implementation, "prepare_check", lambda *_args, **_kwargs: {"source": "actual"})
    prepared = {"adapter": Adapter(), "sessions": [1, 2]}
    job = {"computation_mode": "native", "selection": {"key": "original_key", "direction": 1},
           "request": {"implementation_checks": True, "constraints": {}, "historical_admission": {}},
           "scenarios": [{"expected_identity": {"implementation_check": {"source": "fake"}}}]}
    details = {"implementation": {"signal_start": "2024-03-28"}}
    actual = pool._selected_original_implementation_check(prepared, job, object(), details)
    assert actual["_implementation_check"] == {"source": "actual"}
    assert actual["_implementation_check"] != job["scenarios"][0]["expected_identity"]["implementation_check"]
    job["scenarios"][0]["expected_identity"] = {}
    with pytest.raises(ValueError, match="absent from frozen expected NI"):
        pool._selected_original_implementation_check(prepared, job, object(),
                                                      {"implementation": {"signal_start": "2024-03-28"}})


def test_selected_candidate_source_or_required_asset_failure_still_stops(monkeypatch):
    from quant_research.continuity import implementation

    class Adapter:
        keys = ["original_key"]
        target_directions = {"candidate": 1}

    def source_and_asset_guard(_adapter, target, *_args, **_kwargs):
        if target["source"] != "frozen":
            raise ValueError("source fingerprint changed")
        if not target["required_asset"]:
            raise ValueError("required asset absent")
        return {"status": "passed"}

    monkeypatch.setattr(implementation, "prepare_check", source_and_asset_guard)
    job = {"computation_mode": "native", "selection": {"key": "original_key", "direction": 1},
           "request": {"implementation_checks": True, "constraints": {}, "historical_admission": {}},
           "scenarios": [{"expected_identity": {"implementation_check": {"status": "passed"}}}]}
    for target, message in (({"source": "changed", "required_asset": True}, "source fingerprint changed"),
                            ({"source": "frozen", "required_asset": False}, "required asset absent")):
        details = {"implementation": {"signal_start": "2024-03-28"}}
        with pytest.raises(ValueError, match=message):
            pool._selected_original_implementation_check(
                {"adapter": Adapter(), "sessions": [1, 2]}, job, target, details)
        assert "_implementation_check" not in details


def test_selected_candidate_uses_real_asset_and_participation_guard():
    import pandas as pd

    class Adapter:
        lane = "adaptive_etf_rotation"
        keys = ["original_key"]
        target_directions = {"candidate": 1, "control": 0}

    sessions = pd.bdate_range("2024-03-28", periods=3)
    dates = [sessions[0], sessions[-1]]
    targets = pd.DataFrame({"formation_date": dates, "ts_code": ["BOND", "BOND"],
                            "target_weight": [0.5, 0.5]})
    receipt = pd.DataFrame({"source": ["frozen"]})
    constraints = {"max_gross": 1.0, "assets": ["BOND"], "holding_sessions": [1, 3]}
    declaration = {"version": 2, "signal_start": "2024-03-28",
                   "required_instruments": ["BOND"], "participation": {"BOND": "holding"}}
    job = {"computation_mode": "native", "selection": {"key": "original_key", "direction": 1},
           "request": {"implementation_checks": True, "constraints": constraints,
                       "historical_admission": {"original": "frozen"}},
           "scenarios": [{"expected_identity": {"implementation_check": {"status": "passed"}}}]}

    def details():
        return {"implementation": declaration, "decisions": dates, "receipt": receipt}

    actual = pool._selected_original_implementation_check(
        {"adapter": Adapter(), "sessions": sessions}, job, targets, details())
    assert actual["_implementation_check"]["status"] == "passed"
    assert actual["_implementation_check"]["decision_dates"] == ["2024-03-28", "2024-04-01"]
    outside = targets.assign(ts_code="UNADMITTED")
    with pytest.raises(ValueError, match="actual candidate assets leave mandate"):
        pool._selected_original_implementation_check(
            {"adapter": Adapter(), "sessions": sessions}, job, outside, details())
    missing = {**declaration, "required_instruments": ["MISSING"],
               "participation": {"MISSING": "holding"}}
    with pytest.raises(ValueError, match="required instrument has no target column"):
        pool._selected_original_implementation_check(
            {"adapter": Adapter(), "sessions": sessions}, job, targets,
            {"implementation": missing, "decisions": dates, "receipt": receipt})


def test_worker_fake_expected_implementation_check_stops_before_account(tmp_path, monkeypatch):
    from quant_research.continuity import implementation

    class SelectedAdapter(FixtureAdapter):
        keys = ["original_key"]
        target_directions = {"candidate": 1, "control": 0}

        def targets(self, key, direction):
            assert (key, direction) == ("original_key", 1)
            return object(), {"implementation": {"signal_start": "2024-03-28"}}

    job, core, envelope = fixture_job(tmp_path)
    job["selection"] = {"key": "original_key", "direction": 1}
    job["computation_mode"] = "native"
    job["request"].update(implementation_checks=True, historical_admission={}, constraints={})
    job["scenarios"][0]["expected_identity"] = {"implementation_check": {"source": "fake"}}
    job["financial_contract_sha256"] = canonical_hash(pool._contract(job))
    core["approved_models"][job["model_key"]]["execution_contract"] = pool.derive_execution_contract(
        {"adapter": SelectedAdapter(), "sessions": [1, 2]}, job, ["execution_rules"])
    envelope["authorizations"][job["model_key"]]["financial_contract_sha256"] = [
        job["financial_contract_sha256"]]
    Path(envelope["output_root"]).mkdir()
    envelope["execution_ref"] = saved(tmp_path / "core.json", core)
    envelope["groups"][job["model_key"]]["acceptance_ref"] = saved(
        tmp_path / "acceptance.json", {"fixture": True})
    profile_ref = saved(tmp_path / "profile.json", envelope)
    job_ref = saved(tmp_path / "job.json", job)
    monkeypatch.setattr(pool, "runtime_identity", lambda: core["runtime"])
    monkeypatch.setattr(pool, "environment_identity", lambda: core["environment"])
    monkeypatch.setattr(pool, "verify_provider", lambda *a: None)
    monkeypatch.setattr(pool, "computation_identity", lambda *_a: {"fixture": "native"})
    monkeypatch.setattr(execution, "prepare", lambda *_a: {
        "adapter": SelectedAdapter(), "targets": object(), "details": {}, "sessions": [1, 2]})
    monkeypatch.setattr(implementation, "prepare_check", lambda *_a, **_k: {"source": "actual"})
    monkeypatch.setattr(pool, "account_identity", lambda _a, _t, details, **_k: {
        "implementation_check": details["_implementation_check"]})
    executed = []
    monkeypatch.setattr(pool, "execute_account", lambda *_a, **_k: executed.append(True))
    result = pool._execute_job(job_ref, profile_ref, str(tmp_path))
    assert result["status"] == "failed" and result["error"]["type"] == "ValueError"
    assert "actual complete NI differs" in result["error"]["message"]
    assert executed == []


def resume_fixture(tmp_path, monkeypatch):
    """Two old cells: one complete ten-table account and one failed attempt."""
    import pandas as pd

    old, old_core, old_profile = fixture_job(tmp_path)
    old["job_id"], old["cell_id"] = "saved1", "economic1"
    old["computation_mode"] = "native"
    old["scenarios"][0]["expected_identity"] = {"original": "complete NI"}
    old["request"]["mandate"]["purpose"] = "research"
    old["request"]["account_cache"] = str(tmp_path / "cache")
    old["request"]["mandate"]["account_cache"] = old["request"]["account_cache"]
    old["financial_contract_sha256"] = canonical_hash(pool._contract(old))
    old_core["purpose"] = "research"
    old_profile["authorizations"][old["model_key"]]["financial_contract_sha256"] = [
        old["financial_contract_sha256"]]
    old_profile["groups"][old["model_key"]]["stage"] = "compute"
    old_profile["groups"][old["model_key"]]["acceptance_ref"] = saved(
        tmp_path / "old-acceptance.json", {"status": "passed"})
    old_failed = json.loads(json.dumps(old))
    old_failed["job_id"], old_failed["cell_id"] = "failed1", "economic2"
    old_refs = [saved(tmp_path / "old-saved-job.json", old),
                saved(tmp_path / "old-failed-job.json", old_failed)]
    old_core_ref = saved(tmp_path / "old-core.json", old_core)
    old_profile["execution_ref"] = old_core_ref
    old_profile["output_root"] = str(tmp_path / "old-output")
    old_profile_ref = saved(tmp_path / "old-profile.json", old_profile)
    new_core = json.loads(json.dumps(old_core))
    new_core["runtime"] = {"fixture": "repaired code"}
    new = json.loads(json.dumps(old))
    new["request"]["runtime"] = new_core["runtime"]
    new["financial_contract_sha256"] = canonical_hash(pool._contract(new))
    new_failed = json.loads(json.dumps(new))
    new_failed["job_id"], new_failed["cell_id"] = "new-failed1", "economic2"
    new_refs = [saved(tmp_path / "new-saved-job.json", new),
                saved(tmp_path / "new-failed-job.json", new_failed)]
    new_profile = json.loads(json.dumps(old_profile))
    new_profile["execution_ref"] = saved(tmp_path / "new-core.json", new_core)
    new_profile["output_root"] = str(tmp_path / "new-output")
    new_profile["groups"][new["model_key"]]["acceptance_ref"] = saved(
        tmp_path / "new-acceptance.json", {"status": "passed"})
    new_profile["authorizations"][new["model_key"]]["financial_contract_sha256"] = [
        new["financial_contract_sha256"]]
    new_profile_ref = saved(tmp_path / "new-profile.json", new_profile)
    old_inventory = saved(tmp_path / "old-inventory.json", {
        "schema": "native_provider_execution_jobs_v1",
        "comparisons": {"original-comparison": {"model_key": old["model_key"],
                                                "jobs": {"control": old_refs[0],
                                                         "candidate": old_refs[1]}}}})
    new_inventory = saved(tmp_path / "new-inventory.json", {
        "schema": "native_provider_execution_jobs_v1",
        "comparisons": {"current-comparison": {"model_key": new["model_key"],
                                                "jobs": {"control": new_refs[0],
                                                         "candidate": new_refs[1]}}}})
    def binding(profile_ref, inventory_ref):
        return {"schema": "native_provider_execution_binding_v1", "profile_ref": profile_ref,
                "jobs_ref": inventory_ref, "pilot": True,
                "closure_group": {"lane": old["lane"], "model_key": old["model_key"],
                                  "comparable_key": "delivery", "entry_version": "frozen",
                                  "acceptance_ref": old_profile["groups"][old["model_key"]]["acceptance_ref"],
                                  "baseline_ref": None, "max_inflight": 1,
                                  "output_root": str(tmp_path / "closure")}}
    old_binding_ref = saved(tmp_path / "old-binding.json", binding(old_profile_ref, old_inventory))
    new_binding_ref = saved(tmp_path / "new-binding.json", binding(new_profile_ref, new_inventory))
    monkeypatch.setattr(pool, "_validate_binding",
                        lambda _binding, profile_ref, *_args:
                        "original-comparison" if profile_ref == old_profile_ref else "current-comparison")

    old_dir = Path(old_profile["output_root"]) / old["job_id"]
    old_dir.mkdir(parents=True)
    store = pool.RunStore(old_dir)
    identity = old["scenarios"][0]["expected_identity"]
    account_id = canonical_hash(identity)
    manifest = store.save_account(account_id,
        {f"table{index}": pd.DataFrame({"value": [index]}) for index in range(10)},
        identity, {"status": "passed"})
    account = {"account_id": account_id, "identity": identity,
               "audit": {"status": "passed"},
               "manifest_sha256": pool.file_hash(old_dir / "accounts" / account_id / "manifest.json")}
    result_ref = saved(old_dir / "result.json", {
        "schema": "provider_pool_job_result_v1", "job_id": old["job_id"],
        "cell_id": old["cell_id"], "model_key": old["model_key"],
        "status": "completed_compute_only", "job_ref": old_refs[0],
        "accounts": {"normal": account}, "research_closure": False})
    old_proof_ref = saved(tmp_path / "old-parent-validation.json", {
        "status": "passed", "accounts": {account_id: {"identity": identity,
        "audit": {"status": "passed"}, "tables": manifest["tables"]}}})
    observed_ref = saved(old_dir / "gate-observation.json", {
        "schema": "performance_gate_observation_v1", "lane": old["lane"],
        "comparable_key": "fixture-compute", "stage": "compute",
        "entry_version": old_core_ref["sha256"], "cell_id": old["cell_id"],
        "status": "completed", "correctness_passed": True, "observation_complete": True,
        "job_result_ref": result_ref, "validation_ref": old_proof_ref})
    old_run_ref = saved(tmp_path / "old-partial-pool-run.json", {
        "schema": "provider_pool_run_result_v1", "entry_version": old_core_ref["sha256"],
        "parent_comparison_id": "original-comparison", "results": [
            {"job_id": old["job_id"], "status": "completed", "result_ref": result_ref,
             "observation_ref": observed_ref, "validation_ref": old_proof_ref,
             "gate_decision": {"allowed": False, "reason": "peer_correctness_failed"}},
            {"job_id": old_failed["job_id"], "status": "failed"}]})
    block_id = "original-block"
    repair_ref = saved(tmp_path / "repair.json", {
        "schema": "performance_gate_repair_v1", "lane": old["lane"],
        "comparable_key": "fixture-compute", "stage": "compute", "block_id": block_id,
        "old_entry_version": old_core_ref["sha256"],
        "new_entry_version": new_profile["execution_ref"]["sha256"],
        "new_acceptance_ref": new_profile["groups"][new["model_key"]]["acceptance_ref"]})
    validation_ref = saved(tmp_path / "repair-validation.json", {
        "schema": "performance_gate_validation_v1", "repair_ref": repair_ref,
        "lane": old["lane"], "comparable_key": "fixture-compute", "stage": "compute",
        "block_id": block_id, "old_entry_version": old_core_ref["sha256"],
        "new_entry_version": new_profile["execution_ref"]["sha256"],
        "correctness_passed": True, "observation_complete": True,
        "limited_validation": True, "performance_recovered": True})
    resume = {"schema": "provider_pool_saved_resume_v1", "author": "Root",
              "comparison_id": "current-comparison", "original_comparison_id": "original-comparison",
              "original_profile_ref": old_profile_ref,
              "original_binding_ref": old_binding_ref, "original_pool_run_ref": old_run_ref,
              "repaired_profile_ref": new_profile_ref, "repaired_binding_ref": new_binding_ref,
              "repair_ref": repair_ref, "validation_ref": validation_ref,
              "base_technical_link_ref": None,
              "saved": [{"new_job_ref": new_refs[0], "old_job_ref": old_refs[0],
                         "old_result_ref": result_ref, "old_observation_ref": observed_ref,
                         "old_validation_ref": old_proof_ref}]}
    gate_calls = []
    class Gate:
        def check(self, *_args):
            gate_calls.append("check")
            return {"allowed": True, "reason": None, "pilot_only": True,
                    "pending_count": 0, "successful_cells": 1}
        def reserve(self, *_args, **_kwargs):
            raise AssertionError("saved result must never reserve")
        def observe(self, *_args, **_kwargs):
            raise AssertionError("saved result must never observe")
    instance = pool.ProviderPool.__new__(pool.ProviderPool)
    instance.core, instance.envelope, instance.profile_ref = new_core, new_profile, new_profile_ref
    instance.entry_version = new_profile["execution_ref"]["sha256"]
    instance.fresh, instance.gate, instance.workspace = False, Gate(), tmp_path
    validated = []
    def parent_validate(outcome):
        validated.append(outcome["job_id"])
        loaded, checked = store.load_account(account_id, identity, required=True)
        assert len(loaded) == 10 and checked["tables"] == manifest["tables"]
        proof = saved(tmp_path / "new-parent-validation.json", {
            "status": "passed", "accounts": {account_id: {"identity": identity,
            "audit": {"status": "passed"}, "tables": checked["tables"]}}})
        return {"correctness_passed": True, "observation_complete": True,
                "validation_ref": proof}
    return instance, resume, new_refs, list(zip(new_refs, [new, new_failed])), parent_validate, validated, gate_calls


def test_saved_resume_revalidates_original_ten_tables_without_reserve_or_observe(tmp_path, monkeypatch):
    instance, resume, refs, jobs, validate, validated, gate_calls = resume_fixture(tmp_path, monkeypatch)
    resume_ref = saved(tmp_path / "resume.json", resume)
    rows, pending = instance._saved_resume(resume_ref, refs, jobs,
                                           "current-comparison", resume["repaired_binding_ref"], True, validate)
    assert [row["job_id"] for row in rows] == ["saved1"]
    assert rows[0]["saved_completed"] is True and rows[0]["status"] == "completed"
    assert [(job["job_id"], job["cell_id"]) for _, job in pending] == [
        ("new-failed1", "economic2")]
    assert validated == ["saved1"] and gate_calls == ["check"]


def test_saved_resume_rejects_changed_financial_projection_and_old_observation(tmp_path, monkeypatch):
    instance, resume, refs, jobs, validate, validated, _calls = resume_fixture(tmp_path, monkeypatch)
    changed = json.loads(json.dumps(jobs))
    changed[1][1]["scenarios"][0]["cost"] = 2.0
    with pytest.raises(ValueError, match="financial projection"):
        instance._saved_resume(saved(tmp_path / "changed-resume.json", resume),
                               refs, changed, "current-comparison", resume["repaired_binding_ref"],
                               True, validate)
    assert validated == []
    observed = Path(resume["saved"][0]["old_observation_ref"]["path"])
    observed.write_text('{"status":"failed"}', encoding="utf-8")
    with pytest.raises(ValueError, match="saved input bytes changed"):
        instance._saved_resume(saved(tmp_path / "tampered-resume.json", resume),
                               refs, jobs, "current-comparison", resume["repaired_binding_ref"],
                               True, validate)
    assert validated == []


def test_saved_resume_cannot_redispatch_old_success_or_reuse_failed_job_id(tmp_path, monkeypatch):
    instance, resume, refs, jobs, validate, _validated, _calls = resume_fixture(tmp_path, monkeypatch)
    resume["saved"] = []
    with pytest.raises(ValueError, match="explicit completed subset"):
        instance._saved_resume(saved(tmp_path / "missing-saved.json", resume),
                               refs, jobs, "current-comparison", resume["repaired_binding_ref"],
                               True, validate)
    resume["saved"] = [{"new_job_ref": refs[0], "old_job_ref":
        pool._json_ref(resume["original_binding_ref"])["jobs_ref"]}]
    with pytest.raises(ValueError, match="unknown saved-job resume row"):
        instance._saved_resume(saved(tmp_path / "bad-row.json", resume),
                               refs, jobs, "current-comparison", resume["repaired_binding_ref"],
                               True, validate)


def test_saved_resume_gate_blocks_before_current_parent_validation(tmp_path, monkeypatch):
    instance, resume, refs, jobs, validate, validated, _calls = resume_fixture(tmp_path, monkeypatch)
    class Blocked:
        def check(self, *_args):
            return {"allowed": False, "pending_count": 0, "successful_cells": 1}
    instance.gate = Blocked()
    with pytest.raises(ValueError, match="blocked, reset or pending"):
        instance._saved_resume(saved(tmp_path / "blocked-resume.json", resume), refs, jobs,
                               "current-comparison", resume["repaired_binding_ref"], True, validate)
    assert validated == []


def test_run_resumed_dispatches_only_unfinished_attempt(tmp_path, monkeypatch):
    job, core, envelope = fixture_job(tmp_path)
    second = json.loads(json.dumps(job))
    second["job_id"], second["cell_id"] = "fresh-attempt", "unfinished-cell"
    job["job_id"], job["cell_id"] = "saved-attempt", "saved-cell"
    refs = [saved(tmp_path / "saved-job.json", job),
            saved(tmp_path / "unfinished-job.json", second)]
    envelope["execution_ref"] = saved(tmp_path / "core.json", core)
    envelope["groups"][job["model_key"]]["acceptance_ref"] = saved(
        tmp_path / "acceptance.json", {"status": "passed"})
    Path(envelope["output_root"]).mkdir()
    profile_ref = saved(tmp_path / "profile.json", envelope)
    resume_ref = saved(tmp_path / "resume.json", {"fixture": "signed"})
    dispatched, reserved, observed = [], [], []
    class Executor:
        def __init__(self, **_kwargs):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *_args):
            return False
        def submit(self, _fn, reference, _profile_ref, _workspace):
            actual = pool._json_ref(reference)
            dispatched.append(actual["job_id"])
            root = Path(envelope["output_root"]) / actual["job_id"]
            root.mkdir()
            result = saved(root / "result.json", {"status": "completed_compute_only"})
            future = Future()
            future.set_result({"status": "completed", "result_ref": result})
            return future
    class Gate:
        def register(self, *_args, **_kwargs):
            return {"allowed": True}
        def check(self, *_args):
            return {"allowed": True, "pilot_only": True}
        def reserve(self, _lane, _key, task_id, _entry, *, cell_id, **_kwargs):
            reserved.append(task_id)
            return {"lane": job["lane"], "comparable_key": "fixture-compute",
                    "task_id": task_id, "cell_id": cell_id, "token": "fixture"}
        def observe(self, *_args, **_kwargs):
            observed.append(True)
            return {"allowed": True}
    instance = pool.ProviderPool.__new__(pool.ProviderPool)
    instance.core, instance.envelope, instance.profile_ref = core, envelope, profile_ref
    instance.entry_version = envelope["execution_ref"]["sha256"]
    instance.fresh, instance.gate, instance.workspace = False, Gate(), tmp_path
    monkeypatch.setattr(pool, "runtime_identity", lambda: core["runtime"])
    monkeypatch.setattr(pool, "environment_identity", lambda: core["environment"])
    monkeypatch.setattr(pool, "ProcessPoolExecutor", Executor)
    def saved_subset(reference, all_refs, pairs, _comparison, _binding, _pilot, _validate):
        assert reference == resume_ref and all_refs == refs
        return ([{"job_id": job["job_id"], "status": "completed", "saved_completed": True,
                  "gate_decision": {"allowed": True}}], [pairs[1]])
    monkeypatch.setattr(instance, "_saved_resume", saved_subset)
    def validate(outcome):
        proof = saved(tmp_path / "new-validation.json", {"status": "passed"})
        return {"correctness_passed": True, "observation_complete": True,
                "validation_ref": proof}
    result = instance.run(refs, validate=validate, pilot=False, resume_ref=resume_ref)
    assert result["requested"] == result["submitted"] == 2
    assert result["saved_completed"] == result["new_dispatch_count"] == 1
    assert dispatched == reserved == ["fresh-attempt"] and observed == [True]


def test_resource_cap_waits_before_reserving_and_drains_before_resizing(tmp_path, monkeypatch):
    from quant_research.continuity import resource_control
    job, core, envelope = fixture_job(tmp_path)
    second = json.loads(json.dumps(job))
    second['job_id'] = second['cell_id'] = 'cell2'
    refs = [saved(tmp_path / 'first.json', job), saved(tmp_path / 'second.json', second)]
    Path(envelope['output_root']).mkdir()
    envelope['execution_ref'] = saved(tmp_path / 'core.json', core)
    profile_ref = saved(tmp_path / 'profile.json', envelope)
    events = []

    class Policy:
        caps = iter([0, 2, 0, 0, 1])
        def decision(self, pending):
            cap = next(self.caps)
            events.append(('cap', cap, pending))
            return {'cap': cap}
        def wait_for_capacity(self):
            events.append(('wait',))
        def dispatched(self):
            pass
        def observe_error(self, *_args, **_kwargs):
            raise AssertionError('no resource failure expected')

    class Executor:
        def __init__(self, **kwargs):
            events.append(('executor', kwargs['max_workers']))
        def submit(self, _function, reference, *_args):
            name = json.loads(Path(reference['path']).read_text())['job_id']
            root = Path(envelope['output_root']) / name
            root.mkdir()
            result = saved(root / 'result.json', {'status': 'completed_compute_only'})
            future = Future()
            future.set_result({'status': 'completed', 'result_ref': result})
            return future
        def shutdown(self, *, wait):
            assert wait is True
            events.append(('shutdown',))

    class Gate:
        def register(self, *_args, **_kwargs):
            return {'allowed': True}
        def check(self, *_args):
            return {'pilot_only': True}
        def reserve(self, lane, key, task_id, _entry, *, cell_id, **_kwargs):
            events.append(('reserve', task_id))
            return {'lane': lane, 'comparable_key': key, 'task_id': task_id,
                    'cell_id': cell_id, 'token': 'fixture'}
        def observe(self, reservation, **_kwargs):
            events.append(('observe', reservation['task_id']))
            return {'allowed': True}

    instance = pool.ProviderPool.__new__(pool.ProviderPool)
    instance.core, instance.envelope, instance.profile_ref = core, envelope, profile_ref
    instance.entry_version = envelope['execution_ref']['sha256']
    instance.fresh, instance.gate, instance.workspace = False, Gate(), tmp_path
    monkeypatch.setattr(pool, 'runtime_identity', lambda: core['runtime'])
    monkeypatch.setattr(pool, 'environment_identity', lambda: core['environment'])
    monkeypatch.setattr(pool, 'ProcessPoolExecutor', Executor)
    policy = Policy()
    monkeypatch.setattr(resource_control, 'current_policy', lambda: policy)
    def validate(outcome):
        path = Path(outcome['result_ref']['path'])
        proof = saved(path.parent / 'proof.json', {'passed': True})
        return {'correctness_passed': True, 'observation_complete': True, 'validation_ref': proof}

    result = instance.run(refs, validate=validate, pilot=False)
    assert result['submitted'] == result['requested'] == 2
    assert [event for event in events if event[0] == 'reserve'] == [('reserve', 'cell1'), ('reserve', 'cell2')]
    assert events.index(('wait',)) < events.index(('reserve', 'cell1'))
    assert events.index(('observe', 'cell1')) < events.index(('shutdown',)) < events.index(('reserve', 'cell2'))
    assert [event for event in events if event[0] == 'executor'] == [('executor', 2), ('executor', 1)]


def test_expanded_pool_rejects_missing_resource_scope_before_gate_or_dispatch(tmp_path, monkeypatch):
    job, core, envelope = fixture_job(tmp_path)
    core['max_workers'] = 6
    instance = pool.ProviderPool.__new__(pool.ProviderPool)
    instance.core, instance.envelope, instance.workspace, instance.fresh = core, envelope, tmp_path, False
    monkeypatch.setattr(pool, 'runtime_identity', lambda: core['runtime'])
    monkeypatch.setattr(pool, 'environment_identity', lambda: core['environment'])
    from quant_research.continuity import resource_control
    monkeypatch.setattr(resource_control, 'current_policy', lambda: None)
    with pytest.raises(ValueError, match='requires the bound dispatch resource policy'):
        instance._run([{'unread':True}], validate=lambda _: None)
