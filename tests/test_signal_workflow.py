"""Exercise registered recovery selection and the public batch continuation boundary."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from contextlib import nullcontext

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


def test_batch_completed_selection_never_prepares_or_dispatches(tmp_path, monkeypatch):
    body = {'run_id': 'finished', 'status': 'completed', 'period_plan_ref': {'sha256': 'period'},
            'comparisons': [{'item_id': 'one', 'comparison_id': 'original', 'window': {'start': '2020', 'end': '2021'}}]}
    windows = {'continuous': body['comparisons'][0]['window']}
    store = RunStore(tmp_path)
    store.freeze('finished.json', {'fixture': 'already verified result'})
    body['comparisons'][0]['result_path'] = str(tmp_path/'finished.json')
    body['deliveries'] = [{'item_id': 'original', 'status': 'completed',
                           'result_ref': reference(tmp_path/'finished.json')}]
    store.freeze('packet.json', {'cohorts': windows, 'specifications': [{'definition': {'item_id': 'one'}}]})
    store.freeze('provider.json', {'config': {'packet_ref': reference(tmp_path/'packet.json')}})
    store.freeze('batch.json', {'run_id': 'finished', 'period_plan_ref': body['period_plan_ref'],
                               'item_ids': ['one'], 'provider_ref': reference(tmp_path/'provider.json'),
                               'output_root': str(tmp_path/'output'), 'account_cache': str(tmp_path/'cache')})
    monkeypatch.setattr(workflow, 'task', lambda *args: body)
    monkeypatch.setattr(workflow, 'period_windows', lambda *args: ({}, windows))
    monkeypatch.setattr(workflow, '_completed', lambda *args: True)
    monkeypatch.setattr(workflow, 'prepare', lambda *a, **k: pytest.fail('completed batch prepared again'))
    monkeypatch.setattr(workflow, 'run_campaign', lambda *a, **k: pytest.fail('completed batch replayed'))
    ledger = SimpleNamespace(workspace=tmp_path)
    result = workflow.run_batch(ledger, plan_ref=reference(tmp_path/'batch.json'))
    assert result['dispatched_cohorts'] == 0


def test_review_registration_retry_reuses_original_publication(tmp_path, monkeypatch):
    store = RunStore(tmp_path)
    store.freeze('report.json', {'fixture': 'readable research judgement'})
    row = {'comparison_id': 'comparison', 'classification': 'variant',
           'result_ref': reference(tmp_path/'report.json'), 'report_ref': reference(tmp_path/'report.json'),
           'analysis': {'decision': 'Fixture judgement'}, 'evidence_refs': [], 'output': str(tmp_path/'review.json')}
    store.freeze('request.json', {'run_id': 'fixture', 'reviews': [row]})
    review = {key: row[key] for key in ('analysis', 'report_ref', 'evidence_refs')}
    store.freeze('review.json', review)
    delivery = {'item_id': 'comparison:economic-review', 'classification': 'variant',
                'result_ref': row['result_ref'], 'economic_review_ref': reference(tmp_path/'review.json')}
    body = {'status': 'completed', 'deliveries': [delivery]}
    monkeypatch.setattr(workflow, 'task', lambda *args: body)
    monkeypatch.setattr(session, 'economic_review', lambda *a, **k: pytest.fail('completed review rebuilt'))
    monkeypatch.setattr(session, 'record_deliveries', lambda *a, **k: pytest.fail('duplicate publication'))
    result = workflow.register_reviews(SimpleNamespace(workspace=tmp_path), run_id='fixture',
                                       input_ref=reference(tmp_path/'request.json'))
    assert result == {'run_id': 'fixture', 'registered': 0, 'reused': 1}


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
    saved = set(replayed)
    result = workflow.run_batch(ledger, plan_ref=reference(store.root/'batch.json'))
    assert result['status'] == 'completed'
    assert len(replayed) == len(set(replayed)), 'successful account replayed during continuation'
    assert saved <= set(replayed)
    before = session.load_session(ledger)[0]
    monkeypatch.setattr(workflow, 'prepare', lambda *a, **k: pytest.fail('completed batch prepared'))
    assert workflow.run_batch(ledger, plan_ref=reference(store.root/'batch.json'))['dispatched_cohorts'] == 0
    assert session.load_session(ledger)[0] == before
