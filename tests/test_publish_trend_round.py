"""Registration/projection checks only: no monetary replay or central writes."""

from contextlib import nullcontext
from hashlib import sha256
import json
from pathlib import Path
import sys
from threading import Barrier, Lock, get_ident
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from ops.backtest_service import publish_trend_round as publisher
from quant_research.core.experiment import canonical_hash, EvidenceError
from quant_research_backtest_service.protocol import ServiceError


@pytest.mark.parametrize('flat', [True, False])
def test_rolling_extrema_match_every_original_window_across_leap_days(flat):
    dates = pd.bdate_range('2019-02-20', '2023-03-02').delete([7, 11, 713])
    rng = np.random.default_rng(22)
    daily = pd.Series(np.zeros(len(dates)) if flat else rng.normal(0, .012, len(dates)), index=dates)
    for months in (12, 36):
        expected = []
        for end in dates:
            cutoff = end - pd.DateOffset(months=months)
            if cutoff >= dates[0]:
                window = daily[(dates > cutoff) & (dates <= end)]
                expected.append(dict(start=str(window.index[0].date()), end=str(end.date()),
                                     **publisher.metrics(window)))
        result = publisher._review_rolling(daily, months)
        assert result['windows'] == len(expected)
        assert result['latest'] == expected[-1]
        assert result['best_annual_return'] == max(expected, key=lambda r: r['annual_return'])
        assert result['worst_annual_return'] == min(expected, key=lambda r: r['annual_return'])
        assert result['deepest_drawdown'] == min(expected, key=lambda r: r['max_drawdown'])


@pytest.mark.parametrize('fault', [None, 'changed_head', 'early_workload', 'changed_input'])
def test_signed_plan_batch_has_one_durable_boundary(tmp_path, monkeypatch, fault):
    from copy import deepcopy
    from quant_research.continuity import session

    mandate = {'lane': 'trend_following', 'efficiency_policy': {'execution_mode': 'signed_service_batch_v1'}}
    initial = {'scope': 'research', 'status': 'active', 'lane': 'trend_following', 'campaigns': []}
    calls, saved = [], []

    def status():
        calls.append(1)
        return {'state': {}, 'sha256': 'different' if fault == 'changed_head' and len(calls) > 1 else 'head'}

    ledger = SimpleNamespace(workspace=tmp_path, store=None, status=status, mandate=lambda state: mandate)
    monkeypatch.setattr(session, 'load_session', lambda *a, **kw: (deepcopy(initial), tmp_path/'state', 'initial'))
    monkeypatch.setattr(session, '_save', lambda ledger, body, path, *, expected: saved.append((body, expected)))
    refs = []
    for number in range(2):
        path = tmp_path / str(number) / 'plan.json'
        path.parent.mkdir()
        path.write_text(json.dumps({'lane': 'trend_following', 'experiments': [number]}))
        refs.append(session.reference(path))
    original = session._register_plan

    def admit(*args):
        result = original(*args)
        if args[-1] == refs[-1]:
            if fault == 'early_workload':
                source = tmp_path/'0/items/item/workload.json'
                source.parent.mkdir(parents=True)
                source.write_text('{}')
            elif fault == 'changed_input':
                Path(refs[0]['path']).write_text('{}')
        return result

    monkeypatch.setattr(session, '_register_plan', admit)
    if fault:
        with pytest.raises(EvidenceError):
            session.register_signed_campaign_batch(ledger, plan_refs=refs)
        assert not saved
    else:
        session.register_signed_campaign_batch(ledger, plan_refs=refs)
        assert len(saved) == 1 and saved[0][1] == 'initial'
        assert [entry['plan_ref'] for entry in saved[0][0]['campaigns']] == refs


@pytest.mark.parametrize('already_registered', [False, True])
def test_revised_review_preserves_first_bytes_and_links_only_a_saved_previous_ref(
        tmp_path, monkeypatch, already_registered):
    ledger = SimpleNamespace(workspace=tmp_path, store=None)
    plan = {'classification': 'variant'}
    cid = 'campaign:' + canonical_hash(plan) + ':TS-02'
    envelope = tmp_path/'envelope.json'
    envelope.write_text('{}')
    result = tmp_path/'result.json'
    result.write_text(json.dumps({'signed_service': {'envelope_ref': publisher.reference(envelope)}}))
    source = [{'plan': plan, 'item_id': 'TS-02', 'cohort': 'continuous',
               'workload': {'result_path': str(result)}}]
    analyses = {cid: {'classification': 'variant', **dict.fromkeys(publisher.ANALYSIS_FIELDS, 'analysis')}}
    original = tmp_path/'economic-review.json'
    original.write_text(json.dumps({'comparison_id': cid, 'complete': False}))
    previous = publisher.reference(original)
    registered = []
    task = {'deliveries': ([{'comparison_id': cid, 'economic_review_ref': previous}]
                           if already_registered else []), 'delivery_review_revisions': []}

    def rebuilt(_ledger, *, reviews):
        path = reviews[0]['output']
        path.write_text(json.dumps({'comparison_id': cid, 'complete': True}))
        return [publisher.reference(path)]

    monkeypatch.setattr(publisher, '_archive_files', lambda *_: None)
    monkeypatch.setattr(publisher, 'economic_reviews', rebuilt)
    monkeypatch.setattr(publisher, 'load_session',
                        lambda _ledger, **_kwargs: (task, None, None))
    monkeypatch.setattr(publisher, 'record_deliveries', lambda _, *, deliveries: registered.extend(deliveries))
    with pytest.raises(Exception, match='trend_existing_evidence_differs'):
        publisher.publish(ledger, source, analyses, apply=True)
    assert not registered and publisher.reference(original) == previous
    publisher.publish(ledger, source, analyses, apply=True, previous_reviews={cid: previous})
    assert registered[0].get('previous_economic_review_ref') == (previous if already_registered else None)
    assert publisher.reference(original) == previous
    revision = registered[0]['economic_review_ref']
    assert Path(revision['path']).name == f"economic-review-after-{previous['sha256']}.json"
    assert json.loads(Path(revision['path']).read_bytes())['complete']
    assert not list(tmp_path.glob('.economic-reviews-*'))
    task['deliveries'] = [{'comparison_id': cid, 'economic_review_ref': revision}]
    if already_registered:
        task['delivery_review_revisions'] = [{
            'comparison_id': cid, 'previous_economic_review_ref': previous,
            'economic_review_ref': revision}]
    registered.clear()
    publisher.publish(ledger, source, analyses, apply=True, previous_reviews={cid: previous})
    assert registered[0]['economic_review_ref'] == revision
    assert registered[0].get('previous_economic_review_ref') == (previous if already_registered else None)

    task['deliveries'][0]['economic_review_ref'] = {'path': 'wrong', 'sha256': '0' * 64}
    with pytest.raises(ServiceError, match='trend_previous_review_receipt_differs'):
        publisher.publish(ledger, source, analyses, apply=True, previous_reviews={cid: previous})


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
    definition.update(freeze_ts='2026-12-08T00:00:00+00:00', prior_results_visible=[])
    plan = publisher._campaign_plan(task, state, m, definition, experiment('ALT-01'), 'candidate',
                                    ['turnover_unweighted'], account, base, {'code': 'd' * 64}, service)
    assert publisher.frozen_visibility(plan) == dict(freeze_ts=definition['freeze_ts'], prior_results_visible=[])
    row = dict(plan=plan, item_id="ALT-01", spec={"comparison_id": "one"},
               workload={"native_accounts": {}, "base_equivalences": {}})
    projected = publisher._projected_result(row, {"manifest": {"evaluation": {}}}, {})
    assert publisher.frozen_visibility(projected) == publisher.frozen_visibility(plan)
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


