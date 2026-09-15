import json
from pathlib import Path

import pandas as pd
import pytest

from quant_research.adapters.admission import assess_feasibility
from quant_research.adapters.research_efficiency import summarize, union_seconds, export
from quant_research.adapters.storage import ResearchTiming, RunStore, Snapshot, file_hash, write_json
from quant_research.core.experiment import EvidenceError, canonical_hash


def test_task_clock_restart_and_failed_nested_spans(tmp_path):
    clock = ResearchTiming(tmp_path/'timing.jsonl', run_id='task', lane='aer')
    clock.start_task()
    with pytest.raises(ValueError):
        clock.start_task()
    with clock.stage('prepare'):
        with pytest.raises(KeyboardInterrupt):
            with RunStore(tmp_path).timed('account', parent_mechanism='A'):
                raise KeyboardInterrupt()
    ResearchTiming(tmp_path/'timing.jsonl', run_id='task', lane='aer').finish_task('blocked')
    result = summarize(tmp_path.glob('*.jsonl'), lanes=['aer', 'new_lane'])
    row = next(r for r in result['overview'] if r['lane'] == 'aer')
    assert row['status'] == 'blocked' and row['failed_spans'] == 1
    assert 0 <= row['covered_seconds'] <= row['task_wall_seconds']
    assert next(r for r in result['overview'] if r['lane'] == 'new_lane')['task_wall_seconds'] is None
    assert not result['incomplete']
    with pytest.raises(ValueError):
        clock.finish_task()


def test_parallel_and_nested_intervals_are_not_double_counted(tmp_path):
    assert union_seconds([(0, 10), (1, 5), (8, 15), (20, 25)]) == 20
    log = tmp_path/'timing.jsonl'
    base = {'lane': 'aer', 'run_id': 'task'}
    events = [{**base, 'event': 'task_started', 'at': '2026-01-01T00:00:00+00:00'},
              {**base, 'event': 'task_finished', 'status': 'completed', 'at': '2026-01-01T00:00:20+00:00'}]
    for i, (a, b) in enumerate([(0, 10), (2, 8), (8, 15)]):
        events += [{**base, 'event': 'finished', 'phase': 'account', 'span_id': str(i),
                    'started_at': f'2026-01-01T00:00:{a:02d}+00:00',
                    'finished_at': f'2026-01-01T00:00:{b:02d}+00:00', 'wall_seconds': b-a}]
    log.write_text('\n'.join(json.dumps(e) for e in events), encoding='utf-8')
    result = summarize([log, log])
    assert result['overview'][0]['covered_seconds'] == 15
    assert result['overview'][0]['uncovered_seconds'] == 5
    assert result['phases'][0]['inclusive_work_seconds'] == 23
    assert result['phases'][0]['cpu_seconds'] is None
    export(result, tmp_path/'report')
    assert (tmp_path/'report/attempts.csv').exists()


def test_incomplete_and_legacy_logs_stay_unknown(tmp_path):
    path = tmp_path/'legacy.jsonl'
    events = [{'at': '2026-01-01T00:00:00+00:00', 'phase': 'started', 'stage': 'account'},
              {'at': '2026-01-01T00:00:03+00:00', 'phase': 'completed', 'stage': 'account', 'elapsed_seconds': 3},
              {'phase': 'started', 'stage': 'source', 'at': '2026-01-01T00:00:04+00:00'}]
    path.write_text('\n'.join(json.dumps(e) for e in events)+'\n{"unfinished":', encoding='utf-8')
    result = summarize([path])
    assert result['overview'][0]['task_wall_seconds'] is None
    assert {r['reason'] for r in result['incomplete']} == {'invalid_or_partial_json', 'unclosed_span'}
    assert result['phases'][0]['inclusive_work_seconds'] == 3


def test_snapshot_scope_reuses_verification_but_detects_mutation(tmp_path, monkeypatch):
    frame = pd.DataFrame({'value': [1.]})
    path = tmp_path/'quotes.parquet'; frame.to_parquet(path, index=False)
    write_json(tmp_path/'manifest.json', {'entries': {'quotes': {'file': path.name, 'sha256': file_hash(path)}}})
    import quant_research.adapters.storage as storage
    calls = []
    original = storage.file_hash
    monkeypatch.setattr(storage, 'file_hash', lambda p: (calls.append(p), original(p))[1])
    with Snapshot.reuse_scope():
        first = Snapshot(tmp_path); second = Snapshot(tmp_path)
        assert len(calls) == 1
        pd.testing.assert_frame_equal(first.table('quotes'), second.table('quotes'))
        first.table('quotes').loc[0, 'value'] = 7.
        assert second.table('quotes').loc[0, 'value'] == 1.
        path.write_bytes(path.read_bytes()+b'changed')
        with pytest.raises(EvidenceError, match='changed during preparation'):
            Snapshot(tmp_path)
    with pytest.raises(EvidenceError, match='hash mismatch'):
        Snapshot(tmp_path)


