"""Offline transport regression: fake data/Pool, never financial positives.

Requires both candidate patches installed together. All callbacks/ledger/store
objects below are fakes. Do not run against live research or real accounts.
"""
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
from quant_research.core.experiment import canonical_hash, EvidenceError
from quant_research.continuity import trend54_original42_pool as original42
from quant_research.continuity import trend54_original42_contract as contract
from quant_research.continuity import provider_pool as common_pool

VARIANTS = [v[0] for v in contract.VARIANTS]
DIRECTIONS = list(dict.fromkeys(role.rsplit(':', 1)[0] for role in contract.roles()))

def ref(label):
    return {'path': '//fnos/backtesting_archive/fake-only/' + label,
            'sha256': canonical_hash(label), 'bytes': 1}

def inventory():
    expected, job_map, models = {}, {}, {}
    for direction in DIRECTIONS:
        job_map[direction] = ref(direction)
        models[direction] = 'base_model' if direction == 'base' else 'historical_model'
        for variant, cost, delay in contract.VARIANTS:
            ni = {'engine': 'fixture', 'receipt': direction, 'cost': cost,
                  'delay': delay, 'targets': 'identical-targets-do-not-imply-alias'}
            expected[direction + ':' + variant] = {'identity': ni, 'account_id': canonical_hash(ni)}
    return job_map, expected, models

def alias(job_map, expected, source, target, variants=VARIANTS, same_ref=True):
    if same_ref:
        job_map[target] = deepcopy(job_map[source])
    for variant in variants:
        expected[target + ':' + variant] = deepcopy(expected[source + ':' + variant])

def plan(job_map, expected, models):
    return original42._dispatch_groups(job_map, DIRECTIONS, expected, models, VARIANTS)

class CountOnlyPool:
    def __init__(self):
        self.submitted = 0
    def run(self, refs):
        self.submitted += len(refs)

def test_true_same_ref_three_NI_alias_only_one_representative_submitted():
    jobs, expected, models = inventory()
    alias(jobs, expected, DIRECTIONS[0], DIRECTIONS[1])
    selected = plan(jobs, expected, models)
    pool = CountOnlyPool()
    pool.run(selected['job_refs'])
    assert pool.submitted == 13
    assert selected['aliases'][DIRECTIONS[0]] == DIRECTIONS[:2]
    assert len(selected['job_refs']) == len({canonical_hash(r) for r in jobs.values()})

def test_false_same_ref_different_NI_stops_before_dispatch():
    jobs, expected, models = inventory()
    jobs[DIRECTIONS[1]] = deepcopy(jobs[DIRECTIONS[0]])
    pool = CountOnlyPool()
    with pytest.raises(EvidenceError, match='same-ref alias changed'):
        selected = plan(jobs, expected, models)
        pool.run(selected['job_refs'])
    assert pool.submitted == 0

def test_exact_NI_different_signed_ref_stops_before_dispatch():
    jobs, expected, models = inventory()
    alias(jobs, expected, DIRECTIONS[0], DIRECTIONS[1], same_ref=False)
    pool = CountOnlyPool()
    with pytest.raises(EvidenceError, match='duplicate NI across distinct signed job refs'):
        selected = plan(jobs, expected, models)
        pool.run(selected['job_refs'])
    assert pool.submitted == 0

@pytest.mark.parametrize('same_ref', [True, False])
def test_partial_scenario_overlap_never_silently_reuses(same_ref):
    jobs, expected, models = inventory()
    alias(jobs, expected, DIRECTIONS[0], DIRECTIONS[1], ['normal'], same_ref=same_ref)
    with pytest.raises(EvidenceError):
        plan(jobs, expected, models)

def test_same_ref_cross_model_is_rejected():
    jobs, expected, models = inventory()
    alias(jobs, expected, DIRECTIONS[0], DIRECTIONS[1])
    models[DIRECTIONS[1]] = 'another_signed_model'
    with pytest.raises(EvidenceError, match='same-ref alias changed model'):
        plan(jobs, expected, models)

def test_same_targets_different_full_NI_and_distinct_models_are_not_merged():
    jobs, expected, models = inventory()
    models[DIRECTIONS[1]] = 'another_signed_historical_model'
    selected = plan(jobs, expected, models)
    assert len(selected['job_refs']) == 14

