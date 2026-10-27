"""Resource limits affect dispatch, never the saved financial contract."""
from datetime import datetime, timezone
import json

import pytest

from quant_research.continuity import resource_control as resources


def test_live_cap_and_hysteresis_wait_for_recovery(tmp_path):
    memory = iter([(1000, 190), (1000, 240), (1000, 250), (1000, 450)])
    sample = lambda *_: {'external_cpu_mean_cores': 2.4, 'process_peaks': []}
    policy = resources.ResourcePolicy(6, 100, tmp_path / 'sample', tmp_path / 'events',
        memory=lambda: next(memory), sample_reader=sample, logical_processors=12)
    assert policy.decision(0)['reason'] == 'memory_hysteresis'
    assert policy.decision(1)['reason'] == 'memory_hysteresis'
    assert policy.decision(0)['cap'] == 0 and not policy.paused
    decision = policy.decision(0)
    assert decision['cap'] == 2 and decision['cpu_cap'] == 7 and decision['memory_cap'] == 2


def test_missing_or_stale_sampler_never_admits_dispatch(tmp_path):
    sample = tmp_path / 'sample.jsonl'
    sample.write_text(json.dumps({'utc': '2020-01-01T00:00:00+00:00',
        'external_window_seconds': 300, 'external_cpu_mean_cores': 1}) + '\n', encoding='utf8')
    policy = resources.ResourcePolicy(3, 100, sample, tmp_path / 'events',
        memory=lambda: (1000, 900), logical_processors=12)
    result = policy.decision(0)
    assert result['cap'] == 0 and result['reason'] == 'five_minute_telemetry_unavailable'


def test_downshift_only_for_documented_resource_failures(tmp_path):
    policy = resources.ResourcePolicy(8, 100, tmp_path / 'sample', tmp_path / 'events',
        memory=lambda: (1000, 900), sample_reader=lambda *_: {}, logical_processors=12)
    policy.observe_error(ValueError('unrelated correctness failure'), stage='validation')
    assert policy.target == 8
    policy.observe_error({'type': 'OSError', 'message': 'Windows error 10048'}, stage='worker')
    assert policy.target == 6
    policy.observe_error(TimeoutError('MySQL timed out'), stage='N')
    assert policy.target == 3
    policy.observe_error(MemoryError(), stage='M')
    assert policy.target == 1
    events = [json.loads(line) for line in (tmp_path / 'events').read_text(encoding='utf8').splitlines()]
    assert [event['old_target_workers'] for event in events] == [8, 6, 3]
    assert all(event['automatic_retry'] is False for event in events)


def test_sampler_requires_fresh_full_window_and_uses_complete_tail(tmp_path):
    sample = tmp_path / 'sample.jsonl'
    now = datetime.now(timezone.utc)
    instant = now.isoformat(timespec='microseconds').replace('+00:00', '7+00:00')
    row = {'utc': instant, 'external_window_seconds': 300,
           'external_cpu_mean_cores': 2.5, 'process_peaks': []}
    sample.write_bytes((json.dumps(row) + '\n{"partial":').encode('utf8'))
    assert resources._latest_sample(sample, now) == row


def test_downshift_survives_owner_and_one_sampler_outage_is_one_incident(tmp_path):
    state = tmp_path / 'tier.json'
    def timeout(*_):
        raise TimeoutError('NAS timed out')
    policy = resources.ResourcePolicy(6, 100, tmp_path / 'sample', tmp_path / 'events',
        memory=lambda: (1000, 900), sample_reader=timeout, logical_processors=12, tier_state_path=state)
    assert policy.decision(0)['cap'] == 0
    assert policy.target == 3
    assert policy.decision(0)['cap'] == 0 and policy.target == 3
    restarted = resources.ResourcePolicy(6, 100, tmp_path / 'sample', tmp_path / 'events2',
        memory=lambda: (1000, 900), sample_reader=timeout, logical_processors=12, tier_state_path=state)
    assert restarted.target == 3


def test_production_worker_change_cannot_use_incomplete_ab_evidence(tmp_path):
    from quant_research.continuity.contracts import runtime_identity
    from quant_research.adapters.storage import file_hash, write_json
    from quant_research.core.experiment import canonical_hash

    def ref(path):
        return {'path':str(path.resolve()), 'sha256':file_hash(path), 'bytes':path.stat().st_size}
    auth = tmp_path/'authorization.md'
    auth.write_text('提高Python计算worker上限，利用空闲CPU提速，但不得拖垮系统。', encoding='utf8')
    runtime = canonical_hash(runtime_identity())
    qualification = tmp_path/'qualification.json'
    write_json(qualification, {'schema':'native_worker_same_input_ab_v1','author':'/root','status':'passed',
        'old_workers':3,'new_workers':6,'runtime_sha256':runtime,'production_writes':0,'pairs':[]})
    proof = tmp_path/'transition.json'
    write_json(proof, {'schema':'native_worker_transition_v1','author':'/root','purpose':'production',
        'status':'passed','fixture_root':str(tmp_path.resolve()),'old_entry_version':'a'*64,
        'new_entry_version':'b'*64,'old_workers':3,'new_workers':6,'runtime_sha256':runtime,
        'user_authorization_ref':ref(auth),'qualification_ref':ref(qualification)})
    with pytest.raises(ValueError, match='three original AB/BA/AB pairs'):
        resources.verify_worker_transition(ref(proof), old_entry='a'*64, new_entry='b'*64,
            old_workers=3,new_workers=6,gate_root=tmp_path.parent/'production-gate')
