"""Exercise registered recovery selection and the public batch continuation boundary."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from contextlib import nullcontext
import json
import os

import pytest

from quant_research.adapters.storage import RunStore
from quant_research.continuity import session
from quant_research_signal_runtime import workflow
from quant_research_signal_runtime.provider import reference


def test_recovery_mapping_uses_registered_links_and_preserves_all_cohorts():
    windows = {'year': {'start': '2020-01-02', 'end': '2020-12-31'},
               'continuous': {'start': '2020-01-02', 'end': '2021-12-31'}}
    original = {'item_id': 'example', 'comparison_id': 'first', 'window': windows['continuous']}
    recovered = {**original, 'comparison_id': 'second', 'recovery_of': 'first', 'result_path': 'different-directory'}
    rows = workflow.comparisons({'comparisons': [original, recovered]}, windows, ['example'])
    assert rows['example', 'continuous'] == recovered
    assert rows['example', 'year'] is None
    with pytest.raises(ValueError, match='ambiguous'):
        workflow.comparisons({'comparisons': [original, {**original, 'comparison_id': 'unrelated'}]}, windows, ['example'])


def test_freeze_rejects_invalid_feasibility_before_loading_inputs(tmp_path, monkeypatch):
    from quant_research_signal_runtime import adapter

    store = RunStore(tmp_path)
    card = dict(parent_mechanism='historical parent', history_refs=[], source_status='available',
                coverage='fixture observations', publication_frequency='monthly cross-sections', effective_events=None,
                vintage_status='unknown_value', question='fixture question', decision='proceed_historical',
                reason='fixture reason', next_step='fixture continuation')
    store.freeze('card.json', card)
    store.freeze('input.json', {'base_metadata': {}, 'base_config': {'role': 'control', 'match_experiment': True},
        'output_root': str(tmp_path/'output'), 'account_cache': str(tmp_path/'accounts'),
        'item_ids': ['one'], 'feasibility_refs': {'one': reference(tmp_path/'card.json')}})
    monkeypatch.setattr(workflow, 'task', lambda *args: {'status': 'active'})
    monkeypatch.setattr(workflow, 'period_windows', lambda *args: ({'strategy_ids': ['one']}, {}))
    monkeypatch.setattr(adapter, 'read_inputs', lambda *args: pytest.fail('invalid card reached data loading'))
    with pytest.raises(ValueError, match='unknown vintage qualification'):
        workflow.freeze_batch(SimpleNamespace(workspace=tmp_path), run_id='fixture',
                             input_ref=reference(tmp_path/'input.json'), destination=tmp_path/'batch')


@pytest.mark.parametrize('changed', ['window', 'source'])
def test_representative_rejects_a_different_reference_before_preparation(tmp_path, monkeypatch, changed):
    store = RunStore(tmp_path)
    window = {'start': '2020', 'end': '2026'}
    store.freeze('market.json', {'cohorts': {'continuous': {'window': window,
        'locked_source_refs': {'base': {'sha256': 'requested'}}}}})
    store.freeze('packet.json', {'market_ref': reference(tmp_path/'market.json')})
    store.freeze('provider.json', {'config': {'role': 'control', 'item_id': 'base',
        'packet_ref': reference(tmp_path/'packet.json')}})
    store.freeze('plan.json', {'run_id': 'fixture', 'provider_ref': reference(tmp_path/'provider.json')})
    store.freeze('request.json', {'window': {'start': '2020', 'end': '2026'}, 'execution': {'initial_cash': 100}})
    monkeypatch.setattr(workflow, 'task', lambda *args: {'status': 'active'})
    monkeypatch.setattr(workflow, 'prepare', lambda *args, **kwargs: pytest.fail('different cohort reached preparation'))
    identity = {'account_window': window, 'initial_cash': 100, 'sources': {'locked_valuation_source': 'different'}}
    if changed == 'window':
        identity['account_window'] = {'start': '2020', 'end': '2025'}
    with pytest.raises(ValueError, match='representative reference'):
        workflow.validate_batch(SimpleNamespace(workspace=tmp_path), plan_ref=reference(tmp_path/'plan.json'),
            request_ref=reference(tmp_path/'request.json'), output=tmp_path/'output', reference_root=tmp_path,
            reference_account={'identity': identity})


@pytest.mark.parametrize('changed', [None, 'formula', 'source', 'code'])
def test_batch_completed_selection_checks_requested_identity(tmp_path, monkeypatch, changed):
    check_selection_identity(tmp_path, monkeypatch, pending=False, changed=changed)


@pytest.mark.parametrize('changed', ['formula', 'source', 'code'])
def test_pending_batch_checks_registered_identity_before_dispatch(tmp_path, monkeypatch, changed):
    check_selection_identity(tmp_path, monkeypatch, pending=True, changed=changed)


def check_selection_identity(tmp_path, monkeypatch, *, pending, changed):
    from quant_research.continuity import cohort_batch
    body = {'run_id': 'fixture', 'status': 'active' if pending else 'completed', 'period_plan_ref': {'sha256': 'period'},
            'comparisons': [{'item_id': 'one', 'comparison_id': 'original', 'window': {'start': '2020', 'end': '2021'}}]}
    windows = {'continuous': body['comparisons'][0]['window']}
    store = RunStore(tmp_path)
    body['comparisons'][0]['result_path'] = str(tmp_path/'finished.json')
    body['deliveries'] = []
    if not pending:
        store.freeze('finished.json', {'fixture': 'already verified result'})
        body['deliveries'].append({'item_id': 'original', 'status': 'completed',
                                   'result_ref': reference(tmp_path/'finished.json')})
    definition = {'item_id': 'one', 'formula': 'original'}
    packet = {'cohorts': windows, 'specifications': [{'definition': definition}]}
    store.freeze('packet.json', packet)
    provider = {'config': {'packet_ref': reference(tmp_path/'packet.json')}}
    store.freeze('original-plan.json', {'experiments': [definition], 'delivery_contract': {'base_provider': provider}})
    body['comparisons'][0]['plan_ref'] = reference(tmp_path/'original-plan.json')
    if changed in ('formula', 'source'):
        packet = deepcopy(packet)
        if changed == 'formula':
            packet['specifications'][0]['definition']['formula'] = 'changed'
        else:
            packet['references'] = {'source': 'changed'}
        store.freeze('changed-packet.json', packet)
        provider['config']['packet_ref'] = reference(tmp_path/'changed-packet.json')
    if changed == 'code':
        provider['dependencies'] = [{'sha256': 'changed'}]
    store.freeze('provider.json', provider)
    store.freeze('batch.json', {'run_id': body['run_id'], 'period_plan_ref': body['period_plan_ref'],
                               'item_ids': ['one'], 'provider_ref': reference(tmp_path/'provider.json'),
                               'output_root': str(tmp_path/'output'), 'account_cache': str(tmp_path/'cache')})
    monkeypatch.setattr(workflow, 'task', lambda *args: body)
    monkeypatch.setattr(workflow, 'period_windows', lambda *args: ({}, windows))
    if not pending:
        monkeypatch.setattr(workflow, '_completed', lambda *args: True)
    monkeypatch.setattr(cohort_batch, 'dispatch', lambda *a, **k: pytest.fail('unexpected cohort dispatch'))
    monkeypatch.setattr(workflow, 'prepare', lambda *a, **k: pytest.fail('completed batch prepared again'))
    monkeypatch.setattr(workflow, 'run_campaign', lambda *a, **k: pytest.fail('completed batch replayed'))
    ledger = SimpleNamespace(workspace=tmp_path)
    if changed:
        saved = deepcopy(body)
        with pytest.raises(ValueError, match='registered batch .* differs'):
            workflow.run_batch(ledger, plan_ref=reference(tmp_path/'batch.json'))
        assert body == saved
        assert not (tmp_path/'output').exists() and not (tmp_path/'cache').exists()
        assert (tmp_path/'finished.json').exists() == (not pending)
        return
    result = workflow.run_batch(ledger, plan_ref=reference(tmp_path/'batch.json'))
    assert result['dispatched_cohorts'] == 0


@pytest.mark.parametrize('status', ['completed', 'blocked'])
def test_review_registration_retry_reuses_original_publication(tmp_path, monkeypatch, status):
    store = RunStore(tmp_path)
    store.freeze('report.json', {'fixture': 'readable research judgement'})
    row = {'comparison_id': 'comparison', 'classification': 'variant', 'status': status,
           'result_ref': reference(tmp_path/'report.json'), 'report_ref': reference(tmp_path/'report.json'),
           'analysis': {'decision': 'Fixture judgement'}, 'evidence_refs': [], 'output': str(tmp_path/'review.json')}
    store.freeze('request.json', {'run_id': 'fixture', 'reviews': [row]})
    review = {key: row[key] for key in ('analysis', 'report_ref', 'evidence_refs')}
    store.freeze('review.json', review)
    delivery = {'item_id': 'comparison:economic-review', 'classification': 'variant', 'status': status,
                'result_ref': row['result_ref'], 'economic_review_ref': reference(tmp_path/'review.json')}
    if status == 'blocked':
        delivery['item_id'] += ':blocked'
    body = {'status': 'completed', 'deliveries': [delivery]}
    monkeypatch.setattr(workflow, 'task', lambda *args: body)
    monkeypatch.setattr(session, 'economic_review', lambda *a, **k: pytest.fail('completed review rebuilt'))
    monkeypatch.setattr(session, 'record_deliveries', lambda *a, **k: pytest.fail('duplicate publication'))
    result = workflow.register_reviews(SimpleNamespace(workspace=tmp_path), run_id='fixture',
                                       input_ref=reference(tmp_path/'request.json'))
    assert result == {'run_id': 'fixture', 'registered': 0, 'reused': 1}


def test_collection_retries_preserve_frozen_metrics_and_failed_attempts(tmp_path, monkeypatch):
    from quant_research_signal_runtime import reporting

    window = {'start': '2020', 'end': '2021'}
    old = {'item_id': 'one', 'comparison_id': 'failed', 'window': window}
    current = {**old, 'comparison_id': 'recovered', 'recovery_of': 'failed',
               'result_path': str(tmp_path/'result.json')}
    RunStore(tmp_path).freeze('result.json', {'status': 'completed'})
    body = {'run_id': 'fixture', 'period_plan_ref': {'sha256': 'period'},
            'comparisons': [old, current], 'deliveries': []}
    monkeypatch.setattr(workflow, 'task', lambda *args: body)
    monkeypatch.setattr(workflow, 'period_windows', lambda *args: ({'strategy_ids': ['one']}, {'year': window}))
    metrics = {'normal': {'annual_return_gap': 0.01}}
    monkeypatch.setattr(reporting, 'collect_comparison', lambda *args, **kwargs: deepcopy(metrics))
    monkeypatch.setattr(reporting, 'collect_attempt', lambda spec, *args: {'comparison_id': spec['comparison_id'], 'status': 'blocked'})
    monkeypatch.setattr(reporting, 'collect_annual_evidence', lambda *args: {})
    ledger = SimpleNamespace(workspace=tmp_path)
    output = tmp_path/'metrics.json'
    first = workflow.collect_batch(ledger, run_id='fixture', output=output)
    original = output.read_bytes()
    second = workflow.collect_batch(ledger, run_id='fixture', output=output)
    assert first['reused'] is False and second['reused'] is True
    assert first['result_ref'] == second['result_ref'] and output.read_bytes() == original
    assert workflow.read_json(output)['prior_attempts'] == [{'comparison_id': 'failed', 'status': 'blocked'}]
    metrics['normal']['annual_return_gap'] = 0.02
    with pytest.raises(ValueError, match='saved batch collection differs'):
        workflow.collect_batch(ledger, run_id='fixture', output=output)


@pytest.mark.parametrize('interruption', ['before_compute', 'after_compute', 'before_register', 'after_register'])
def test_public_batch_resumes_native_accounts_and_delivery(tmp_path, monkeypatch, interruption):
    """Synthetic task admission with the actual native weight engine and independent N."""
    import quant_research.runner as runner
    from quant_research_signal_runtime import observation, release
    from test_campaign_delivery import campaign_case, NativeCampaignWeight

    ledger, adapter, _ = campaign_case(tmp_path, monkeypatch, kind='weight')
    mandate = deepcopy(ledger.mandate(ledger.status()['state']))
    provider = mandate['benchmarks'][mandate['target']]
    provider['dependency_modules'] = {}
    window = {'start': str(adapter.calendar[0].date()), 'end': str(adapter.calendar[-1].date())}
    store = RunStore(tmp_path/'batch-input')
    store.freeze('packet.json', {'cohorts': {'continuous': window},
                                'specifications': [{'definition': adapter.specs[0].to_dict()}],
                                'scope': {'process_tree_rss_bytes': 4*2**30}})
    provider['config']['packet_ref'] = reference(store.root/'packet.json')
    ledger.revise({'mandate': mandate, 'reason': 'Public batch engineering fixture',
                   'authorization_ref': session.reference(tmp_path/'prices.csv')})
    store.freeze('provider.json', provider)
    store.freeze('feasibility.json', {
        'classification': 'variant', 'parent_mechanism': 'synthetic native fixture',
        'history_refs': [session.reference(tmp_path/'prices.csv')],
        'source_status': 'available', 'coverage': 'Complete deterministic fixture calendar',
        'publication_frequency': 'Synthetic five-session formations', 'effective_events': 16,
        'vintage_status': 'verified', 'question': 'Native recovery preserves completed accounts',
        'decision': 'proceed_historical', 'reason': 'Engineering-only deterministic data',
        'next_step': 'Exercise failure and continuation through the public batch API'})
    period_ref = reference(store.root/'packet.json')
    store.freeze('batch.json', {'run_id': 'campaign-round', 'period_plan_ref': period_ref,
                               'item_ids': ['C0'], 'provider_ref': reference(store.root/'provider.json'),
                               'output_root': str(tmp_path/'batch-output'), 'account_cache': str(tmp_path/'account-cache'),
                               'source_release': {'fixture': 'tested separately with actual Git'},
                               'feasibility_refs': {'C0': reference(store.root/'feasibility.json')}})
    def current_task(*args):
        body, _, _ = session.load_session(ledger)
        return {**body, 'period_plan_ref': period_ref}
    adapter.context = {'purpose': 'engineering_fixture'}
    monkeypatch.setattr(workflow, 'task', current_task)
    monkeypatch.setattr(workflow, 'period_windows', lambda *a: ({}, {'continuous': window}))
    monkeypatch.setattr(workflow, 'prepare', lambda *a, **k: {'adapter': adapter})
    monkeypatch.setattr(workflow, 'source_observation', lambda *a: {'full_history_distinct_nonconstant_source_formations': 16})
    monkeypatch.setattr(session, 'guard_campaign', lambda *a, **k: current_task())
    monkeypatch.setattr('quant_research.continuity.central_ledger.MySQLResearchLedger', lambda *a, **k: ledger)
    monkeypatch.setattr(release, 'verify_release', lambda *a, **k: {'fixture': 'Git tests cover provenance'})
    monkeypatch.setattr(release, 'runtime_paths', lambda *a: set())
    monkeypatch.setattr(observation.Guard, 'install', lambda self: None)
    replay = NativeCampaignWeight.replay
    replayed = []
    def observed_replay(self, *args, **kwargs):
        replayed.append(kwargs['account_id'])
        return replay(self, *args, **kwargs)
    monkeypatch.setattr(NativeCampaignWeight, 'replay', observed_replay)
    fired = []
    if interruption in ('before_compute', 'after_compute'):
        name = 'execute_account' if interruption == 'before_compute' else '_validate_campaign_account'
        original = getattr(runner, name)
        def interrupt(*args, **kwargs):
            if not fired:
                fired.append(True)
                raise RuntimeError('batch interruption '+interruption)
            return original(*args, **kwargs)
        monkeypatch.setattr(runner, name, interrupt)
    else:
        original = session.record_delivery
        def interrupt(*args, **kwargs):
            if kwargs.get('status') == 'completed' and not fired:
                fired.append(True)
                if interruption == 'after_register':
                    original(*args, **kwargs)
                raise RuntimeError('batch interruption '+interruption)
            return original(*args, **kwargs)
        monkeypatch.setattr(session, 'record_delivery', interrupt)
    with pytest.raises(RuntimeError, match='batch interruption'):
        workflow.run_batch(ledger, plan_ref=reference(store.root/'batch.json'))
    if interruption == 'after_compute':
        from quant_research.continuity.delivery import ANALYSIS_FIELDS
        from quant_research_signal_runtime.reporting import collect_attempt

        body = current_task()
        spec = body['comparisons'][0]
        failure = next(row for row in body['deliveries'] if row['status'] == 'blocked')
        observed = collect_attempt(spec, body['deliveries'], None, tmp_path)
        assert observed['status'] == 'blocked' and observed['observed']['backtested']
        report = tmp_path/'partial-review.md'
        report.write_text('Engineering interruption with the original saved candidate account.', encoding='utf-8')
        review = {'comparison_id': spec['comparison_id'], 'classification': 'variant', 'status': 'blocked',
                  'result_ref': failure['result_ref'], 'report_ref': reference(report),
                  'analysis': {name: 'Partial native fixture '+name+' with original account evidence.' for name in ANALYSIS_FIELDS},
                  'evidence_refs': [failure['result_ref']], 'output': str(tmp_path/'partial-review.json')}
        store.freeze('partial-review-input.json', {'run_id': 'campaign-round', 'reviews': [review]})
        registered = workflow.register_reviews(ledger, run_id='campaign-round',
                                               input_ref=reference(store.root/'partial-review-input.json'))
        assert registered['registered'] == 1
        assert any(row.get('economic_review_ref') and row['status'] == 'blocked'
                   for row in current_task()['deliveries'])
    saved = set(replayed)
    result = workflow.run_batch(ledger, plan_ref=reference(store.root/'batch.json'))
    assert result['status'] == 'completed'
    assert len(replayed) == len(set(replayed)), 'successful account replayed during continuation'
    assert saved <= set(replayed)
    if interruption == 'after_compute':
        completed_review = deepcopy(review)
        completed_review.update(status='completed', result_ref=reference(spec['result_path']),
                                output=str(tmp_path/'completed-review.json'),
                                analysis={name: 'Completed native fixture '+name+' after the original interruption.'
                                          for name in ANALYSIS_FIELDS})
        store.freeze('completed-review-input.json', {'run_id': 'campaign-round', 'reviews': [completed_review]})
        result = workflow.register_reviews(ledger, run_id='campaign-round',
                                            input_ref=reference(store.root/'completed-review-input.json'))
        assert result['registered'] == 1
        reviews = [row for row in current_task()['deliveries'] if row.get('economic_review_ref')]
        assert {row['status'] for row in reviews} == {'blocked', 'completed'}
    before = session.load_session(ledger)[0]
    monkeypatch.setattr(workflow, 'prepare', lambda *a, **k: pytest.fail('completed batch prepared'))
    assert workflow.run_batch(ledger, plan_ref=reference(store.root/'batch.json'))['dispatched_cohorts'] == 0
    assert session.load_session(ledger)[0] == before


def _batch_case(tmp_path, monkeypatch, concurrency, worker='same'):
    """The public batch fixture above, with a frozen account process count.

    ``worker='same'`` gives the worker an exact copy of the parent's adapter, as
    the public prepare call does over frozen inputs; ``'csv'`` rebuilds it from the
    price file, whose panel differs in the last bits.
    """
    import parallel_accounts_fixture as fixture
    import quant_research.runner as runner
    from quant_research_signal_runtime import observation, release
    from test_campaign_delivery import campaign_case

    ledger, adapter, _ = campaign_case(tmp_path, monkeypatch, kind='weight')
    mandate = deepcopy(ledger.mandate(ledger.status()['state']))
    provider = mandate['benchmarks'][mandate['target']]
    provider['dependency_modules'] = {}
    window = {'start': str(adapter.calendar[0].date()), 'end': str(adapter.calendar[-1].date())}
    store = RunStore(tmp_path/'batch-input')
    store.freeze('packet.json', {'cohorts': {'continuous': window},
                                'specifications': [{'definition': adapter.specs[0].to_dict()}],
                                'scope': {'process_tree_rss_bytes': 4*2**30, 'concurrency': concurrency}})
    provider['config']['packet_ref'] = reference(store.root/'packet.json')
    ledger.revise({'mandate': mandate, 'reason': 'Public batch engineering fixture',
                   'authorization_ref': session.reference(tmp_path/'prices.csv')})
    store.freeze('provider.json', provider)
    store.freeze('feasibility.json', {
        'classification': 'variant', 'parent_mechanism': 'synthetic native fixture',
        'history_refs': [session.reference(tmp_path/'prices.csv')],
        'source_status': 'available', 'coverage': 'Complete deterministic fixture calendar',
        'publication_frequency': 'Synthetic five-session formations', 'effective_events': 16,
        'vintage_status': 'verified', 'question': 'Parallel accounts keep the serial books',
        'decision': 'proceed_historical', 'reason': 'Engineering-only deterministic data',
        'next_step': 'Compare serial and parallel account books'})
    period_ref = reference(store.root/'packet.json')
    store.freeze('batch.json', {'run_id': 'campaign-round', 'period_plan_ref': period_ref,
                               'item_ids': ['C0'], 'provider_ref': reference(store.root/'provider.json'),
                               'output_root': str(tmp_path/'batch-output'), 'account_cache': str(tmp_path/'account-cache'),
                               'source_release': {'fixture': 'tested separately with actual Git'},
                               'feasibility_refs': {'C0': reference(store.root/'feasibility.json')}})

    def current_task(*args):
        body, _, _ = session.load_session(ledger)
        return {**body, 'period_plan_ref': period_ref}
    adapter.context = {'purpose': 'engineering_fixture'}
    request = {'lane': mandate['lane'], 'execution': mandate['execution'], 'workspace': str(tmp_path),
               'data_refs': provider['reference_refs']}
    monkeypatch.setattr(workflow, 'task', current_task)
    monkeypatch.setattr(workflow, 'period_windows', lambda *a: ({}, {'continuous': window}))
    monkeypatch.setattr(workflow, 'prepare', lambda *a, **k: {'adapter': adapter})
    monkeypatch.setattr(workflow, 'source_observation', lambda *a: {'full_history_distinct_nonconstant_source_formations': 16})
    worker_init = ((fixture.init_adapter, (adapter,)) if worker == 'same' else
                   (fixture.init_weight, (request, str(tmp_path/'prices.csv'))))
    monkeypatch.setattr(workflow, 'AccountWorkers', lambda count, spec: runner.AccountWorkers(
        count, initializer=worker_init[0], initargs=worker_init[1]))
    monkeypatch.setattr(session, 'guard_campaign', lambda *a, **k: current_task())
    monkeypatch.setattr('quant_research.continuity.central_ledger.MySQLResearchLedger', lambda *a, **k: ledger)
    monkeypatch.setattr(release, 'verify_release', lambda *a, **k: {'fixture': 'Git tests cover provenance'})
    monkeypatch.setattr(release, 'runtime_paths', lambda *a: set())
    monkeypatch.setattr(observation.Guard, 'install', lambda self: None)
    return ledger, reference(store.root/'batch.json'), current_task


def _books(tmp_path):
    return {path.parent.name: path.read_bytes() for path in (tmp_path/'account-cache'/'accounts').glob('*/manifest.json')}


def test_public_batch_with_two_account_processes_keeps_the_serial_books(tmp_path, monkeypatch):
    ledger, plan_ref, _ = _batch_case(tmp_path/'serial', monkeypatch, 1)
    assert workflow.run_batch(ledger, plan_ref=plan_ref)['status'] == 'completed'
    serial = _books(tmp_path/'serial')
    ledger, plan_ref, current_task = _batch_case(tmp_path/'parallel', monkeypatch, 2)
    assert workflow.run_batch(ledger, plan_ref=plan_ref)['status'] == 'completed'
    parallel = _books(tmp_path/'parallel')
    assert serial and set(parallel) == set(serial) and parallel == serial
    body = current_task()
    assert len(body['comparisons']) == 1 and any(row['status'] == 'completed' for row in body['deliveries'])
    events = [json.loads(line) for path in (tmp_path/'parallel'/'batch-output').rglob('events*.jsonl')
              for line in path.read_text(encoding='utf-8').splitlines()]
    workers = {row['worker_pid'] for row in events if row.get('phase') == 'account_parallel_replay_and_audit'}
    assert workers and any(pid != os.getpid() for pid in workers)


def test_dry_run_stops_at_the_dispatch_barrier_after_the_worker_prepares(tmp_path, monkeypatch):
    ledger, plan_ref, current_task = _batch_case(tmp_path, monkeypatch, 2)
    before = session.load_session(ledger)[0]
    monkeypatch.setattr(workflow, 'prepare', lambda *a, **k: pytest.fail('dry run prepared in the parent'))
    result = workflow.run_batch(ledger, plan_ref=plan_ref, dry_run=True)
    assert result['status'] == 'dry_run_ready' and result['pending_cohorts'] == [['C0', 'continuous']]
    assert result['account_processes'] == 2 and result['worker_ready_pid'] not in (None, os.getpid())
    assert (result['accounts_computed'], result['central_writes']) == (0, 0)
    assert session.load_session(ledger)[0] == before and not (tmp_path/'account-cache').exists()


def test_a_worker_with_another_market_panel_is_stopped(tmp_path, monkeypatch):
    ledger, plan_ref, current_task = _batch_case(tmp_path, monkeypatch, 2, worker='csv')
    with pytest.raises(ValueError, match='different market panels'):
        workflow.run_batch(ledger, plan_ref=plan_ref)
    assert not (tmp_path/'account-cache').exists() or not any((tmp_path/'account-cache'/'accounts').iterdir())
