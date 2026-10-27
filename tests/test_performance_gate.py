"""Temporary local engineering state only; no DB or research execution."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import os
from pathlib import Path
import threading
import uuid

import pytest

from quant_research.adapters.performance_gate import DispatchBlocked, PerformanceGate, PerformanceGateError
from quant_research.adapters.storage import file_hash, write_json


VERSION = 'a' * 64
NEW_VERSION = 'b' * 64
LANE, KEY, STAGE = 'fixture_lane', '242sessions-9NI-cold-compute', 'compute'


def evidence(root, name, value):
    path = root / (name + '.json')
    write_json(path, value)
    return {'path': str(path.resolve()), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def group(root, *, baseline=False, concurrency=1, key=KEY, parallel_pilot=None):
    gate = PerformanceGate(root / 'gate', require_nas=False)
    approval = {
        'schema': 'performance_gate_acceptance_v1', 'lane': LANE, 'comparable_key': key,
        'stage': STAGE, 'entry_version': VERSION, 'max_inflight': concurrency,
        'status': 'passed', 'correctness_passed': True}
    if parallel_pilot is not None:
        approval['parallel_pilot'] = parallel_pilot
    accepted = evidence(root, 'acceptance-' + key, approval)
    original = None
    if baseline:
        samples = []
        for i in range(5):
            row = {'schema': 'performance_gate_observation_v1', 'lane': LANE, 'comparable_key': key,
                   'stage': STAGE, 'entry_version': VERSION, 'cell_id': 'original-' + str(i),
                   'status': 'completed', 'wall_seconds': 100.0,
                   'correctness_passed': True, 'observation_complete': True}
            samples.append({**row, 'evidence_ref': evidence(root, key + '-base-' + str(i), row)})
        original = evidence(root, 'baseline-' + key, {
            'schema': 'performance_gate_baseline_v1', 'lane': LANE, 'comparable_key': key,
            'stage': STAGE, 'entry_version': VERSION, 'samples': samples})
    gate.register(LANE, key, VERSION, accepted, stage=STAGE, max_inflight=concurrency, baseline_ref=original)
    return gate


def state(gate, key=KEY):
    return json.loads((gate._folder(LANE, key) / 'state.json').read_text())['state']


def start(gate, task, *, cell=None, key=KEY, version=VERSION, limit=1):
    pilot = gate.check(LANE, key)['pilot_only']
    return gate.reserve(LANE, key, task, version, cell_id=cell or task, pilot=pilot, max_inflight=limit)


def finish(root, gate, reservation, seconds=100.0, *, status='completed', correct=True,
           complete=True, code=None, name=None):
    current = state(gate, reservation['comparable_key'])
    args = {'status': status, 'wall_seconds': seconds, 'correctness_passed': correct,
            'observation_complete': complete, 'failure_code': code}
    doc = {'schema': 'performance_gate_observation_v1', **reservation, 'stage': current['stage'],
           'entry_version': current['entry_version'], **args}
    ref = evidence(root, name or ('outcome-' + reservation['task_id']), doc)
    return gate.observe(reservation, evidence_ref=ref, **args), ref


def recovery(root, gate, *, version=NEW_VERSION, seconds=100.0, bounded=False):
    current = state(gate)
    common = {'lane': LANE, 'comparable_key': KEY, 'stage': STAGE,
              'block_id': current['block']['id'], 'old_entry_version': current['entry_version']}
    change = evidence(root, 'actual-change', {'repair': 'saved code or I/O finding, fixture only'})
    accepted = evidence(root, 'recovered-acceptance', {
        'schema': 'performance_gate_acceptance_v1', 'lane': LANE, 'comparable_key': KEY,
        'stage': STAGE, 'entry_version': version, 'max_inflight': current['max_inflight'],
        'status': 'passed', 'correctness_passed': True})
    repair = evidence(root, 'repair', {'schema': 'performance_gate_repair_v1', **common,
                      'repair_id': 'repair-1', 'new_entry_version': version, 'change_ref': change,
                      'new_acceptance_ref': accepted})
    sample = {'schema': 'performance_gate_validation_sample_v1', 'lane': LANE,
              'comparable_key': KEY, 'stage': STAGE, 'entry_version': version, 'sample_id': 'finite-1',
              'wall_seconds': seconds, 'status': 'completed', 'correctness_passed': True,
              'observation_complete': True}
    validation = {'schema': 'performance_gate_validation_v1', **common, 'repair_ref': repair,
                  'new_entry_version': version, 'correctness_passed': True, 'observation_complete': True,
                  'limited_validation': True, 'performance_recovered': True, 'bounded_pilot_only': bounded,
                  'samples': [{'sample_id': 'finite-1', 'wall_seconds': seconds,
                               'evidence_ref': evidence(root, 'validation-sample', sample)}]}
    return repair, validation


def test_unused_sibling_entry_upgrade_preserves_prefix_and_cannot_reset_observed_group(tmp_path):
    gate = group(tmp_path)
    sibling = 'unused-sibling'
    group(tmp_path, key=sibling)
    finish(tmp_path, gate, start(gate, 'bad'), status='failed', correct=False, code='correctness')
    repair, validation = recovery(tmp_path, gate, bounded=True)
    validation_ref = evidence(tmp_path, 'finite-validation', validation)
    acceptance = evidence(tmp_path, 'new-unused-acceptance', {
        'schema':'performance_gate_acceptance_v1', 'lane':LANE, 'comparable_key':sibling,
        'stage':STAGE, 'entry_version':NEW_VERSION, 'max_inflight':1,
        'status':'passed', 'correctness_passed':True})
    change = evidence(tmp_path, 'unused-change', {
        'schema':'performance_gate_unused_entry_upgrade_v1', 'author':'/root',
        'lane':LANE, 'comparable_key':sibling, 'stage':STAGE,
        'old_entry_version':VERSION, 'new_entry_version':NEW_VERSION,
        'new_acceptance_ref':acceptance, 'repair_ref':repair, 'validation_ref':validation_ref})
    before = state(gate, sibling)
    folder = gate._folder(LANE, sibling)
    journal, index = (folder/'events.jsonl').read_bytes(), (folder/'completed.jsonl').read_bytes()
    with pytest.raises(PerformanceGateError, match='actually recover'):
        gate.upgrade_unused_entry(LANE, sibling, change_ref=change, acceptance_ref=acceptance)
    assert state(gate, sibling) == before
    gate.recover(LANE, KEY, repair_ref=repair, validation_ref=validation_ref)
    gate.upgrade_unused_entry(LANE, sibling, change_ref=change, acceptance_ref=acceptance)
    after = state(gate, sibling)
    assert after == {**before, 'entry_version':NEW_VERSION, 'acceptance_ref':acceptance}
    assert (folder/'events.jsonl').read_bytes().startswith(journal)
    assert (folder/'completed.jsonl').read_bytes() == index
    assert gate.check(LANE, KEY)['failed_attempts'] == 1
    finish(tmp_path, gate, start(gate, 'observed', key=sibling, version=NEW_VERSION))
    with pytest.raises(PerformanceGateError, match='wholly unstarted'):
        gate.upgrade_unused_entry(LANE, sibling, change_ref=change, acceptance_ref=acceptance)


def test_recovery_preserves_partial_first_five_and_failure_history(tmp_path):
    gate = group(tmp_path)
    for i in range(2):
        finish(tmp_path, gate, start(gate, 'good-'+str(i)), 10.+i)
    finish(tmp_path, gate, start(gate, 'failed'), status='failed', correct=False, code='NI')
    before = state(gate)
    repair, validation = recovery(tmp_path, gate, bounded=True)
    gate.recover(LANE, KEY, repair_ref=repair,
                 validation_ref=evidence(tmp_path, 'finite-result', validation))
    after = state(gate)
    assert after['baseline'] is None
    for key in ('baseline_pending','successful_cells','failed_attempts','unknown_attempts'):
        assert after[key] == before[key]
    assert after['recovery_count'] == before['recovery_count'] + 1
    assert after['block'] is None
    # A repaired entry cannot re-observe the two original successful cells.
    with pytest.raises(PerformanceGateError, match='successful'):
        start(gate, 'new-id', cell='good-0', version=NEW_VERSION)


def test_default_requires_NAS_and_has_no_local_fallback(tmp_path):
    # --basetemp intentionally lives on NAS. Test an explicit local path;
    # constructor rejection must happen before this path could be created.
    drive = Path(os.environ.get('SystemDrive', 'C:') + '/') if os.name == 'nt' else Path('/')
    local = drive / ('performance-gate-must-remain-absent-' + uuid.uuid4().hex)
    with pytest.raises(PerformanceGateError, match='NAS'):
        PerformanceGate(local)
    assert not local.exists()


def test_first_five_successes_freeze_once_and_pilot_is_bounded(tmp_path):
    gate = group(tmp_path, concurrency=3)
    with pytest.raises(DispatchBlocked, match='no baseline'):
        gate.reserve(LANE, KEY, 'not-pilot', VERSION, cell_id='not-pilot')
    with pytest.raises(PerformanceGateError, match='collecting bound'):
        start(gate, 'too-wide', limit=2)
    first = start(gate, 'failure')
    result, _ = finish(tmp_path, gate, first, 0.1, status='failed', code='transient-1')
    assert result['failed_attempts'] == 1 and result['baseline_median_seconds'] is None
    for i, duration in enumerate([10., 20., 30., 40., 50.]):
        result, _ = finish(tmp_path, gate, start(gate, 'success-' + str(i)), duration)
    assert result['baseline_median_seconds'] == 30 and result['successful_cells'] == 5
    with pytest.raises(DispatchBlocked, match='unfinished baseline'):
        gate.reserve(LANE, KEY, 'pilot-after', VERSION, cell_id='pilot-after', pilot=True)
    with pytest.raises(PerformanceGateError, match='already successful'):
        start(gate, 'different-attempt', cell='success-0')
    assert state(gate)['baseline']['samples'][0]['task_id'] == 'success-0'


@pytest.mark.parametrize('parallel_pilot', [None, False])
def test_pilot_stays_serial_without_explicit_parallel_acceptance(tmp_path, parallel_pilot):
    gate = group(tmp_path, concurrency=3, parallel_pilot=parallel_pilot)
    with pytest.raises(PerformanceGateError, match='collecting bound'):
        start(gate, 'unapproved-parallel', limit=2)
    with pytest.raises(DispatchBlocked, match='no baseline'):
        gate.reserve(LANE, KEY, 'not-pilot', VERSION, cell_id='not-pilot', max_inflight=1)


@pytest.mark.parametrize('cap', [2, 3])
def test_explicit_parallel_pilot_uses_only_the_signed_concurrency_bound(tmp_path, cap):
    gate = group(tmp_path, concurrency=cap, parallel_pilot=True)
    with pytest.raises(DispatchBlocked, match='no baseline'):
        gate.reserve(LANE, KEY, 'not-pilot', VERSION, cell_id='not-pilot', max_inflight=cap)
    with pytest.raises(PerformanceGateError, match='collecting bound'):
        start(gate, 'above-signed-cap', limit=cap + 1)
    reservations = [start(gate, 'pilot-' + str(i), limit=cap) for i in range(cap)]
    with pytest.raises(DispatchBlocked, match='inflight bound'):
        start(gate, 'above-inflight', limit=cap)
    for reservation in reservations:
        finish(tmp_path, gate, reservation, 100.)
    for i in range(cap, 5):
        finish(tmp_path, gate, start(gate, 'pilot-' + str(i), limit=cap), 100.)
    assert state(gate)['baseline']['median_seconds'] == 100.
    assert state(gate)['successful_cells'] == 5
    with pytest.raises(DispatchBlocked, match='unfinished baseline'):
        gate.reserve(LANE, KEY, 'pilot-after-freeze', VERSION, cell_id='pilot-after-freeze',
                     pilot=True, max_inflight=cap)
    start(gate, 'formal-after-five', limit=cap)


@pytest.mark.parametrize('flag', [1, 'true'])
def test_parallel_pilot_acceptance_requires_a_real_bool(tmp_path, flag):
    with pytest.raises(PerformanceGateError, match='explicit bool'):
        group(tmp_path, concurrency=3, parallel_pilot=flag)


def test_two_nonoverlapping_slow_windows_and_strict_twenty_percent(tmp_path):
    gate = group(tmp_path, baseline=True)
    for i in range(5):
        result, _ = finish(tmp_path, gate, start(gate, 'threshold-' + str(i)), 120.)
    assert result['allowed'] and not state(gate)['recent_windows'][-1]['slow']
    for i in range(9):
        result, _ = finish(tmp_path, gate, start(gate, 'slow-' + str(i)), 121.)
        assert result['allowed']
    result, _ = finish(tmp_path, gate, start(gate, 'slow-9'), 122.)
    assert result['reason'] == 'two_slow_windows'
    assert result['baseline_median_seconds'] == 100
    windows = state(gate)['recent_windows']
    assert [w['number'] for w in windows] == [2, 3]
    assert not set(s['cell_id'] for s in windows[0]['samples']) & set(s['cell_id'] for s in windows[1]['samples'])
    with pytest.raises(DispatchBlocked, match='two_slow_windows'):
        start(gate, 'blocked')


def test_fast_window_breaks_the_consecutive_slow_streak(tmp_path):
    gate = group(tmp_path, baseline=True)
    for index, duration in enumerate([121.] * 5 + [100.] * 5 + [121.] * 5):
        result, _ = finish(tmp_path, gate, start(gate, str(index)), duration)
    assert result['allowed']


@pytest.mark.parametrize('args,reason,unknown', [
    ({'correct': False}, 'correctness_failed', 0),
    ({'seconds': None, 'complete': False, 'correct': None}, 'missing_or_unclosed_observation', 1),
    ({'seconds': None, 'status': 'unknown', 'complete': False}, 'missing_or_unclosed_observation', 1),
])
def test_bad_or_unknown_observation_stops_immediately_without_zero(tmp_path, args, reason, unknown):
    gate = group(tmp_path)
    result, _ = finish(tmp_path, gate, start(gate, 'first'), **args)
    assert result['reason'] == reason and result['baseline_median_seconds'] is None
    assert result['failed_attempts'] == 1 and result['unknown_attempts'] == unknown
    assert state(gate)['baseline_pending'] == []


def test_repeated_failure_is_counted_but_never_a_fast_success(tmp_path):
    gate = group(tmp_path, baseline=True)
    for index in range(2):
        result, _ = finish(tmp_path, gate, start(gate, str(index)), .1, status='failed', code='same-parser-error')
    assert result['reason'] == 'repeated_failure:same-parser-error' and result['failed_attempts'] == 2
    assert result['successful_cells'] == 0 and state(gate)['window_pending'] == []


def test_version_drift_blocks_and_other_stage_group_is_independent(tmp_path):
    gate = group(tmp_path, baseline=True)
    group(tmp_path, baseline=True, key='different-closure-key')
    with pytest.raises(DispatchBlocked, match='entry_version_drift'):
        start(gate, 'drift', version=NEW_VERSION)
    assert not gate.check(LANE, KEY)['allowed']
    assert gate.check(LANE, 'different-closure-key')['allowed']


def test_concurrent_reservations_cannot_both_dispatch_one_slot(tmp_path):
    gate = group(tmp_path, baseline=True)
    barrier = threading.Barrier(2)
    def request(task):
        barrier.wait()
        try:
            return gate.reserve(LANE, KEY, task, VERSION, cell_id=task)
        except DispatchBlocked:
            return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(request, ['one', 'two']))
    assert sum(r is not None for r in results) == 1
    assert gate.check(LANE, KEY)['pending_count'] == 1


def test_orphan_lock_is_not_deleted_or_automatically_recovered(tmp_path):
    gate = group(tmp_path)
    lock = gate._folder(LANE, KEY) / 'dispatch.lock'
    lock.write_text('old interrupted owner')
    with pytest.raises(DispatchBlocked, match='orphan lock'):
        start(gate, 'cannot-start')
    assert lock.read_text() == 'old interrupted owner'


def test_missing_evidence_persistently_blocks_even_with_free_slots(tmp_path):
    gate = group(tmp_path, baseline=True, concurrency=3)
    reservation = start(gate, 'one', limit=3)
    with pytest.raises(PerformanceGateError):
        gate.observe(reservation, status='completed', wall_seconds=10., correctness_passed=True,
                     observation_complete=True, evidence_ref={'reason': 'trust me'})
    assert gate.check(LANE, KEY)['reason'] == 'missing_or_invalid_observation_evidence'
    assert gate.check(LANE, KEY)['pending_count'] == 1
    with pytest.raises(DispatchBlocked):
        start(gate, 'two', limit=3)


@pytest.mark.parametrize('seconds', [0, -1, float('nan'), float('inf'), True])
def test_invalid_wall_is_not_converted_to_zero_or_allowed_expansion(tmp_path, seconds):
    gate = group(tmp_path, baseline=True, concurrency=3)
    reservation = start(gate, 'one', limit=3)
    with pytest.raises(PerformanceGateError, match='wall must'):
        gate.observe(reservation, status='completed', wall_seconds=seconds,
                     correctness_passed=True, observation_complete=True, evidence_ref=None)
    assert gate.check(LANE, KEY)['reason'] == 'invalid_observation'
    assert gate.check(LANE, KEY)['pending_count'] == 1


def test_close_is_exactly_idempotent_and_changed_close_blocks(tmp_path):
    gate = group(tmp_path, baseline=True)
    reservation = start(gate, 'one')
    first, _ = finish(tmp_path, gate, reservation)
    repeated, _ = finish(tmp_path, gate, reservation)
    assert first == repeated and repeated['successful_cells'] == 1
    with pytest.raises(PerformanceGateError, match='closed attempt changed'):
        finish(tmp_path, gate, reservation, 101., name='different-outcome')
    assert gate.check(LANE, KEY)['reason'] == 'closed_attempt_changed'


def test_snapshot_or_journal_damage_fails_closed(tmp_path):
    gate = group(tmp_path)
    path = gate._folder(LANE, KEY) / 'state.json'
    snapshot = json.loads(path.read_text())
    snapshot['state']['successful_cells'] = 999
    write_json(path, snapshot)
    with pytest.raises(PerformanceGateError, match='disagree'):
        gate.check(LANE, KEY)


def test_schema_linked_recovery_preserves_baseline_and_releases_only_after_validation(tmp_path):
    gate = group(tmp_path, baseline=True)
    with pytest.raises(DispatchBlocked):
        start(gate, 'drift', version=NEW_VERSION)
    original_baseline = deepcopy(state(gate)['baseline'])
    original_acceptance = deepcopy(state(gate)['acceptance_ref'])
    original_baseline_ref = deepcopy(state(gate)['baseline_source_ref'])
    repair, validation = recovery(tmp_path, gate)
    wrong = deepcopy(validation); wrong['correctness_passed'] = False
    with pytest.raises(PerformanceGateError, match='validation required'):
        gate.recover(LANE, KEY, repair_ref=repair, validation_ref=evidence(tmp_path, 'bad-validation', wrong))
    assert not gate.check(LANE, KEY)['allowed']
    gate.recover(LANE, KEY, repair_ref=repair, validation_ref=evidence(tmp_path, 'good-validation', validation))
    assert gate.check(LANE, KEY, NEW_VERSION)['allowed']
    assert state(gate)['baseline'] == original_baseline
    assert state(gate)['baseline_source_ref'] == original_baseline_ref
    assert state(gate)['recovery_count'] == 1
    accepted = json.loads(Path(repair['path']).read_text())['new_acceptance_ref']
    with pytest.raises(PerformanceGateError, match='acceptance does not bind'):
        gate.register(LANE, KEY, NEW_VERSION, original_acceptance, stage=STAGE,
                      baseline_ref=original_baseline_ref)
    assert gate.register(LANE, KEY, NEW_VERSION, accepted, stage=STAGE,
                         baseline_ref=original_baseline_ref)['allowed']
    start(gate, 'new-entry', version=NEW_VERSION)


def test_worker_transition_is_fixture_bound_and_preserves_existing_gate_history(tmp_path):
    from quant_research.continuity.contracts import runtime_identity
    from quant_research.continuity.resource_control import verify_worker_transition
    from quant_research.core.experiment import canonical_hash

    gate = group(tmp_path, baseline=True, concurrency=3, parallel_pilot=True)
    with pytest.raises(DispatchBlocked):
        start(gate, 'drift-for-workers', version=NEW_VERSION, limit=3)
    before = deepcopy(state(gate))
    folder = gate._folder(LANE, KEY)
    journal, index = (folder/'events.jsonl').read_bytes(), (folder/'completed.jsonl').read_bytes()
    auth = tmp_path/'user-authorization.md'
    auth.write_text('提高Python计算worker上限，利用空闲CPU提速，但不得拖垮系统。', encoding='utf8')
    auth_ref = {'path':str(auth.resolve()),'sha256':file_hash(auth),'bytes':auth.stat().st_size}
    transition = evidence(tmp_path, 'worker-transition', {
        'schema':'native_worker_transition_v1','author':'/root','purpose':'engineering_fixture',
        'status':'fixture_bootstrap','fixture_root':str(tmp_path.resolve()),
        'old_entry_version':VERSION,'new_entry_version':NEW_VERSION,'old_workers':3,'new_workers':6,
        'runtime_sha256':canonical_hash(runtime_identity()),'user_authorization_ref':auth_ref})
    with pytest.raises(ValueError, match='production gate'):
        verify_worker_transition(transition, old_entry=VERSION, new_entry=NEW_VERSION,
            old_workers=3, new_workers=6, gate_root=tmp_path.parent/'outside-fixture')
    repair_ref, validation = recovery(tmp_path, gate)
    repair = json.loads(Path(repair_ref['path']).read_text())
    accepted = json.loads(Path(repair['new_acceptance_ref']['path']).read_text())
    accepted.update(max_inflight=6, parallel_pilot=True, worker_transition_ref=transition)
    repair.update(new_acceptance_ref=evidence(tmp_path, 'six-worker-acceptance', accepted),
                  worker_transition_ref=transition)
    repair_ref = evidence(tmp_path, 'six-worker-repair', repair)
    validation['repair_ref'] = repair_ref
    gate.recover(LANE, KEY, repair_ref=repair_ref,
                 validation_ref=evidence(tmp_path, 'six-worker-validation', validation))
    after = state(gate)
    for key in ('baseline','baseline_source_ref','baseline_pending','successful_cells',
                'failed_attempts','unknown_attempts','window_count','parallel_pilot'):
        assert after[key] == before[key]
    assert after['max_inflight'] == 6 and after['recovery_count'] == before['recovery_count'] + 1
    assert (folder/'events.jsonl').read_bytes().startswith(journal)
    assert (folder/'completed.jsonl').read_bytes().startswith(index)
    assert gate.register(LANE, KEY, NEW_VERSION, repair['new_acceptance_ref'], stage=STAGE,
                         max_inflight=6, baseline_ref=before['baseline_source_ref'])['allowed']


@pytest.mark.parametrize('field,value', [
    ('schema', 'unapproved'), ('lane', 'another_lane'), ('comparable_key', 'another_key'),
    ('stage', 'research_delivery'), ('entry_version', VERSION), ('max_inflight', 2),
    ('status', 'failed'), ('correctness_passed', 1),
])
def test_recovery_new_acceptance_cannot_change_group_or_concurrency(tmp_path, field, value):
    gate = group(tmp_path, baseline=True)
    with pytest.raises(DispatchBlocked):
        start(gate, 'drift', version=NEW_VERSION)
    old = deepcopy(state(gate))
    repair_ref, validation = recovery(tmp_path, gate)
    repair = json.loads(Path(repair_ref['path']).read_text())
    accepted = json.loads(Path(repair['new_acceptance_ref']['path']).read_text())
    accepted[field] = value
    repair['new_acceptance_ref'] = evidence(tmp_path, 'wrong-new-acceptance', accepted)
    repair_ref = evidence(tmp_path, 'wrong-repair', repair)
    validation['repair_ref'] = repair_ref
    with pytest.raises(PerformanceGateError, match='new acceptance does not bind'):
        gate.recover(LANE, KEY, repair_ref=repair_ref,
                     validation_ref=evidence(tmp_path, 'wrong-acceptance-validation', validation))
    assert state(gate) == old


@pytest.mark.parametrize('use_old_ref', [False, True])
def test_new_version_recovery_requires_new_acceptance(tmp_path, use_old_ref):
    gate = group(tmp_path, baseline=True)
    with pytest.raises(DispatchBlocked):
        start(gate, 'drift', version=NEW_VERSION)
    repair_ref, validation = recovery(tmp_path, gate)
    repair = json.loads(Path(repair_ref['path']).read_text())
    if use_old_ref:
        repair['new_acceptance_ref'] = state(gate)['acceptance_ref']
    else:
        del repair['new_acceptance_ref']
    repair_ref = evidence(tmp_path, 'missing-new-acceptance', repair)
    validation['repair_ref'] = repair_ref
    with pytest.raises(PerformanceGateError, match='requires a new acceptance'):
        gate.recover(LANE, KEY, repair_ref=repair_ref,
                     validation_ref=evidence(tmp_path, 'missing-acceptance-validation', validation))
    assert not gate.check(LANE, KEY)['allowed']


def test_same_version_recovery_can_keep_original_acceptance(tmp_path):
    gate = group(tmp_path, baseline=True)
    finish(tmp_path, gate, start(gate, 'incorrect'), correct=False)
    original = deepcopy(state(gate))
    repair_ref, validation = recovery(tmp_path, gate, version=VERSION)
    repair = json.loads(Path(repair_ref['path']).read_text())
    del repair['new_acceptance_ref']
    repair_ref = evidence(tmp_path, 'same-version-repair', repair)
    validation['repair_ref'] = repair_ref
    gate.recover(LANE, KEY, repair_ref=repair_ref,
                 validation_ref=evidence(tmp_path, 'same-version-validation', validation))
    assert state(gate)['acceptance_ref'] == original['acceptance_ref']
    assert state(gate)['baseline'] == original['baseline']
    assert gate.register(LANE, KEY, VERSION, original['acceptance_ref'], stage=STAGE,
                         baseline_ref=original['baseline_source_ref'])['allowed']
    start(gate, 'after-same-version-repair')


def test_recovery_cannot_enable_parallel_pilot_on_an_existing_serial_group(tmp_path):
    gate = group(tmp_path, concurrency=3)
    finish(tmp_path, gate, start(gate, 'incorrect'), correct=False)
    original = deepcopy(state(gate))
    repair_ref, validation = recovery(tmp_path, gate, bounded=True)
    repair = json.loads(Path(repair_ref['path']).read_text())
    accepted = json.loads(Path(repair['new_acceptance_ref']['path']).read_text())
    accepted['parallel_pilot'] = True
    repair['new_acceptance_ref'] = evidence(tmp_path, 'concurrency-changing-acceptance', accepted)
    repair_ref = evidence(tmp_path, 'concurrency-changing-repair', repair)
    validation['repair_ref'] = repair_ref
    with pytest.raises(PerformanceGateError, match='cannot change registered pilot concurrency'):
        gate.recover(LANE, KEY, repair_ref=repair_ref,
                     validation_ref=evidence(tmp_path, 'concurrency-changing-validation', validation))
    assert state(gate) == original


def test_reason_only_slow_validation_and_wrong_block_cannot_unlock(tmp_path):
    gate = group(tmp_path, baseline=True)
    with pytest.raises(DispatchBlocked):
        start(gate, 'drift', version=NEW_VERSION)
    reason = evidence(tmp_path, 'reason', {'reason': 'please continue'})
    with pytest.raises(PerformanceGateError):
        gate.recover(LANE, KEY, repair_ref=reason, validation_ref=reason)
    repair, validation = recovery(tmp_path, gate, seconds=121.)
    with pytest.raises(PerformanceGateError, match='still exceeds'):
        gate.recover(LANE, KEY, repair_ref=repair, validation_ref=evidence(tmp_path, 'too-slow', validation))
    repair, validation = recovery(tmp_path, gate)
    validation['block_id'] = 'other-block'
    with pytest.raises(PerformanceGateError, match='linkage'):
        gate.recover(LANE, KEY, repair_ref=repair, validation_ref=evidence(tmp_path, 'wrong-block', validation))
    assert not gate.check(LANE, KEY)['allowed']


def test_recovery_does_not_discard_inflight_or_authorize_no_baseline_expansion(tmp_path):
    gate = group(tmp_path)
    reservation = start(gate, 'inflight')
    with pytest.raises(DispatchBlocked):
        start(gate, 'drift', version=NEW_VERSION)
    repair, validation = recovery(tmp_path, gate, bounded=True)
    with pytest.raises(PerformanceGateError, match='closed inflight'):
        gate.recover(LANE, KEY, repair_ref=repair, validation_ref=evidence(tmp_path, 'still-inflight', validation))
    finish(tmp_path, gate, reservation, None, status='unknown', complete=False, code='unknown-clock')
    repair, validation = recovery(tmp_path, gate, bounded=True)
    result = gate.recover(LANE, KEY, repair_ref=repair, validation_ref=evidence(tmp_path, 'pilot-only', validation))
    assert result['pilot_only'] and result['baseline_median_seconds'] is None
    with pytest.raises(DispatchBlocked, match='no baseline'):
        gate.reserve(LANE, KEY, 'not-pilot', NEW_VERSION, cell_id='not-pilot')


@pytest.mark.parametrize('filename', ['events.jsonl', 'completed.jsonl'])
def test_any_old_historical_byte_change_fails_even_with_unchanged_head(tmp_path, filename):
    gate = group(tmp_path, baseline=True)
    finish(tmp_path, gate, start(gate, 'one'))
    finish(tmp_path, gate, start(gate, 'two'))
    path = gate._folder(LANE, KEY) / filename
    raw = path.read_bytes()
    # Even whitespace in the oldest record is bound. Keep the latest line and
    # every snapshot byte unchanged, unlike a head-only verification test.
    first, rest = raw.split(b'\n', 1)
    path.write_bytes(first + b' ' + b'\n' + rest)
    with pytest.raises(PerformanceGateError, match='historical bytes changed'):
        gate.check(LANE, KEY)


def test_completed_index_keeps_exact_duplicate_protection_out_of_snapshot(tmp_path):
    gate = group(tmp_path, baseline=True)
    for i in range(12):
        finish(tmp_path, gate, start(gate, 'task-' + str(i), cell='cell-' + str(i)))
    current = state(gate)
    assert 'finished' not in current and 'accepted_cells' not in current and 'failure_codes' not in current
    assert len(current['window_pending']) == 2 and len(current['recent_windows']) == 2
    with pytest.raises(PerformanceGateError, match='task attempt already recorded'):
        start(gate, 'task-0', cell='different-cell')
    with pytest.raises(PerformanceGateError, match='already successful'):
        start(gate, 'new-attempt', cell='cell-0')


def test_index_write_without_matching_journal_and_snapshot_cannot_dispatch(tmp_path):
    gate = group(tmp_path, baseline=True)
    path = gate._folder(LANE, KEY) / 'completed.jsonl'
    with path.open('ab') as stream:
        stream.write(b'{"interrupted":true}\n')
    with pytest.raises(PerformanceGateError, match='historical bytes changed'):
        start(gate, 'cannot-start')
