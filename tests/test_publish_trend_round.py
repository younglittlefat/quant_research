"""Registration/projection checks only: no monetary replay or central writes."""

from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from ops.backtest_service import publish_trend_round as publisher
from quant_research.core.experiment import canonical_hash


def experiment(item='TS63-01'):
    return {'item_id': item, 'lane': 'trend_following', 'round_number': 63,
            'mechanism': 'relative turnover', 'hypothesis': 'surprise matters',
            'falsifier': 'same as parent', 'formula': 'positive volume weighted return',
            'formula_key': item, 'sources': ['quotes'], 'timing': 'close then next session',
            'universe': 'seven ETFs', 'comparison': 'parent and no weighting',
            'historical_delta': 'relative to prior amount', 'holding_sessions': 20,
            'minimum_effect': 0., 'max_volatility_increment': 1.,
            'max_drawdown_increment': 1.}


def mandate():
    return {'lane': 'trend_following', 'purpose': 'research', 'target': 'Base20',
            'benchmarks': {'Base20': {'function': 'prepare_provider', 'config': {'role': 'family_mix'}}},
            'execution': {'initial_cash': 100000, 'cost_multiple': 1., 'delay_sessions': 1,
                          'stress_cost_multiple': 2., 'stress_delay_sessions': 2},
            'constraints': {'assets': ['a'], 'max_gross': 1., 'holding_sessions': [20, 20]}}


def test_item_jobs_only_include_own_candidate_and_controls():
    jobs = publisher._jobs(['low_parent', 'low_no_selection'])
    assert len(jobs) == 24
    assert {name for name, *_ in jobs} == {
        *(f'candidate:{scenario}' for scenario in publisher.SCENARIOS),
        *(f'control:{role}:{scenario}' for role in
          publisher.COMMON_ROLES | {'low_parent', 'low_no_selection'}
          for scenario in publisher.SCENARIOS)}
    assert not any('turnover_unweighted' in name or 'candidate_03' in name for name, *_ in jobs)
    assert all(not withdrawal for *_, withdrawal in jobs)


def test_native_plan_binds_exact_base_and_scenarios():
    m = mandate()
    state = {'active_version': 1, 'versions': [{}, {'sha256': 'a' * 64, 'mandate': m}]}
    task = {'round_number': 63, 'completion_contract': {'implementation_checks': True}}
    account = SimpleNamespace(initial_cash=100000, sessions=[SimpleNamespace(date=lambda: '2020-01-02'),
                                                            SimpleNamespace(date=lambda: '2020-01-03')],
                              account_tables=('daily_equity',), sources={'q': 'one'})
    base = SimpleNamespace(sources={'q': 'one', 'native_config': 'two'})
    definition = {'constraints': m['constraints'], 'classifications': {'ALT-01': 'variant'},
                  'candidates': {'ALT-01': 'candidate',
                                 **{f'ALT-{i:02d}': f'candidate_{i:02d}' for i in range(2, 7)}},
                  'roles': {'candidate': {'mechanism': 'turnover_surprise'}}}
    service = {'trial_id': 'suite', 'definition_sha256': 'b' * 64, 'build_sha256': 'c' * 64}
    plan = publisher._campaign_plan(task, state, m, definition, experiment('ALT-01'), 'candidate',
                                    ['turnover_unweighted'], account, base, {'code': 'd' * 64}, service)
    assert len(plan['account_jobs']) == 21
    assert plan['delivery_contract']['base_provider'] == m['benchmarks']['Base20']
    assert plan['delivery_contract']['implementation_checks'] is True
    assert plan['role_source_identities']['family_mix'] == base.sources
    assert plan['signed_suite']['candidate_role'] == 'candidate'
    assert plan['comparison_protocol'] == 'descriptive_comparison_v1'
    assert plan['statistical_plan']['holm_family'] == 6


def test_base_preparation_is_reused_only_for_identical_family_identity():
    provider = {'function': 'prepare_provider', 'config': {'role': 'family_mix'}}
    binding = {'base_provider': provider, 'sessions': ['2020-01-02', '2020-01-03']}
    family = {'identity': {'sources': {'raw': 'x'}, 'cost': 1., 'computation_files': {'service': 'a'}},
              'account_id': 'account'}
    first = {'control:family_mix:' + scenario: family for scenario in publisher.SCENARIOS}
    prepared_identity = {'sources': {'raw': 'x'}, 'cost': 1.,
                         'computation_files': {'provider': canonical_hash(provider)}}
    proof = (binding, first, {'base:candidate:' + scenario: prepared_identity
                              for scenario in publisher.SCENARIOS}, canonical_hash(provider))
    bases, aliases = publisher._reuse_base_proof(proof, {'delivery_contract': binding}, dict(first))
    assert set(bases) == {'base:candidate:' + scenario for scenario in publisher.SCENARIOS}
    assert all(aliases[name]['prepared_identity'] is prepared_identity for name in aliases)
    changed = dict(first)
    changed['control:family_mix:cost'] = {**family, 'account_id': 'other'}
    with pytest.raises(Exception, match='trend_reused_base_identity_differs'):
        publisher._reuse_base_proof(proof, {'delivery_contract': binding}, changed)