def test_publish_action_uses_frozen_rows_without_forming_targets(tmp_path, monkeypatch):
    release = tmp_path / 'release'
    release.mkdir()
    (release / 'installation.json').write_text('{"environment":"engineering","archive_root":"scratch","store_prefix":"qr_test_"}')
    folder = tmp_path / 'quant_research' / 'research' / 'round'
    folder.mkdir(parents=True)
    analysis = tmp_path / 'analysis.json'
    analysis.write_text('{}')
    seen = []
    monkeypatch.setattr(publisher, 'CentralStore', lambda **kwargs: SimpleNamespace(archive_root=tmp_path))
    monkeypatch.setattr(publisher, 'MySQLResearchLedger', lambda *args, **kwargs: object())
    monkeypatch.setattr(publisher, 'prepare_freeze', lambda *args: pytest.fail('publish re-formed targets'))
    monkeypatch.setattr(publisher, '_publish_frozen_rows', lambda *args: ['registered'])
    monkeypatch.setattr(publisher, 'publish', lambda ledger, rows, analyses, *, apply:
                        seen.append((rows, analyses, apply)) or {'reviews': 1})
    monkeypatch.setattr(sys, 'argv', ['publish_trend_round', 'publish', '--folder', str(folder),
                        '--release', str(release), '--runtime', str(tmp_path / 'runtime.json'),
                        '--definition', str(tmp_path / 'definition.json'), '--analysis', str(analysis)])
    publisher.main()
    assert seen == [(['registered'], {}, False)]


def test_collect_action_uses_preregistered_rows_before_results_exist(tmp_path, monkeypatch):
    release = tmp_path / 'release'
    release.mkdir()
    (release / 'installation.json').write_text('{"environment":"engineering","archive_root":"scratch","store_prefix":"qr_test_"}')
    folder = tmp_path / 'quant_research' / 'research' / 'round'
    folder.mkdir(parents=True)
    runs = tmp_path / 'runs.json'
    runs.write_text('{}')
    monkeypatch.setattr(publisher, 'CentralStore', lambda **kwargs: SimpleNamespace(archive_root=tmp_path))
    monkeypatch.setattr(publisher, 'MySQLResearchLedger', lambda *args, **kwargs: object())
    monkeypatch.setattr(publisher, 'prepare_freeze', lambda *args: pytest.fail('collect re-formed targets'))
    checked = []
    def frozen(*args, for_collect):
        checked.append(for_collect)
        return ['registered']
    monkeypatch.setattr(publisher, '_publish_frozen_rows', frozen)
    monkeypatch.setattr(publisher, 'collect', lambda _, __, ___, rows, *args, **kwargs: rows)
    monkeypatch.setattr(sys, 'argv', ['publish_trend_round', 'collect', '--folder', str(folder),
                        '--release', str(release), '--runtime', str(tmp_path / 'runtime.json'),
                        '--definition', str(tmp_path / 'definition.json'), '--runs', str(runs),
                        '--instance', 'test'])
    publisher.main()
    assert checked == [True]


def test_review_finds_named_completed_task_without_active_pointer(tmp_path, monkeypatch):
    task_id = 'research-' + '1' * 32
    folder = tmp_path / task_id / 'round75' / 'native-comparisons'
    record = {'run_id': task_id, 'scope': 'research', 'lane': publisher.LANE, 'status': 'completed',
              'comparisons': [{'kind': 'campaign', 'account_root': str(folder / 'continuous' / '_accounts')}]}
    def central_get(kind, key):
        assert (kind, key) == ('research_session', publisher.LANE + '/' + task_id)
        return record, canonical_hash(record)
    ledger = SimpleNamespace(workspace=tmp_path, store=SimpleNamespace(get=central_get))
    monkeypatch.setattr(publisher, 'load_session', lambda *args, **kwargs: pytest.fail('used current pointer'))
    assert publisher._task_review_folder(ledger, task_id, tmp_path) == (record, folder)
    record['comparisons'][0]['account_root'] = str(tmp_path / 'another-task' / 'continuous' / '_accounts')
    with pytest.raises(Exception, match='trend_review_task_evidence_root_differs'):
        publisher._task_review_folder(ledger, task_id, tmp_path)


def test_registered_spec_rejects_replaced_workload(tmp_path, monkeypatch):
    plan = tmp_path / 'plan.json'
    workload = tmp_path / 'workload.json'
    plan.write_text('{}')
    workload.write_text('{}')
    cid = 'campaign:' + canonical_hash({}) + ':case'
    spec = {'comparison_id': cid, 'plan_ref': publisher.reference(plan),
            'workload_ref': publisher.reference(workload)}
    row = {'plan': {}, 'item_id': 'case', 'plan_path': plan, 'workload_path': workload,
           'account_root': tmp_path, 'spec': spec}
    task = {'comparisons': [spec]}
    monkeypatch.setattr(publisher, 'comparison_spec', lambda *args: spec)
    assert publisher._registered_spec({}, task, row, tmp_path) == spec
    workload.write_text('{"changed":true}')
    with pytest.raises(Exception, match='trend_round_registered_comparison_changed'):
        publisher._registered_spec({}, task, row, tmp_path)


