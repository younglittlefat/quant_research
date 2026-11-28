import json
import pytest

from engineering import service_wall_census as census


def test_report_economics_uses_bound_normal_base_and_authenticates_manifest():
    crypto = pytest.importorskip('cryptography.hazmat.primitives.asymmetric.ed25519')
    from cryptography.exceptions import InvalidSignature
    from quant_research.core.experiment import canonical_hash
    from quant_research_backtest_service.protocol import sign_manifest

    key = crypto.Ed25519PrivateKey.generate()
    trust = {'eng': key.public_key().public_bytes_raw().hex()}
    scope = {'key_id': 'eng', 'environment': 'engineering', 'build_sha256': '3'*64}
    ids = {'trial_id': 't', 'run_id': '1'*32, 'plan_sha256': '2'*64, 'definition_sha256': '4'*64}
    base = {'annual_return_gap': -0.02}
    ev = {'cohorts': {'base:candidate': {'sessions': 243}}, 'comparisons': {
          'base:candidate': base, 'base:candidate_cost': {'annual_return_gap': -0.03}},
          'original_review_sha256': '5'*64}
    record = {**ids, 'outcome_sha256': canonical_hash(ev),
              'envelope': sign_manifest({**scope, **ids, 'evaluation': ev}, key)}
    assert census.signed_comparison(record, scope, trust)['comparison'] == base
    with pytest.raises(ValueError, match='another observation'):
        census.signed_comparison({**record, 'run_id': '9'*32}, scope, trust)
    ev['comparisons']['base:candidate']['annual_return_gap'] = 1
    with pytest.raises(InvalidSignature):
        census.signed_comparison(record, scope, trust)


def stamp(seconds):
    return f'2026-11-28T00:00:{seconds:02}+00:00'


def event(sequence, state, at, seconds=None, failure=None):
    return {'sequence': sequence, 'state': state, 'updated_at': stamp(at), 'stage_seconds': seconds,
            'failure': failure, 'event_sha256': str(sequence) * 64}


def test_worker_retry_uses_timestamps_and_preserves_failed_stage():
    records = [event(0, 'queued', 0), event(1, 'replaying', 2), event(2, 'replay_failed', 5, 2.5, 'network'),
               event(3, 'queued', 10), event(4, 'verifying', 20), event(5, 'sealing', 22, 1.1),
               event(6, 'succeeded', 26, 3.3), event(7, 'succeeded', 30)]
    failed, resumed = census.attempts(records)
    assert (failed['queue_seconds'], failed['worker_elapsed_seconds'], failed['failure']) == (2, 3, 'network')
    assert (resumed['queue_seconds'], resumed['worker_elapsed_seconds'], resumed['terminal_at']) == (10, 6, stamp(26))
    assert [p['reported_phase'] for p in resumed['stage_measurements']] == ['verifying', 'sealing']
    assert [p['seconds'] for p in resumed['stage_measurements']] == [1.1, 3.3]
    first_preflight_failure = census.attempts([event(0, 'queued', 0), event(1, 'replay_failed', 5, 4)])[0]
    assert first_preflight_failure['worker_elapsed_seconds'] is None


def test_closed_original_task_is_a_shared_clock_and_never_a_cell(tmp_path):
    old = tmp_path / 'real-clock.jsonl'
    lines = [{'event': 'task_started', 'run_id': 'a', 'at': stamp(2)},
             {'event': 'finished', 'run_id': 'a', 'phase': 'execution', 'started_at': stamp(3),
              'finished_at': stamp(5), 'wall_seconds': 2, 'status': 'completed'},
             {'event': 'task_finished', 'run_id': 'a', 'at': stamp(8), 'wall_seconds': 6, 'status': 'completed'}]
    old.write_text('\n'.join(map(json.dumps, lines)), encoding='utf8')
    observations = list(census._official_clock({'run_id': 'a', 'lane': 'lane'}, census.reference(old), None))
    assert [row['wall_seconds'] for row in observations] == [6, 2]
    assert all(row['attribution'] == 'shared_scope_no_cell_allocation' for row in observations)