def test_service_inventory_requires_all_eight_admitted_cohorts(tmp_path):
    plans = tmp_path / 'plans'
    plans.mkdir()
    for cohort in publisher.COHORT_ORDER:
        trial = 'suite-' + cohort
        value = {'runner': 'trend_round', 'task_id': 'active-run', 'trial_id': trial,
                 'definition_sha256': 'b' * 64, 'build_sha256': 'c' * 64,
                 'execution': {'candidate': 'TS63-batch', 'cohort': cohort,
                               'runtime_ref': {'sha256': 'a' * 64},
                               'definition_ref': {'sha256': 'b' * 64},
                               'initial_cash': 100000, 'opening_policy': publisher.POLICY}}
        (plans / publisher.plan_filename(trial, 'b' * 64)).write_text(json.dumps(value))
    found = publisher._service_plans(tmp_path, 'active-run', 'a' * 64, 'b' * 64, 'TS63-batch')
    assert set(found) == set(publisher.COHORT_ORDER)
    (plans / publisher.plan_filename('suite-continuous', 'b' * 64)).unlink()
    with pytest.raises(Exception, match='trend_service_cohorts_incomplete'):
        publisher._service_plans(tmp_path, 'active-run', 'a' * 64, 'b' * 64, 'TS63-batch')


def test_freeze_registers_plan_before_its_workload(tmp_path, monkeypatch):
    rows, comparisons, steps = [], [], []
    for item in ('TS63-01', 'TS63-02'):
        root = tmp_path / item
        plan = {'item': item}
        rows.append({'cohort': 'continuous', 'item_id': item, 'plan': plan,
                     'workload': {'result_path': str(root / 'items' / item / 'result.json')},
                     'plan_path': root / 'plan.json',
                     'workload_path': root / 'items' / item / 'workload.json',
                     'account_root': tmp_path / '_accounts'})

    def registered_plan(ledger, *, plan_ref):
        path = Path(plan_ref['path'])
        assert path.is_file() and not (path.parent / 'items').exists()
        steps.append('plan')

    def registered_comparison(ledger, *, plan_ref, workload_ref, account_root):
        item = json.loads(Path(workload_ref['path']).read_text())['result_path']
        item = Path(item).parent.name
        comparisons.append({'comparison_id': 'campaign:' + canonical_hash(json.loads(Path(plan_ref['path']).read_text()))
                         + ':' + item})
        steps.append('comparison')

    monkeypatch.setattr(publisher, 'register_campaign', registered_plan)
    monkeypatch.setattr(publisher, 'register_campaign_comparison', registered_comparison)
    monkeypatch.setattr(publisher, 'load_session', lambda *a, **k: ({'comparisons': comparisons}, None, None))
    output = publisher.freeze(object(), rows, apply=True)
    assert steps == ['plan', 'comparison', 'plan', 'comparison']
    assert output['comparisons'] == 2
    assert not (tmp_path / '_accounts').exists()


def test_signed_suite_rejects_missing_role_before_archive_access(monkeypatch):
    plan = {'trial_id': 'suite', 'definition_sha256': 'a' * 64, 'build_sha256': 'b' * 64,
            'accounts': [{'role': f'role_{i}', 'cohort': 'continuous', 'scenario': scenario}
                         for i in range(18) for scenario in publisher.SCENARIOS]}
    manifest = {'environment': 'engineering', 'run_id': 'r' * 32, 'trial_id': 'suite',
                'definition_sha256': 'a' * 64, 'plan_sha256': canonical_hash(plan),
                'build_sha256': 'b' * 64, 'artifact_ref': {'sha256': 'c' * 64, 'bytes': 1},
                'accounts': [{**row, 'computation_id': 'd' * 64, 'evidence': []}
                             for row in plan['accounts'][:-1]]}
    proof = {'verified_accounts': 54, 'scope': 'engineering', 'run_id': 'r' * 32,
             'trial_id': 'suite', 'artifact': manifest['artifact_ref']}
    replies = [(b'{}', proof), (b'{}', {'manifest': manifest})]
    monkeypatch.setattr(publisher, '_client', lambda *args: replies.pop(0))
    with pytest.raises(Exception, match='trend_signed_suite_incomplete'):
        publisher._service_receipt('engineering', plan, 'r' * 32, object(), {})


def test_projection_preserves_signed_manifest_bytes(tmp_path):
    raw = b'{"identity":{"example":1},"audit":{"status":"passed"},"tables":{}}\n'
    digest = sha256(raw).hexdigest()
    source = tmp_path / 'source'
    source.write_bytes(raw)
    bundle = {'files': {'accounts/' + 'a' * 64 + '/manifest.json':
                        {'sha256': digest, 'byte_size': len(raw)}}}
    archive = SimpleNamespace(resolve_many=lambda sizes, expected_sizes: {digest: source})
    archived = []
    production = SimpleNamespace(freeze_tree=lambda root: archived.append(root))
    root = tmp_path / 'projection'
    publisher._project_original(archive, production, bundle, root)
    publisher._project_original(archive, production, bundle, root)
    assert (root / next(iter(bundle['files']))).read_bytes() == raw
    assert archived == [root, root]