@pytest.mark.parametrize('for_collect', [False, True], ids=['publish', 'collect'])
@pytest.mark.parametrize('rust', [False, True], ids=['legacy', 'rust'])
def test_publish_frozen_rows_checks_sources_and_inventory(tmp_path, monkeypatch, for_collect, rust):
    cohort = 'continuous'
    monkeypatch.setattr(publisher, 'COHORT_ORDER', (cohort,))
    candidates = {f'X{i}': f'candidate_{i}' for i in range(1, 6)}
    controls = {item: [] for item in candidates}
    objects = {}
    def stored(raw):
        ref = {'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}
        objects[ref['sha256']] = raw
        return ref
    sources = {name: stored(name.encode()) for name in
               ('quotes', 'events', 'calendar', 'event_proofs', 'extra_declared_source')}
    runtime = {'initial_cash': 100000, 'sources': sources}
    runtime_path = tmp_path / 'runtime.json'
    runtime_path.write_text(json.dumps(runtime))
    runtime_ref = stored(runtime_path.read_bytes())
    constraints = {'assets': ['ETF']}
    definition = {'candidate_id': 'suite', 'initial_cash': 100000, 'source_identity': canonical_hash(runtime),
                  'constraints': constraints, 'candidates': candidates, 'controls': controls,
                  'roles': {role: {} for role in candidates.values()},
                  'experiments': {role: {'item_id': item} for item, role in candidates.items()},
                  'classifications': {item: 'new' for item in candidates}}
    definition_path = tmp_path / 'definition.json'
    definition_path.write_text(json.dumps(definition))
    definition_ref = stored(definition_path.read_bytes())
    execution = {'schema': 'trend_round_v1', 'cohort': cohort, 'runtime_ref': runtime_ref,
                 'definition_ref': definition_ref}
    plan = {'runner': 'trend_round', 'execution': execution, 'accounts': publisher.matrix(execution, definition)}
    approved = {cohort: plan}
    module = 'quant_research_signal_runtime.trend_spiral'
    source = tmp_path / 'src' / 'quant_research_signal_runtime' / 'trend_spiral.py'
    source.parent.mkdir(parents=True)
    source.write_bytes(b'original formation source\n')
    files = {module: publisher.file_hash(source)}
    if rust:
        bindings = []
        for cell in plan['accounts']:
            identity = {'computation_files': dict(files), **cell}
            bindings.append({**cell, 'account_identity': {'identity': identity, 'account_id': canonical_hash(identity)}})
        plan.update(runner='historical', execution={'schema': 'qr-cash-orders-v1', 'formation_contract': 'trend_round',
                                                    'source_execution': execution, 'accounts': bindings,
                                                    'admission_ref': {'sha256': 'a' * 64}})
    provider = {'function': 'prepare_provider', 'entrypoint': {'sha256': files[module]},
                'config': {'role': 'family_mix', 'runtime_ref': runtime_ref, 'definition_ref': definition_ref}}
    mandate = {'constraints': constraints, 'benchmarks': {'Base': provider}}
    version = {'mandate': mandate, 'sha256': 'm' * 64}
    state = {'active_version': 0, 'versions': [version]}
    task = {'status': 'active', 'scope': 'research', 'lane': publisher.LANE,
            'run_id': 'run', 'round_number': 66}
    ledger = SimpleNamespace(workspace=tmp_path, status=lambda: {'state': state})
    settings = dict.fromkeys(('environment', 'store_prefix', 'archive_root', 'build_sha256',
                              'key_id', 'public_key_hex'), 'same')
    transport = {**settings, 'task_id': 'run'}
    rows = [{'cohort': cohort, 'item_id': item, 'registered_service_plan': approved[cohort],
             'plan': {'round_number': 66, 'experiments': [definition['experiments'][role]],
                      'classification': 'new', 'code_files': files,
                      'signed_suite': {'candidate_role': role, 'plan_sha256': canonical_hash(approved[cohort])},
                      'delivery_contract': {'version': 0, 'mandate_sha256': version['sha256'],
                                            'base_provider': provider}},
             'workload': {'computation_files': files}, 'spec': {'item_id': item}}
            for item, role in candidates.items()]
    reads = []
    def resolve_many(sizes, *, expected_sizes, io_workers):
        assert sizes == expected_sizes and io_workers == 1
        reads.append(set(sizes))
        for digest, size in sizes.items():
            raw = objects[digest]
            assert len(raw) == size and sha256(raw).hexdigest() == digest
    archive = SimpleNamespace(resolve_many=resolve_many)
    monkeypatch.setattr(publisher, 'load_session', lambda *args, **kwargs: (task, None, None))
    monkeypatch.setattr(publisher, '_frozen_review_rows', lambda *args, **kwargs: (rows, mandate, transport, approved))
    monkeypatch.setattr(publisher, '_registered_rows', publisher._frozen_review_rows)
    monkeypatch.setattr(publisher, 'computation_files', lambda: {module: publisher.file_hash(source)})
    monkeypatch.setattr(publisher, '_service_plans', lambda *args: approved)
    monkeypatch.setattr(publisher, 'suite_roles', lambda *args: (candidates, controls))
    from quant_research.continuity import provider_binding
    monkeypatch.setattr(provider_binding, '_signed_service_spec', lambda *args: (cohort,))

    def validate():
        return publisher._publish_frozen_rows(ledger, archive, tmp_path, runtime_path, definition_path,
                                              tmp_path, settings, for_collect=for_collect)

    if rust:
        source.write_bytes(b'next round source\n')
    assert validate() == rows
    assert reads == [set(objects)]  # Both execution roots and every declared source are read back.
    for ref in (runtime_ref, definition_ref, sources['extra_declared_source']):
        original = objects[ref['sha256']]
        objects[ref['sha256']] = original + b'x'
        with pytest.raises(AssertionError):
            validate()
        objects[ref['sha256']] = original
    if rust:
        account = bindings[-1]['account_identity']
        graph = account['identity']['computation_files']
        graph[module] = 'f' * 64
        # Keep that account's self-hash and each row's plan hash consistent so
        # the source inventory comparison itself must reject the mismatch.
        account['account_id'] = canonical_hash(account['identity'])
        for row in rows:
            row['plan']['signed_suite']['plan_sha256'] = canonical_hash(plan)
        with pytest.raises(ServiceError, match='trend_release_formation_sources_differ'):
            validate()
        graph[module] = files[module]
        account['account_id'] = canonical_hash(account['identity'])
        for row in rows:
            row['plan']['signed_suite']['plan_sha256'] = canonical_hash(plan)
        for section, field in (('plan', 'code_files'), ('workload', 'computation_files')):
            rows[-1][section][field] = {module: 'f' * 64}
            with pytest.raises(ServiceError, match='trend_publish_registered_plan_differs_from_frozen_definition'):
                validate()
            rows[-1][section][field] = files
    else:
        source.write_bytes(b'next round source\n')
        with pytest.raises(ServiceError, match='trend_publish_registered_plan_differs_from_frozen_definition'):
            validate()
        source.write_bytes(b'original formation source\n')
    rows.pop()
    with pytest.raises(Exception, match='trend_publish_candidate_inventory_differs'):
        validate()


@pytest.mark.parametrize('fault', [None, 'interrupted', 'cas', 'source'])
def test_freeze_registers_plan_before_its_workload(tmp_path, monkeypatch, fault):
    rows, steps, connections, transactions = [], [], [], []
    for item in ('TS63-01', 'TS63-02'):
        root = tmp_path / item
        plan = {'item': item}
        rows.append({'cohort': 'continuous', 'item_id': item, 'plan': plan,
                     'workload': {'result_path': str(root / 'items' / item / 'result.json')},
                     'plan_path': root / 'plan.json',
                     'workload_path': root / 'items' / item / 'workload.json',
                     'account_root': tmp_path / '_accounts'})

    source = tmp_path / 'source.json'
    source.write_bytes(b'{}')
    source_ref = publisher.reference(source)
    task = {'campaigns': [], 'comparisons': []}
    revision = canonical_hash(task)

    class Connection:
        def cursor(self):
            return nullcontext(self)

        def execute(self, sql, values):
            assert sql.endswith('FOR UPDATE')

        def fetchone(self):
            return (revision,)

        def commit(self):
            transactions.append('commit')

        def rollback(self):
            transactions.append('rollback')

        def close(self):
            pass

    def connect():
        connection = Connection()
        connections.append(connection)
        return connection

    store = publisher.CentralStore(connect=connect, archive_root=tmp_path)
    ledger = SimpleNamespace(store=store, workspace=tmp_path, status=lambda: {'state': {}})

    def put(cursor, kind, key, body):
        nonlocal task, revision
        task = body
        revision = canonical_hash(task)
        return revision

    monkeypatch.setattr(store, '_put', put)  # Keep the real CentralStore CAS check.

    def registered_plan(ledger, *, plan_ref):
        path = Path(plan_ref['path'])
        if plan_ref not in task['campaigns']:
            assert path.is_file() and not (path.parent / 'items').exists()
            ledger.store.put('research_session', 'trend', {
                **task, 'campaigns': [*task['campaigns'], plan_ref]}, expected=revision)
            steps.append('plan')

    def registered_comparison(ledger, *, plan_ref, workload_ref, account_root):
        nonlocal task, revision
        assert plan_ref in task['campaigns']
        workload = publisher.read_json(publisher.verify_ref(workload_ref, tmp_path))
        item = Path(workload['result_path']).parent.name
        plan = publisher.read_json(publisher.verify_ref(plan_ref, tmp_path))
        comparison = {'comparison_id': 'campaign:' + canonical_hash(plan) + ':' + item}
        expected = revision
        if item == 'TS63-02':
            if fault == 'interrupted':
                raise OSError('interrupted after freezing the workload')
            if fault == 'cas':
                task = {**task, 'concurrent_update': True}
                revision = canonical_hash(task)
            if fault == 'source':
                source.write_bytes(b'{"changed":true}')
        publisher.verify_ref(source_ref, tmp_path)
        if comparison not in task['comparisons']:
            ledger.store.put('research_session', 'trend', {
                **task, 'comparisons': [*task['comparisons'], comparison]}, expected=expected)
            steps.append('comparison')
        return {**comparison, 'accounts': {}, 'pairs': {}}

    monkeypatch.setattr(publisher, 'register_campaign', registered_plan)
    monkeypatch.setattr(publisher, 'register_campaign_comparison', registered_comparison)
    monkeypatch.setattr(publisher, 'load_session', lambda *a, **k: (task, None, None))
    expected = publisher.freeze(ledger, rows, apply=False)
    assert not connections and not steps
    cas_conflict = fault == 'cas'
    if fault is not None:
        error, match = {
            'interrupted': (OSError, 'interrupted after freezing'),
            'cas': (EvidenceError, 'publication head changed'),
            'source': (EvidenceError, 'local evidence missing or changed'),
        }[fault]
        with pytest.raises(error, match=match):
            publisher.freeze(ledger, rows, apply=True)
        assert len(connections) == 1 and not store.batch_connections_active
        assert steps == ['plan', 'comparison', 'plan']
        assert transactions == ['commit'] * 3 + (['rollback'] if cas_conflict else [])
        assert len(task['campaigns']) == 2 and len(task['comparisons']) == 1
        frozen_bytes = {row[key]: row[key].read_bytes() for row in rows
                        for key in ('plan_path', 'workload_path')}
        if cas_conflict:
            assert task['concurrent_update'] is True
        else:
            source.write_bytes(b'{}')
        fault = None
    else:
        frozen_bytes = {}
    output = publisher.freeze(ledger, rows, apply=True)
    assert steps == ['plan', 'comparison', 'plan', 'comparison']
    assert output == expected
    assert task.get('concurrent_update', False) is cas_conflict
    assert transactions.count('commit') == 4
    assert len(connections) == (2 if frozen_bytes else 1) and not store.batch_connections_active
    assert all(path.read_bytes() == before for path, before in frozen_bytes.items())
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
    def result_only(instance, build, action, run):
        assert action == 'result'
        envelope = {'manifest': manifest}
        return publisher.canonical_bytes(envelope), envelope
    monkeypatch.setattr(publisher, '_client', result_only)
    with pytest.raises(Exception, match='trend_signed_suite_incomplete'):
        publisher._service_receipt('engineering', plan, 'r' * 32, object(), {})


@pytest.fixture
def signed_projection(tmp_path, monkeypatch):
    raw = b'{"identity":{"example":1},"audit":{"status":"passed"},"tables":{}}\n'
    payloads = {f'accounts/{i // 2}/{i}.json': raw.replace(b':1', f':{i % 2}'.encode())
                for i in range(8)}
    files, sources = {}, {}
    for name, content in payloads.items():
        digest = sha256(content).hexdigest()
        source = tmp_path / digest
        source.write_bytes(content)
        sources[digest] = source
        files[name] = {'sha256': digest, 'byte_size': len(content)}

    def resolve_many(digests, expected_sizes):
        assert set(digests) == set(sources) and expected_sizes == {
            ref['sha256']: ref['byte_size'] for ref in files.values()}
        return sources

    archive = SimpleNamespace(resolve_many=resolve_many)
    production = publisher.CentralStore(archive_root=tmp_path / 'archive')
    archived = []
    caller = get_ident()

    def register_objects(objects):
        assert get_ident() == caller
        archived.append(list(objects))

    monkeypatch.setattr(production, 'register_objects', register_objects)
    root = tmp_path / 'projection'
    return SimpleNamespace(archive=archive, production=production, bundle={'files': files},
                           root=root, payloads=payloads, archived=archived, sources=sources)


def test_projection_preserves_signed_manifest_bytes(signed_projection, monkeypatch):
    case = signed_projection
    copier = publisher.shutil.copyfileobj
    barrier, lock = Barrier(4), Lock()
    active, peak, copies = 0, 0, 0

    def copy_together(source, destination):
        nonlocal active, peak, copies
        if Path(source.name) not in case.sources.values():
            return copier(source, destination)
        with lock:
            active += 1
            peak = max(active, peak)
            copies += 1
        try:
            barrier.wait(timeout=10)
            return copier(source, destination)
        finally:
            with lock:
                active -= 1

    monkeypatch.setattr(publisher.shutil, 'copyfileobj', copy_together)
    publisher._project_original(case.archive, case.production, case.bundle, case.root)
    manifest = (case.root / 'artifact_bundle.json').read_bytes()
    publisher._project_original(case.archive, case.production, case.bundle, case.root)
    assert copies == len(case.payloads) and peak == 4
    assert all((case.root / name).read_bytes() == content for name, content in case.payloads.items())
    assert (case.root / 'artifact_bundle.json').read_bytes() == manifest
    assert len(case.archived) == 2 and case.archived[0] == case.archived[1]
    assert {ref['sha256'] for ref in case.archived[0]} == {*case.sources, sha256(manifest).hexdigest()}


def test_projection_removes_partial_copy_before_retry(signed_projection, monkeypatch):
    case = signed_projection
    copier = publisher.shutil.copyfileobj
    failed_source = next(iter(case.sources.values()))

    def interrupted(source, destination):
        if Path(source.name) == failed_source:
            destination.write(source.read(5))
            raise OSError('interrupted signed copy')
        return copier(source, destination)

    monkeypatch.setattr(publisher.shutil, 'copyfileobj', interrupted)
    with pytest.raises(OSError, match='interrupted signed copy'):
        publisher._project_original(case.archive, case.production, case.bundle, case.root)
    assert not case.archived and not list(case.root.rglob('signed-*'))
    for path in case.root.rglob('*.json'):
        assert path.read_bytes() == case.payloads[path.relative_to(case.root).as_posix()]

    monkeypatch.setattr(publisher.shutil, 'copyfileobj', copier)
    publisher._project_original(case.archive, case.production, case.bundle, case.root)
    assert len(case.archived) == 1
    assert all((case.root / name).read_bytes() == content for name, content in case.payloads.items())


def test_projection_rejects_changed_source_and_preserves_competing_destination(signed_projection, monkeypatch):
    case = signed_projection
    name, content = next(iter(case.payloads.items()))
    source = case.sources[sha256(content).hexdigest()]
    changed = b'x' * len(content)
    source.write_bytes(changed)
    with pytest.raises(ValueError, match='trend_signed_copy_changed'):
        publisher._project_original(case.archive, case.production, case.bundle, case.root)
    assert not case.archived and not list(case.root.rglob('signed-*'))
    source.write_bytes(content)

    target = case.root / name
    publish = Path.rename if publisher.os.name == 'nt' else publisher.os.link

    def publish_with_competing_writer(temporary, destination):
        if destination == target:
            target.write_bytes(changed)
        return publish(temporary, destination)

    owner, method = (Path, 'rename') if publisher.os.name == 'nt' else (publisher.os, 'link')
    monkeypatch.setattr(owner, method, publish_with_competing_writer)
    with pytest.raises(ValueError, match='trend_signed_projection_changed'):
        publisher._project_original(case.archive, case.production, case.bundle, case.root)
    assert target.read_bytes() == changed
    assert not case.archived and not list(case.root.rglob('signed-*'))


def test_review_rolling_and_calendar_sensitivity_use_actual_dates():
    dates = pd.bdate_range('2020-01-02', '2023-02-03')
    daily = pd.Series(np.full(len(dates), .0001), index=dates)
    twelve = publisher._review_rolling(daily, 12)
    thirty_six = publisher._review_rolling(daily, 36)
    assert twelve['status'] == thirty_six['status'] == 'available'
    assert twelve['windows'] > thirty_six['windows'] > 0
    assert twelve['latest']['end'] == str(dates[-1].date())
    sensitivity = publisher._calendar_sensitivity(daily)
    expected = (1.0001 ** len(dates)) ** (365.2425 / (dates[-1] - dates[0]).days) - 1
    assert sensitivity['annual_return'] == pytest.approx(expected)


@pytest.mark.parametrize('absolute_offensive', [False, True])
def test_review_numeric_keeps_stop_routes_separate_from_original_false_qualification(monkeypatch,
                                                                                   absolute_offensive):
    candidates = {f'X{i}': f'candidate_{i}' for i in range(1, 6)}
    controls = {item: [f'control_{i}'] + (['incumbent'] if absolute_offensive else [])
                for i, item in enumerate(candidates, 1)}
    roles = set(candidates.values()) | publisher.COMMON_ROLES | {
        control for values in controls.values() for control in values}
    plan = {'statistical_plan': {'block_sessions': 20, 'bootstrap_draws': 2000,
                                 'seed': 731, 'holm_family': 5},
            'delivery_contract': {'mandate_sha256': 'a' * 64}}
    rows = [{'cohort': cohort, 'item_id': item, 'plan': plan}
            for cohort in publisher.COHORT_ORDER for item in candidates]
    criteria = {'min_annual_return_gap': .01, 'min_stress_return_gap': 0.,
                'max_volatility_increment': 0., 'max_drawdown_increment': 0.,
                'min_sharpe_gap': .1, 'target_power': .8,
                'minimum_effective_interventions': 12}
    mandate = {'target': 'Base20', 'benchmarks': {'Base20': {}}, 'qualification': {'function': 'qualify'},
               'efficiency_policy': {'service_execution_ref': {'sha256': 't' * 64}},
               'criteria': criteria, 'statistics': {'min_sessions': 60, 'block_sessions': 20,
               'bootstrap_draws': 100, 'alpha': .05, 'max_confirmations': 2}}
    monkeypatch.setattr(publisher, '_frozen_qualification', lambda *args: {'sha256': 'q' * 64})

    def cohort_values(group, workspace, transport, service_plan, shared_roles=publisher.COMMON_ROLES, *,
                      include_stress=False):
        assert include_stress is absolute_offensive
        cohort = group[0]['cohort']
        year = 2020 if cohort == 'continuous' else int(cohort[-4:])
        dates = pd.bdate_range(f'{year}-01-02', periods=90 if cohort == 'continuous' else 30)
        daily, audits, books, performance = {}, {}, {}, {}
        for role in roles:
            rate = .0002 if role == 'candidate_1' else (.0001 if role == 'trend58' else 0.)
            for scenario in publisher.SCENARIOS:
                values = pd.Series(np.full(len(dates), rate), index=dates)
                daily[role, scenario] = values
                audits[role, scenario] = {'status': 'passed'}
                performance[f'{role}/{scenario}'] = {'metrics_252': publisher.metrics(values)}
            if role in set(candidates.values()) | {'family_mix'}:
                books[role] = {
                    'daily_equity': pd.DataFrame({'trade_date': dates,
                                                  'daily_return': daily[role, 'normal'].to_numpy()}),
                    'daily_account': pd.DataFrame({'trade_date': dates, 'reported_nav':
                                                   np.full(len(dates), 100000.)}),
                    'positions': pd.DataFrame({'trade_date': dates, 'ts_code': 'ETF',
                                               'market_value': np.full(len(dates), 10000.)}),
                    'fills': pd.DataFrame({'ts_code': pd.Series(dtype=str)}),
                    'execution_contract': pd.DataFrame({'initial_cash': [100000.]})}
        report = {'roles': performance}
        if include_stress:
            report['stress_reference'] = {'roles': {'incumbent': {'status': 'fixture'}}}
        return report, daily, audits, books, candidates, controls

    monkeypatch.setattr(publisher, '_review_cohort', cohort_values)
    study = {'scope': 'continuous_normal', 'annualization_sessions': 252, 'routes': publisher.BASE_STUDY_ROUTES}
    if absolute_offensive:
        study = {'scope': 'continuous_and_independent_annual_normal', 'annualization_sessions': 252,
                 'routes': [publisher.ABSOLUTE_OFFENSIVE_ROUTE],
                 'research_opponent': {'role': 'incumbent', 'item_id': 'TS85-09'}}
    result = publisher.review_numeric(rows, mandate, Path('.'), {},
                                      {cohort: {} for cohort in publisher.COHORT_ORDER},
                                      criteria=study)
    winning = result['candidates']['X1']
    if absolute_offensive:
        assert result['research_opponent'] == study['research_opponent']
        assert not winning['stop_routes']['absolute_offensive_four_thresholds']['passed']
        assert not winning['stop_goal_met']
        assert 'continuous_second_drawdown_episode' in winning
        assert all('incumbent' in year for year in winning['independent_annual'].values())
        assert all('incumbent' in cohort['stress_reference']['roles'] for cohort in result['cohorts'].values())
    else:
        assert winning['stop_routes']['return_plus_2pp_t43_drawdown']['passed'] is True
        assert winning['stop_goal_met'] is True
    assert winning['original_evaluator_continuous_diagnostic']['qualification']['checks']['point_in_time'] is False
    assert winning['original_evaluator_continuous_diagnostic']['status'] == 'blocked_qualification'
    assert winning['original_qualification_annual_diagnostic']['eligible'] is False
    assert winning['scientific_diagnostic_roles']['controls'] == (['control:cash', 'control:control_1'] +
                                                                  (['control:incumbent'] if absolute_offensive else []))
    assert winning['exploratory_holm_five']['adjusted_p'] >= winning['exploratory_holm_five']['raw_p']
    assert result['candidates']['X2']['stop_goal_met'] is False


def test_review_requires_complete_signed_evaluation_and_reads_alias_once(tmp_path, monkeypatch):
    item, candidate, cohort = 'X1', 'candidate_1', 'continuous'
    peers = publisher.COMMON_ROLES | {'direct'}
    jobs = [('candidate:' + scenario, 'candidate', *contract, False)
            for scenario, contract in publisher.SCENARIOS.items()]
    jobs += [(f'control:{peer}:{scenario}', peer, *contract, False)
             for peer in sorted(peers) for scenario, contract in publisher.SCENARIOS.items()]
    inventory, results, signed_accounts = {}, {}, []
    for name, target, _, _, _ in jobs:
        role = candidate if target == 'candidate' else target
        scenario = name.rsplit(':', 1)[-1]
        # Candidate and cash share original bytes; review must not load that book twice.
        identity = {'role': 'cash' if role in (candidate, 'cash') else role,
                    'scenario': scenario}
        aid = canonical_hash(identity)
        inventory[name] = {'account_id': aid, 'identity': identity}
        results[name] = {**inventory[name], 'manifest_sha256': 'm' * 64,
                         'audit': {'status': 'passed'}}
        signed_accounts.append({'role': role, 'cohort': cohort, 'scenario': scenario,
                                'computation_id': aid})
    shared = {'envelope_ref': {'path': str(tmp_path / 'envelope.json'), 'sha256': 'e' * 64},
              'verification_ref': {'path': str(tmp_path / 'verify.json'), 'sha256': 'v' * 64},
              'artifact_bundle_ref': {'path': str(tmp_path / 'bundle.json'), 'sha256': 'b' * 64},
              'service_artifact_ref': {'sha256': 'b' * 64, 'bytes': 2}}
    (tmp_path / 'envelope.json').write_bytes(b'{}')
    plan = {'account_jobs': jobs, 'signed_suite': {'candidate_role': candidate,
            'plan_sha256': 'p' * 64, 'definition_sha256': 'd' * 64},
            'delivery_contract': {'sessions': ['2020-01-02', '2020-01-03']}}
    row = {'cohort': cohort, 'item_id': item, 'account_root': tmp_path,
           'plan': plan, 'workload': {'native_accounts': inventory,
                                    'base_equivalences': {'base:candidate:normal':
                                        {'native_role': 'control:family_mix:normal'}}},
           'result': {'accounts': results,
                      'base_accounts': {'base:candidate:normal': results['control:family_mix:normal']},
                      'signed_service': shared}}
    keys = {f'{role}/{scenario}' for role in peers | {candidate} for scenario in publisher.SCENARIOS}
    evaluation = {'scope': 'trend_following_round', 'cohort': cohort,
                  'candidates': {item: candidate}, 'controls': {item: ['direct']},
                  'period': {'start': '2020-01-02', 'end': '2020-01-03', 'sessions': 2,
                             'initial_cash_cny': 100000, 'annualization_sessions': 252},
                  'comparisons': {item: {f'{peer}/{scenario}': {} for peer in peers
                                         for scenario in publisher.SCENARIOS}},
                  'activity': {key: {} for key in keys},
                  'trend_attribution': {key: {'status': 'unavailable'} for key in keys},
                  'trend_attribution_registry_ref': None,
                  'qualification': {'production_adoption_certified': False,
                                    'live_opening_tradability_certified': False}}
    zero = pd.Series([0., 0.], index=pd.to_datetime(plan['delivery_contract']['sessions']))
    expected_pair = publisher.paired_metrics(zero, zero)
    for pair in evaluation['comparisons'][item]:
        evaluation['comparisons'][item][pair] = expected_pair
    service_plan = {'trial_id': 'trial', 'plan_revision': 1,
                    'definition_sha256': 'd' * 64, 'build_sha256': 'b' * 64,
                    'accounts': [{'role': row['role'], 'cohort': cohort, 'scenario': row['scenario']}
                                 for row in signed_accounts]}
    plan['signed_suite']['plan_sha256'] = canonical_hash(service_plan)
    transport = {'receipt_schema': 'qr-backtest-result-v2', 'task_id': 'task', 'lane': publisher.LANE,
                 'environment': 'engineering', 'build_sha256': 'b' * 64}
    manifest = {'schema': transport['receipt_schema'], 'run_id': '1' * 32, 'audit_version': 'fixture',
                'attested_at': '2026-12-06', 'accounts': signed_accounts, 'evaluation': evaluation,
                'environment': 'engineering', 'task_id': 'task', 'lane': publisher.LANE,
                'trial_id': 'trial', 'plan_revision': 1, 'plan_sha256': canonical_hash(service_plan),
                'definition_sha256': 'd' * 64, 'build_sha256': 'b' * 64, 'artifact_ref': shared['service_artifact_ref']}
    envelope = {'manifest': manifest}
    registered = {'state': 'succeeded', 'attestation': json.loads(json.dumps(envelope))}
    monkeypatch.setattr(publisher, 'receipt_authority', lambda _: lambda run: registered)
    monkeypatch.setattr(publisher, 'verify_ref', lambda *args: tmp_path / 'envelope.json')
    monkeypatch.setattr(publisher, 'read_json', lambda path: envelope)
    monkeypatch.setattr(publisher, 'file_hash', lambda path: 'm' * 64)
    loaded = []
    def load_account(self, aid, identity, required):
        loaded.append(aid)
        dates = pd.to_datetime(plan['delivery_contract']['sessions'])
        return ({'daily_equity': pd.DataFrame({'trade_date': dates,
                                               'daily_return': [0., 0.]}),
                 'daily_account': pd.DataFrame(), 'positions': pd.DataFrame(),
                 'fills': pd.DataFrame(), 'execution_contract': pd.DataFrame()},
                {'identity': identity, 'audit': {'status': 'passed'}})
    monkeypatch.setattr(publisher.RunStore, 'load_account', load_account)
    monkeypatch.setattr(publisher, 'summarize_account', lambda *args, **kwargs: {'periods': {}})
    monkeypatch.setattr(publisher, 'compare_summaries', lambda *args: {})
    # The preregistration can pin the failed predecessor. The signed review
    # uses the centrally approved service plan and the original native roles.
    plan['signed_suite']['plan_sha256'] = 'f' * 64
    plan['signed_suite']['definition_sha256'] = 'e' * 64
    publisher._review_cohort([row], tmp_path, transport, service_plan)
    assert len(loaded) == len(set(loaded)) == len(jobs) - len(publisher.SCENARIOS)
    manifest['attested_at'] = 'changed'
    with pytest.raises(Exception, match='registered_result_differs'):
        publisher._review_cohort([row], tmp_path, transport, service_plan)
    evaluation['comparisons'][item]['cash/normal']['annual_return_gap'] = 1.
    registered['attestation'] = json.loads(json.dumps(envelope))
    with pytest.raises(Exception, match='trend_review_signed_comparison_differs'):
        publisher._review_cohort([row], tmp_path, transport, service_plan)
    del evaluation['comparisons']
    registered['attestation'] = json.loads(json.dumps(envelope))
    with pytest.raises(Exception, match='trend_review_signed_evaluation_incomplete'):
        publisher._review_cohort([row], tmp_path, transport, service_plan)


@pytest.mark.parametrize('annual,loss,expected', [
    (.30, .30, True), (.60, .50, True), (.36, .42, False),
    (.29999999999, .10, False), (.30, .30000000001, False), (.31, 0., True),
])
def test_high_return_route_uses_the_signed_continuous_study_definition(annual, loss, expected):
    base = {'annual_return': .064, 'max_drawdown': -.060}
    candidate = {'annual_return': annual, 'max_drawdown': -loss}
    criteria = {'scope': 'continuous_normal', 'annualization_sessions': 252,
                'routes': publisher.BASE_STUDY_ROUTES}
    name = 'high_return_30pct_drawdown_within_annual_return'
    assert name not in publisher._study_routes(criteria, candidate, base, base)
    criteria['routes'] = [*criteria['routes'], publisher.HIGH_RETURN_ROUTE]
    assert publisher._study_routes(criteria, candidate, base, base)[name]['passed'] is expected
    criteria['routes'] = [*publisher.BASE_STUDY_ROUTES, {'annual_return_min': .20}]
    with pytest.raises(ValueError, match='unrecognized_frozen_study_routes'):
        publisher._study_routes(criteria, candidate, base, base)


def test_continuous_drawdown_episode_matches_recovery_and_unrecovered_funding():
    dates = pd.bdate_range('2025-12-30', periods=5)
    daily = pd.Series([.25, 0., -.5, .25, .60], index=dates)
    episode = publisher._continuous_drawdown_episode(daily)
    assert episode == {'max_drawdown_magnitude': .5, 'status': 'recovered',
                       'peak_close': str(dates[1].date()), 'peak_at_initial_funding': False,
                       'trough_close': str(dates[2].date()), 'recovery_close': str(dates[4].date()),
                       'gain_required_from_trough': 1.}
    start_down = pd.Series([-.5, .5], index=dates[:2])
    remaining = publisher._continuous_drawdown_episode(start_down)
    assert remaining['peak_at_initial_funding'] and remaining['peak_close'] is None
    assert remaining['status'] == 'underwater_at_cutoff' and remaining['recovery_close'] is None
    assert remaining['max_drawdown_magnitude'] == -publisher.metrics(start_down)['max_drawdown']
    assert publisher._continuous_drawdown_episode(start_down.abs())['status'] == 'no_drawdown'


def test_signed_book_comparison_validates_bytes_and_decodes_equal_values(tmp_path):
    left, right = tmp_path / 'left', tmp_path / 'right'
    left.mkdir()
    right.mkdir()
    frame = pd.DataFrame({'quantity': [0, 100]})
    frame.to_parquet(left / 'targets.parquet', compression=None)
    frame.to_parquet(right / 'targets.parquet', compression='gzip')
    frame.to_parquet(left / 'fills.parquet')
    (right / 'fills.parquet').write_bytes((left / 'fills.parquet').read_bytes())
    def manifest(root):
        return {p.name: {'path': p.name, 'bytes': p.stat().st_size,
                         'sha256': sha256(p.read_bytes()).hexdigest()} for p in root.iterdir()}
    a, b = manifest(left), manifest(right)
    claim = {'period': {'sessions': 2}, 'trend_attribution_registry_ref': {'sha256': 'f' * 64}}
    compared = publisher.compare_books((claim, left, a), (claim, right, b))
    assert compared['same_period'] and compared['same_fixed_trend_registry']
    assert {name: row['result'] for name, row in compared['tables'].items()} == {
        'fills.parquet': 'same_signed_bytes', 'targets.parquet': 'same_values'}
    (right / 'targets.parquet').write_bytes(b'changed')
    with pytest.raises(Exception, match='trend_signed_book_member_changed'):
        publisher.compare_books((claim, left, a), (claim, right, b))


def test_offensive_route_uses_both_unrounded_returns_and_each_funded_year():
    criteria = {'scope': 'continuous_and_independent_annual_normal', 'annualization_sessions': 252,
                'routes': [publisher.OFFENSIVE_ROUTE]}
    annual = {cohort: {'candidate': {'annual_return': .30, 'sessions': 240}}
              for cohort in publisher.COHORT_ORDER if cohort != 'continuous'}
    def outcome(continuous):
        return publisher._study_routes(criteria, {'annual_return': continuous, 'max_drawdown': -.61},
                                       {}, {}, annual=annual)['offensive_continuous_and_annual_30pct']
    assert outcome(.30)['passed']
    assert not outcome(.2999999999)['passed']
    annual['cash_start_2020']['candidate'].update(annual_return=.59, sessions=140)
    annual['cash_start_2021']['candidate']['annual_return'] = .10
    assert not outcome(.34)['passed']
    annual['cash_start_2020']['candidate']['sessions'] = 240
    result = outcome(.34)
    assert result['passed'] and result['years_at_or_above_floor'] == 6
    assert result['weighted_annual_return'] == pytest.approx((.59 + .10 + 5*.30)/7)
    del annual['cash_start_2026']
    with pytest.raises(Exception, match='trend_review_offensive_missing_annual_cohort'):
        outcome(.50)


def test_drawdown_study_native_route_uses_all_four_checks():
    from ops.backtest_service.verify_trend_drawdown import OPPONENT

    criteria = {'scope': 'continuous_and_independent_annual_normal', 'annualization_sessions': 252,
                'routes': [publisher.DRAWDOWN_ROUTE]}
    annual = {cohort: {'candidate': {'annual_return': .30, 'sessions': 243}}
              for cohort in publisher.COHORT_ORDER if cohort != 'continuous'}
    main = {'annual_return': .30, 'max_drawdown': -(abs(OPPONENT['max_drawdown']) - .05),
            'sharpe': OPPONENT['sharpe'] + .10}
    def route():
        return publisher._study_routes(criteria, main, {}, {}, annual=annual)['drawdown_four_thresholds']
    assert route()['passed'] and len(route()['checks']) == 4
    main['sharpe'] = OPPONENT['sharpe']
    assert not route()['passed'] and not route()['checks']['continuous_sharpe']
    main['sharpe'] = OPPONENT['sharpe'] + .10
    main['max_drawdown'] = -.43
    assert not route()['passed'] and not route()['checks']['continuous_max_drawdown']


def test_absolute_offensive_route_uses_all_four_unrounded_checks_and_independent_years():
    criteria = {'scope': 'continuous_and_independent_annual_normal', 'annualization_sessions': 252,
                'routes': [publisher.ABSOLUTE_OFFENSIVE_ROUTE],
                'research_opponent': {'role': 'incumbent', 'item_id': 'TS85-09'}}
    main = {'annual_return': .30, 'max_drawdown': -.30, 'sharpe': 1.12}
    annual = {cohort: {'candidate': {'sessions': 241 + index, 'annual_return': .30}}
              for index, cohort in enumerate(publisher.COHORT_ORDER[1:])}

    def route(continuous=main, years=annual):
        return publisher._study_routes(criteria, continuous, {}, {}, annual=years)[
            'absolute_offensive_four_thresholds']

    checks = route()
    assert checks['passed'] and all(checks['checks'].values())
    assert checks['diagnostics']['annual_sessions'] == sum(range(241, 248))
    for field, value, failed in (
        ('annual_return', np.nextafter(.30, 0), 'continuous_annual_return'),
        ('max_drawdown', np.nextafter(-.30, -1), 'continuous_max_drawdown'),
        ('sharpe', np.nextafter(1.12, 0), 'continuous_sharpe'),
        ('sharpe', None, 'continuous_sharpe'),
    ):
        result = route({**main, field: value})
        assert not result['passed']
        assert {name for name, passed in result['checks'].items() if not passed} == {failed}
    annual['cash_start_2020']['candidate']['annual_return'] = np.nextafter(.30, 0)
    result = route()
    assert not result['passed']
    assert {name for name, passed in result['checks'].items() if not passed} == {
        'session_weighted_independent_annual_return'}
    with pytest.raises(ValueError, match='missing_annual_cohort'):
        route(years={name: row for name, row in annual.items() if name != 'cash_start_2026'})
    annual['cash_start_2026']['candidate']['sessions'] = 0
    with pytest.raises(ValueError, match='invalid_absolute_offensive_metrics'):
        route()


def test_absolute_offensive_plan_and_executable_opponent_follow_frozen_definition():
    from ops.backtest_service.declare_trend_study import _stop_rule

    criteria = {'scope': 'continuous_and_independent_annual_normal', 'annualization_sessions': 252,
                'routes': [publisher.ABSOLUTE_OFFENSIVE_ROUTE],
                'research_opponent': {'role': 'incumbent', 'item_id': 'TS85-09'}}
    definition = {'criteria': criteria, 'controls': {'TS86-01': ['incumbent']},
                  'roles': {'incumbent': {'mechanism': 'trend_held_commodity_protection', 'parameters': {}}}}
    publisher.validate_absolute_offensive_opponent(definition)
    plan = _stop_rule(criteria)
    assert 'TS85-09' in plan and 'TS82-05' not in plan and '夏普至少 1.12' in plan
    assert '固定对手为 TS82-05' in _stop_rule({'routes': [publisher.DRAWDOWN_ROUTE]})
    with pytest.raises(ValueError, match='absolute_offensive_opponent_differs'):
        publisher.validate_absolute_offensive_opponent({**definition, 'roles': {
            'incumbent': {'mechanism': 'trend_listed_metal_equity', 'parameters': {}}}})
    with pytest.raises(ValueError, match='absolute_offensive_opponent_differs'):
        publisher.validate_absolute_offensive_opponent({**definition, 'controls': {'TS86-01': []}})
    with pytest.raises(ValueError, match='absolute_offensive_opponent_differs'):
        publisher.validate_absolute_offensive_opponent({**definition, 'criteria': {**criteria,
            'research_opponent': {'role': 'incumbent', 'item_id': 'TS82-05'}}})


def test_second_distinct_drawdown_tie_and_unrecovered_final():
    def daily(nav):
        return pd.Series(np.asarray(nav[1:]) / np.asarray(nav[:-1]) - 1,
                         index=pd.bdate_range('2025-01-02', periods=len(nav) - 1))

    tied = daily([1., .8, 1., .8, 1.])
    first = publisher._continuous_drawdown_episode(tied)
    second = publisher._second_continuous_drawdown_episode(tied)
    assert first['trough_close'] == str(tied.index[0].date())
    assert second['trough_close'] == str(tied.index[2].date())
    assert second['max_drawdown_magnitude'] == pytest.approx(.2)
    assert second['status'] == 'recovered'

    open_final = publisher._second_continuous_drawdown_episode(daily([1., .7, 1., .8]))
    assert open_final['status'] == 'underwater_at_cutoff'
    assert open_final['recovery_close'] is None
    assert open_final['max_drawdown_magnitude'] == pytest.approx(.2)


def test_second_drawdown_requires_two_separate_cycles():
    dates = pd.bdate_range('2025-01-02', periods=3)
    for values in ([0., 0., 0.], [-.2, -.1, .1]):
        result = publisher._second_continuous_drawdown_episode(pd.Series(values, index=dates))
        assert result == {'status': 'unavailable',
                          'reason': 'fewer_than_two_distinct_drawdown_episodes'}

def test_trend_freeze_and_publication_use_the_same_strict_visibility_cutoff(tmp_path, monkeypatch):
    from ops.backtest_service import declare_trend_study as study
    from quant_research.core.visibility import prior_results_visible

    previous = tmp_path / "previous"
    previous.mkdir()
    old = dict(roles=dict.fromkeys(publisher.COMMON_ROLES, {}), experiment={},
               freeze_ts="2000-01-01", prior_results_visible=[{"run_id": "other round"}])
    (previous / "definition-v1.json").write_text(json.dumps(old), encoding="utf-8")
    (previous / "owner-scope.json").write_text('{"fixed_period_plan_ref":{},"cutoff":"2026-12-01"}')
    (previous / "period-plan-fixed.json").write_text("{}")
    task = dict(run_id="visibility-study", round_number=89, lane="trend_following")
    specs = [dict(title=str(i), mechanism=str(i), formula="f", hypothesis="h", falsifier="x",
                  historical_delta="d", classification="new", controls=[]) for i in range(5)]
    protocol = dict(task_id=task["run_id"], round_number=89, title="visibility", capital="", clock="",
                    constraints="", history="", criteria={"routes": []}, control_labels={}, control_mechanisms={},
                    owner_instructions="", candidates=specs)
    protocol_file = tmp_path / "protocol.json"
    protocol_file.write_text(json.dumps(protocol), encoding="utf-8")
    cutoffs = []

    def publications(lane, ts):
        cutoffs.append(ts)
        cutoff = pd.Timestamp(ts)
        rows = [dict(lane=lane, run_id=str(i), signed=True, published_at=cutoff + pd.Timedelta(i, "s"))
                for i in (-1, 0, 1)]
        return prior_results_visible(rows, lane=lane, freeze_ts=ts)

    monkeypatch.setattr(study, "installed_publications", publications)
    monkeypatch.setattr(study, "_archive_files", lambda store, paths: None)
    for _ in range(2):
        study.declare(SimpleNamespace(store=None), task, tmp_path / "round", previous, protocol_file)
    definition = json.loads((tmp_path / "round/definition-v1.json").read_bytes())
    assert cutoffs == [definition["frozen_at"]] == [definition["freeze_ts"]]
    frozen = publisher.frozen_visibility(definition)
    assert [r["run_id"] for r in frozen["prior_results_visible"]] == ["-1"]
    assert publisher.frozen_visibility({}) == {}