def test_callback_audits_all_alias_roles_then_reports_real_run_reuse(monkeypatch):
    jobs, expected, models = inventory()
    alias(jobs, expected, DIRECTIONS[0], DIRECTIONS[1])
    selected = plan(jobs, expected, models)
    by_aid = {row['account_id']: row for row in expected.values()}
    audits, copies, writes, emitted = [], [], [], []
    tables = {name: object() for name in contract.TABLES}
    audit = {'status': 'passed'}
    class Store:
        def __init__(self, root):
            self.root = Path(root)
        def load_account(self, aid, identity, required):
            assert by_aid[aid]['identity'] == identity and required
            return tables, {'identity': identity, 'audit': audit, 'tables': {}}
        def copy_account_from(self, source, aid, identity):
            copies.append(aid)
    cache = Store(r'\\fnos\backtesting_archive\fake-only\cache')
    results = {}
    class Pool:
        envelope = {'output_root': r'\\fnos\backtesting_archive\fake-only\pool'}
        submitted = 0
        def run(self, refs, validate, pilot):
            assert refs == selected['job_refs']
            self.submitted = len(refs)
            closed = []
            for representative in selected['representatives']:
                result_ref = ref(representative + '-result')
                accounts = {}
                for variant in VARIANTS:
                    row = expected[representative + ':' + variant]
                    accounts[variant] = {**deepcopy(row), 'reused': False,
                        'manifest_sha256': 'a' * 64, 'audit': audit}
                results[result_ref['path']] = {'schema': 'provider_pool_job_result_v1',
                    'status': 'completed_compute_only', 'job_ref': jobs[representative],
                    'job_id': representative, 'accounts': accounts}
                validation = validate({'result_ref': result_ref})
                assert validation['correctness_passed'] is True
                closed.append({'status': 'completed', 'gate_decision': {'allowed': True}})
            return {'requested': len(refs), 'submitted': len(refs), 'results': closed}
    pool = Pool()
    def prepared(direction):
        class Adapter:
            def audit(self, account_tables, targets, cost):
                assert account_tables is tables
                audits.append(direction)
                return audit
        return {'adapter': Adapter(), 'targets': object()}
    prepared_by_direction = {direction: prepared(direction) for direction in DIRECTIONS}
    spec = {'comparison_id': 'fake-comparison', 'account_root': str(cache.root)}
    monkeypatch.setattr(contract, 'validate_inventory', lambda *a: None)
    monkeypatch.setattr(contract, '_read', lambda reference, workspace: results[reference['path']])
    monkeypatch.setattr(original42, 'require_session', lambda *a, **k: {'comparisons': [spec]})
    monkeypatch.setattr(original42, '_signed_jobs', lambda *a: (
        {'pilot': False}, pool, jobs, DIRECTIONS, expected, selected))
    monkeypatch.setattr(original42, 'RunStore', Store)
    monkeypatch.setattr(original42, 'file_hash', lambda path: 'a' * 64)
    monkeypatch.setattr(original42, 'write_json', lambda path, value: writes.append(value))
    monkeypatch.setattr(original42, 'reference', lambda path: ref(str(path)))
    ledger = SimpleNamespace(workspace=Path('.'), status=lambda: {'state': {}}, _preflight=lambda state: None)
    events = SimpleNamespace(event=lambda kind, **row: emitted.append(row))
    _, references, counts = original42.execute_registered42_pool(
        ledger, spec, prepared_by_direction, cache, events, Root_money_authorized=True)
    assert pool.submitted == counts['unique_job_ref_count'] == 13
    assert counts['logical_direction_slots'] == 14 and counts['logical_role_slots'] == 42
    assert len(audits) == 42 and len(copies) == 39
    assert sum(row['new_accounts'] for row in emitted) == 39
    assert sum(row['reused_accounts'] for row in emitted) == 3
    assert len(counts['computed_ids']) == 39
    for variant in VARIANTS:
        assert references[DIRECTIONS[1] + ':' + variant]['cache_origin'] == 'run'
    assert sum(len(value['roles']) for value in writes) == 42

def binding_fixture(monkeypatch, *, third_ref=False, cross_model=False):
    first, base = ref('hist'), ref('base')
    mapping = {'hist': first, 'alias': deepcopy(first), 'base': base}
    if third_ref:
        mapping['alias'] = ref('distinct-extra-inputs')
    role_models = {'hist': 'hist_model', 'alias': 'base_model' if cross_model else 'hist_model', 'base': 'base_model'}
    inventory = {'schema': 'native_provider_execution_jobs_v2', 'comparisons': {'comparison': {
        'model_key': 'hist_model', 'jobs': mapping, 'job_models': role_models}}}
    profile, jobs_ref, acceptance = ref('profile'), ref('inventory'), ref('acceptance')
    closure = {'lane': 'trend_following', 'model_key': 'hist_model',
        'comparable_key': 'delivery', 'entry_version': 'entry', 'acceptance_ref': acceptance,
        'baseline_ref': None, 'max_inflight': 1,
        'output_root': r'\\fnos\backtesting_archive\fake-only\delivery'}
    binding = {'schema': 'native_provider_execution_binding_v1', 'profile_ref': profile,
        'jobs_ref': jobs_ref, 'closure_group': closure, 'pilot': False}
    groups = {model: {'lane': 'trend_following', 'comparable_key': model} for model in ('hist_model', 'base_model')}
    monkeypatch.setattr(common_pool, '_read_ref', lambda r: json.dumps(inventory).encode() if r == jobs_ref else b'{}')
    return binding, profile, [first, base], [{'model_key': 'hist_model'}, {'model_key': 'base_model'}], groups

def test_common_binding_accepts_complete_signed_same_ref_alias_set(monkeypatch):
    binding, profile, refs, jobs, groups = binding_fixture(monkeypatch)
    assert common_pool._validate_binding(binding, profile, refs, jobs, False, {}, groups, 'entry') == 'comparison'