def test_strategy_dispatch_anchors_stay_separate_from_inner_subtotals(tmp_path):
    old = tmp_path / 'machine-observations-five-v1.json'
    operation = {'phase': 'batch_dispatch', 'started_at': stamp(2), 'finished_at': stamp(9),
                 'wall_seconds': 7, 'status': 'completed'}
    old.write_text(json.dumps({'items': [{'item': 'i1', 'public_operation': operation,
        'inner_dispatch': {'wall_seconds': 3}, 'collection': {'seconds': 4}}],
        'operation_events': [{**operation, 'status': 'failed'}]}), encoding='utf8')
    observations, errors = census.original_shared({'official_run_refs': [{'run_id': 'a', 'lane': 'lane',
        'timing_refs': [census.reference(old)]}]}, None)
    assert not errors
    assert [(row['boundary'], row['item_id'], row['wall_seconds']) for row in observations] == [
        ('strategy_dispatch', 'i1', 7), ('strategy_stage_or_subtotal', 'i1', 3),
        ('strategy_stage_or_subtotal', 'i1', 4), ('operation_interval', None, 7)]
    assert (observations[0]['started_at'], observations[0]['finished_at']) == (stamp(2), stamp(9))
    assert (observations[-1]['label'], observations[-1]['state']) == ('batch_dispatch', 'failed')


def test_partly_run_batch_and_original_gap_do_not_have_scope_completion_wall(tmp_path):
    root = tmp_path / 'batch'
    folder = root / ('a' * 64)
    folder.mkdir(parents=True)
    plan = {'plan_sha256': folder.name, 'trial_id': 'trial-1', 'definition_sha256': 'b'*64}
    (root / 'batch-selection.json').write_text(json.dumps({'schema': 'qr-backtest-period-batch-v1',
            'environment': 'engineering', 'plans': [plan, {**plan, 'trial_id': 'trial-2', 'plan_sha256': 'c'*64}]}), encoding='utf8')
    rid = '1' * 32
    body = {**plan, 'run_id': rid, 'observed_at': stamp(8), 'event': 'verified', 'envelope': {'preserved': 1}}
    (folder / '001.json').write_text(json.dumps(body), encoding='utf8')
    batches, evidence = census.collect_batches([root])
    assert batches[0]['state'] == 'partial' and batches[0]['verified_plans'] == 1
    assert 'envelope' not in evidence['trial-1'][0]
    shared = {'run_id': 'r', 'item_id': 'i1', 'boundary': 'strategy_dispatch', 'wall_seconds': 16}
    before = {'cells': [{'comparison_id': 'trial-1', 'run_id': 'r', 'lane': 'l', 'cohort': 'a', 'candidate_id': 'c1',
                        'item_id': 'i1', 'original_state': 'completed', 'historical_item_wall_seconds': 4},
                       {'comparison_id': 'trial-2', 'lane': 'l', 'cohort': 'b', 'candidate_id': 'c1',
                        'item_id': 'i1', 'original_state': 'completed', 'historical_item_wall_seconds': 5}],
              'gaps': [{'comparison_id': None, 'lane': 'l', 'cohort': 'c', 'candidate_id': 'c1',
                       'item_id': 'i1', 'original_state': 'original_gap'}], 'shared': [shared], 'shared_source_errors': []}
    journals = {'engineering': {rid: [event(0, 'queued', 0), event(1, 'replaying', 2), event(2, 'succeeded', 7)]}}
    result = census.summarize(before, batches, evidence, journals)
    overall = result['groups']['lane'][0]
    assert overall['service_individual_created_to_success'] == {'n': 1, 'median_seconds': 7}
    assert overall['service_scope_completion_span']['elapsed_seconds'] is None
    strategy = result['groups']['strategy'][0]
    assert strategy['item_ids'] == ['i1'] and strategy['historical_strategy_shared_timings'] == [shared]
    assert result['counts'] == {'verified': 1, 'not_yet_observed': 1, 'original_gap': 1}
    assert result['cells'][0]['paired_speed_ratio'] is None


def test_completed_strategy_wall_uses_first_accept_and_last_signature():
    cells, observations, jobs = [], {}, {}
    for trial, created, completed in [('a', 2, 9), ('b', 7, 15)]:
        cells.append({'comparison_id': trial, 'lane': 'l', 'cohort': trial, 'candidate_id': 'c1', 'item_id': 'i1',
                      'original_state': 'completed', 'historical_item_wall_seconds': 3})
        observations[trial] = [{'run_id': trial, 'service_environment': 'engineering', 'event': 'verified', 'observed_at': stamp(19)}]
        jobs[trial] = [event(0, 'queued', created), event(1, 'replaying', created + 1), event(2, 'succeeded', completed)]
    result = census.summarize({'cells': cells, 'gaps': [], 'shared': [], 'shared_source_errors': []}, [],
                              observations, {'engineering': jobs})
    window = result['groups']['strategy'][0]['service_scope_completion_span']
    assert window['scope_complete'] and window['elapsed_seconds'] == 13
    assert (window['earliest_created_at'], window['latest_verified_job_completion_at']) == (stamp(2), stamp(15))
