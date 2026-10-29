"""Resource limits affect dispatch, never the saved financial contract."""
from datetime import datetime, timezone
import json

from quant_research.continuity import resource_control as resources


def test_live_cap_and_hysteresis_wait_for_recovery(tmp_path):
    memory = iter([(1000, 149), (1000, 199), (1000, 200), (1000, 300)])
    sample = lambda *_: {'external_cpu_mean_cores': 2.4, 'process_peaks': []}
    policy = resources.ResourcePolicy(5, 100, tmp_path / 'sample', tmp_path / 'events',
        memory=lambda: next(memory), sample_reader=sample, logical_processors=12)
    assert policy.decision(0)['reason'] == 'memory_hysteresis'
    assert policy.decision(1)['reason'] == 'memory_hysteresis'
    assert policy.decision(0)['cap'] == 0 and not policy.paused
    decision = policy.decision(0)
    assert decision['cap'] == 5 and decision['cpu_cap'] == 7
    assert decision['projected_available_bytes'] == 200 and decision['memory_dispatch_ready']


def test_running_workers_are_not_subtracted_twice_and_peak_growth_blocks(tmp_path):
    rows = []
    policy = resources.ResourcePolicy(5, 100, tmp_path / 'sample', tmp_path / 'events',
        memory=lambda: (1000, 300),
        sample_reader=lambda *_: {'external_cpu_mean_cores': 2.4, 'process_peaks': rows},
        logical_processors=12)
    assert policy.decision(4)['cap'] == 5  # four workers already reflected in available
    rows.append({'role': 'python_worker', 'peak_working_set_bytes': 101})
    assert policy.decision(4)['cap'] == 0
    assert policy.peak == 101 and not policy.paused


def test_cpu_headroom_and_authorized_ceiling_are_preserved(tmp_path):
    policy = resources.ResourcePolicy(5, 100, tmp_path / 'sample', tmp_path / 'events',
        memory=lambda: (1000, 900),
        sample_reader=lambda *_: {'external_cpu_mean_cores': 2.4, 'process_peaks': []},
        logical_processors=8)
    assert policy.decision(0)['cap'] == 3


def test_missing_or_stale_sampler_never_admits_dispatch(tmp_path):
    sample = tmp_path / 'sample.jsonl'
    sample.write_text(json.dumps({'utc': '2020-01-01T00:00:00+00:00',
        'external_window_seconds': 300, 'external_cpu_mean_cores': 1}) + '\n', encoding='utf8')
    policy = resources.ResourcePolicy(3, 100, sample, tmp_path / 'events',
        memory=lambda: (1000, 900), logical_processors=12)
    result = policy.decision(0)
    assert result['cap'] == 0 and result['reason'] == 'five_minute_telemetry_unavailable'


def test_downshift_only_for_documented_resource_failures(tmp_path):
    policy = resources.ResourcePolicy(5, 100, tmp_path / 'sample', tmp_path / 'events',
        memory=lambda: (1000, 900), sample_reader=lambda *_: {}, logical_processors=12)
    policy.observe_error(ValueError('unrelated correctness failure'), stage='validation')
    assert policy.target == 5
    policy.observe_error({'type': 'OSError', 'message': 'Windows error 10048'}, stage='worker')
    assert policy.target == 3
    policy.observe_error(TimeoutError('MySQL timed out'), stage='N')
    assert policy.target == 2
    policy.observe_error(MemoryError(), stage='M')
    assert policy.target == 1
    events = [json.loads(line) for line in (tmp_path / 'events').read_text(encoding='utf8').splitlines()]
    assert [event['old_target_workers'] for event in events] == [5, 3, 2]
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
    policy = resources.ResourcePolicy(5, 100, tmp_path / 'sample', tmp_path / 'events',
        memory=lambda: (1000, 900), sample_reader=timeout, logical_processors=12, tier_state_path=state)
    assert policy.decision(0)['cap'] == 0
    assert policy.target == 3
    assert policy.decision(0)['cap'] == 0 and policy.target == 3
    restarted = resources.ResourcePolicy(5, 100, tmp_path / 'sample', tmp_path / 'events2',
        memory=lambda: (1000, 900), sample_reader=timeout, logical_processors=12, tier_state_path=state)
    assert restarted.target == 3