def test_common_binding_still_rejects_distinct_ref_subset(monkeypatch):
    binding, profile, refs, jobs, groups = binding_fixture(monkeypatch, third_ref=True)
    with pytest.raises(ValueError, match='exactly match one parent comparison'):
        common_pool._validate_binding(binding, profile, refs, jobs, False, {}, groups, 'entry')

def test_common_binding_same_ref_cross_model_rejected(monkeypatch):
    binding, profile, refs, jobs, groups = binding_fixture(monkeypatch, cross_model=True)
    with pytest.raises(ValueError, match='another declared compute model'):
        common_pool._validate_binding(binding, profile, refs, jobs, False, {}, groups, 'entry')


# Append to tests/test_original42_signed_job_aliases.py; reuse its fixtures/imports.
# Fake ledger/adapters/refs only. No financial positive or real registration.
@pytest.mark.parametrize("actual_value,signed_value", [(1.0, 1), (False, 0)])
def test_original42_typed_NI_stops_before_registration(
        monkeypatch, actual_value, signed_value):
    jobs, expected, models = inventory()
    runtime, provider = {"fixture": "runtime"}, {"fixture": "provider"}
    computation = {**runtime, "provider": canonical_hash(provider)}
    actual_by_scenario = {}
    for direction in DIRECTIONS:
        for variant, cost, delay in contract.VARIANTS:
            row = expected[direction + ":" + variant]
            row["identity"].update(computation_files=computation, typed=actual_value)
            row["account_id"] = canonical_hash(row["identity"])
            actual_by_scenario[(direction, cost, delay)] = deepcopy(row["identity"])
    bad = expected[DIRECTIONS[0] + ":" + VARIANTS[-1]]
    bad["identity"]["typed"] = signed_value
    bad["account_id"] = canonical_hash(bad["identity"])
    assert bad["identity"] == actual_by_scenario[
        (DIRECTIONS[0], contract.VARIANTS[-1][1], contract.VARIANTS[-1][2])]
    frozen_jobs, prepared = {}, {}
    for direction in DIRECTIONS:
        adapter_type = type("PeriodTrend" if direction == "base"
                            else "HistoricalPublicAccount", (), {})
        adapter = adapter_type()
        adapter.inner = type("HistoricalWeightAccount", (), {})()
        adapter.direction = direction
        adapter.preflight = lambda *a: None
        prepared[direction] = {"adapter": adapter, "targets": object(), "details": {}}
        frozen_jobs[jobs[direction]["path"]] = {
            "schema": "provider_pool_job_v1", "model_key": models[direction],
            "lane": "trend_following",
            "request": {"lane": "trend_following", "window": contract.WINDOW,
                        "execution": {"initial_cash": 100000.},
                        "mandate": {"purpose": "research"}, "runtime": runtime},
            "provider": provider, "computation_mode": "continuity", "selection": None,
            "scenarios": [
                {"name": variant, "cost": cost, "delay": delay, "withdrawal": False,
                 "expected_identity": expected[direction + ":" + variant]["identity"]}
                for variant, cost, delay in contract.VARIANTS]}
    spec = {"comparison_id": "fixture", "accounts": expected,
            "required_tables": contract.TABLES,
            "result_path": "//fnos/backtesting_archive/fake-only/result.json"}
    group = {"model_key": "historical_model", "jobs": jobs, "job_models": models}
    binding = {"closure_group": {"model_key": "historical_model"}}
    inv = {"schema": "native_provider_execution_jobs_v2", "comparisons": {"fixture": group}}
    ledger = SimpleNamespace(workspace=Path("."), status=lambda: {"state": {}},
        _preflight=lambda state: None, mandate=lambda state: {"purpose": "research"})
    registrations = []
    monkeypatch.setattr(contract, "comparison_spec", lambda *a: spec)
    monkeypatch.setattr(contract, "validate_inventory", lambda *a: None)
    monkeypatch.setattr(contract, "_read", lambda r, workspace: frozen_jobs[r["path"]])
    monkeypatch.setattr(original42, "require_session", lambda *a, **k: {})
    monkeypatch.setattr(original42, "require_binding", lambda *a, **k: (binding, None, inv))
    monkeypatch.setattr(original42, "require_native_pool_account_storage", lambda *a: None)
    monkeypatch.setattr(original42, "account_identity", lambda adapter, targets, details, **k:
        deepcopy(actual_by_scenario[(adapter.direction, k["cost"], k["delay"])]))
    def forbidden_register(*a, **k):
        registrations.append(True)
        raise AssertionError("registration should not be entered")
    monkeypatch.setattr(original42, "register_campaign", forbidden_register)
    with pytest.raises(EvidenceError, match="actual prepared original role differs"):
        original42.register_and_execute42_pool(
            ledger, plan_ref=ref("plan"), workload_ref=ref("workload"),
            account_root="//fnos/backtesting_archive/fake-only/cache",
            prepared_by_direction=prepared,
            cache=SimpleNamespace(root=Path("//fnos/backtesting_archive/fake-only/cache")),
            events=None, Root_money_authorized=True)
    assert registrations == []