def test_account_copy_verifies_schema_without_materializing_frames(tmp_path, monkeypatch):
    source, destination = RunStore(tmp_path/'source'), RunStore(tmp_path/'destination')
    identity = {'engine': 'fixture'}; aid = canonical_hash(identity)
    source.save_account(aid, {'daily_equity': pd.DataFrame({'cash': [100.], 'positions': [0]})}, identity, {'status': 'passed'})
    monkeypatch.setattr(pd, 'read_parquet', lambda *a, **k: pytest.fail('copy must not decode books'))
    destination.copy_account_from(source, aid, identity)
    assert destination.verify_account_files(aid, identity)['identity'] == identity
    manifest_path = source.root/'accounts'/aid/'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    manifest['tables']['daily_equity']['rows'] = 99
    write_json(manifest_path, manifest)
    with pytest.raises(EvidenceError, match='row count'):
        RunStore(tmp_path/'bad').copy_account_from(source, aid, identity)


def test_source_feasibility_is_not_automatic_power_or_promotion(tmp_path):
    history = tmp_path/'history.json'; history.write_text('{}', encoding='utf-8')
    card = {'parent_mechanism': 'A', 'history_refs': [{'path': str(history), 'sha256': file_hash(history)}],
            'source_status': 'available', 'coverage': '2021-2026', 'publication_frequency': 'quarterly',
            'effective_events': 11, 'vintage_status': 'conditional', 'question': 'descriptive historical comparison',
            'decision': 'proceed_historical', 'reason': 'history only; formal power remains to be checked',
            'next_step': 'fixed target activity test'}
    assert assess_feasibility(card)['deployment_qualified'] is False
    with pytest.raises(EvidenceError, match='complete inputs'):
        assess_feasibility({**card, 'effective_events': None})
    assert assess_feasibility({**card, 'effective_events': None, 'source_status': 'unknown', 'decision': 'bounded_probe'})
    history.write_text('{"changed":true}', encoding='utf-8')
    with pytest.raises(EvidenceError, match='evidence changed'):
        assess_feasibility(card)


def test_account_results_not_double_counted_and_bad_clock_remains_unknown(tmp_path):
    clock = ResearchTiming(tmp_path/'clock.jsonl', run_id='one', lane='aer')
    clock.start_task()
    with clock.stage('account') as counters:
        counters.update(new_accounts=1, reused_accounts=0)
        events = RunStore(tmp_path)
        events.event('account_result', account_id='one', new_accounts=1, reused_accounts=0)
        events.event('evidence_available', item_id='A')
        events.event('research_delivery', item_id='A', status='completed')
    clock.finish_task()
    result = summarize(tmp_path.glob('*.jsonl'))['overview'][0]
    assert result['new_accounts'] == 1 and result['reused_accounts'] == 0
    assert result['delivered_mechanisms'] == 1 and result['first_comparable_evidence_seconds'] >= 0
    path = tmp_path/'bad-clock.jsonl'
    path.write_text(json.dumps({'phase': 'failed', 'stage': 'x', 'at': 'invalid', 'error': 'legacy message'}), encoding='utf-8')
    result = summarize([path])
    assert result['overview'][0]['task_wall_seconds'] is None
    assert result['overview'][0]['new_accounts'] is None
    assert result['phases'][0]['inclusive_work_seconds'] is None


def test_new_mandate_requires_feasibility_before_claiming_resources(tmp_path):
    from test_continuity import setup_case, direction, trial
    ledger, mandate, dates = setup_case(tmp_path)
    mandate['efficiency_policy'] = {'require_feasibility': True}
    history = tmp_path/'authorization.json'; write_json(history, {'engineering_fixture': True})
    evidence = {'path': str(history), 'sha256': file_hash(history)}
    ledger.revise({'mandate': mandate, 'reason': 'fixture', 'authorization_ref': evidence})
    with pytest.raises(EvidenceError, match='feasibility fields missing'):
        ledger.direction(direction('new'))
    card = {'parent_mechanism': 'new', 'history_refs': [evidence], 'source_status': 'unknown',
            'coverage': 'unknown', 'publication_frequency': 'quarterly', 'effective_events': None,
            'vintage_status': 'unknown', 'question': 'source availability', 'decision': 'bounded_probe',
            'reason': 'inputs incomplete', 'next_step': 'one bounded source inspection'}
    ledger.direction({**direction('new'), 'feasibility': card})
    ledger.decide({'mode': 'focused', 'direction_id': 'new', 'reason': 'fixture', 'next_action': 'inspect'})
    planned = trial(ledger, dates); planned['direction_id'] = 'new'
    before = ledger.status()['state']['used']
    with pytest.raises(EvidenceError, match='probe-only inputs'):
        ledger.plan(planned)
    assert ledger.status()['state']['used'] == before


def test_windows_transient_reader_does_not_restart_output_calculation(tmp_path, monkeypatch):
    import os
    if os.name != 'nt':
        pytest.skip('Windows sharing semantics')
    original = Path.replace
    attempts = []
    def briefly_locked(path, target):
        attempts.append(1)
        if len(attempts) == 1:
            raise PermissionError('reader sharing violation')
        return original(path, target)
    monkeypatch.setattr(Path, 'replace', briefly_locked)
    monkeypatch.setattr('quant_research.adapters.storage.time.sleep', lambda seconds: None)
    write_json(tmp_path/'result.json', {'account': 'already computed'})
    assert len(attempts) == 2
    assert json.loads((tmp_path/'result.json').read_text(encoding='utf-8')) == {'account': 'already computed'}
