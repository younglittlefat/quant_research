"""An admitted family cannot erase an old gate's history or unresolved STOP."""
from copy import deepcopy
import json
from types import SimpleNamespace

import pytest

from quant_research.continuity.model_transition import verify_preserved_gate
from quant_research.continuity import model_transition
from quant_research.continuity import batch_policy
from quant_research.continuity.cell_pipeline import reference
from quant_research.adapters import storage


class SavedGateFolder:
    def __init__(self, contents):
        self.contents = contents

    def __truediv__(self, name):
        return SimpleNamespace(read_bytes=lambda: self.contents[name])


def check(monkeypatch, *, before_change=None, change=None, recovered=False, broken_prefix=False):
    before = dict(lane='bank_fire_cashflow', comparable_key='original-Base', stage='compute',
                  max_inflight=3, parallel_pilot=True, baseline_source_ref=None,
                  baseline={'median_seconds': 12.5}, baseline_pending=[], successful_cells=91,
                  failed_attempts=2, unknown_attempts=1, window_count=17, pending={}, block=None,
                  recovery_count=3, entry_version='old')
    if before_change:
        before_change(before)
    after = deepcopy(before)
    if recovered:
        after.update(entry_version='new', recovery_count=4)
    if change:
        change(after)
    prefix = b'original immutable observation\n'
    contents = {'events.jsonl': prefix+b'recovered\n', 'completed.jsonl':prefix}
    if broken_prefix:
        contents['events.jsonl'] = b'replacement observation\n'
    gate = SimpleNamespace(_folder=lambda *args:SavedGateFolder(contents))
    monkeypatch.setattr(storage, 'read_json', lambda path:{'state':after})
    monkeypatch.setattr(model_transition, 'read_bytes_ref', lambda ref:prefix)
    snapshots = {'original-Base':dict(state_ref='state',events_ref='events',completed_ref='completed')}
    original = dict(lane='bank_fire_cashflow', comparable_key='original-Base')
    verify_preserved_gate(gate, original, snapshots, lambda ref:{'state':before})


def test_retired_group_and_original_shared_recovery_retain_history(monkeypatch):
    check(monkeypatch)
    check(monkeypatch, recovered=True)


@pytest.mark.parametrize('field,value', [
    ('successful_cells',0), ('failed_attempts',0), ('unknown_attempts',0),
    ('window_count',0), ('baseline',{'median_seconds':1.0}),
    ('baseline_source_ref',{'replacement':True}), ('max_inflight',2),
    ('pending',{'live':{}}), ('block',{'reason':'unresolved correctness failure'}),
    ('recovery_count',4),
])
def test_history_loss_or_unresolved_work_stops(monkeypatch, field, value):
    with pytest.raises(Exception):
        check(monkeypatch, change=lambda state:state.update({field:value}))


def test_recovery_count_and_raw_prefix_are_required(monkeypatch):
    with pytest.raises(Exception):
        check(monkeypatch, recovered=True, change=lambda state:state.update(recovery_count=3))
    with pytest.raises(Exception):
        check(monkeypatch, broken_prefix=True)


@pytest.fixture
def authorized_flow(monkeypatch, tmp_path):
    policy = dict(schema='native_batch_flow_authorization_v1',
                  authorization=batch_policy.AUTHORIZATION, author='/root',
                  batch_size=10, max_workers=3, subagents=0, central_writer='/root',
                  correctness_gates='blocking', speed_and_flow_gates='record_only',
                  batch_signature=True)
    policy_path = tmp_path / 'policy.json'
    policy_path.write_text(json.dumps(policy), encoding='utf-8')
    monkeypatch.setattr(batch_policy, 'nas_output', lambda value: tmp_path / 'flow')
    with batch_policy.authorized_batch(reference(policy_path), tmp_path / 'flow',
                                       lane='bank_fire_cashflow'):
        yield tmp_path / 'flow'


def test_unchanged_speed_stop_is_recorded_only_in_authorized_batch(monkeypatch, authorized_flow):
    block = {'id': 'saved-stop', 'reason': 'two_slow_windows', 'entry_version': 'old'}
    check(monkeypatch, before_change=lambda state: state.update(block=block))
    events = [json.loads(line) for line in
              (authorized_flow / 'flow-observations.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(events) == 1
    assert events[0]['reason'] == 'two_slow_windows'
    assert events[0]['details']['retained_block'] == block


def test_speed_stop_without_batch_authorization_remains_blocked(monkeypatch):
    with pytest.raises(Exception):
        check(monkeypatch, before_change=lambda state: state.update(
            block={'id': 'saved-stop', 'reason': 'two_slow_windows'}))


@pytest.mark.parametrize('reason', ['invalid_observation', 'entry_version_drift', 'unknown'])
def test_non_speed_stop_remains_blocked_in_authorized_batch(monkeypatch, authorized_flow, reason):
    with pytest.raises(Exception):
        check(monkeypatch, before_change=lambda state: state.update(
            block={'id': 'saved-stop', 'reason': reason}))


def test_authorization_cannot_change_or_clear_old_stop(monkeypatch, authorized_flow):
    block = {'id': 'saved-stop', 'reason': 'two_slow_windows'}
    for replacement in (None, {'id': 'different-stop', 'reason': 'two_slow_windows'}):
        with pytest.raises(Exception):
            check(monkeypatch, before_change=lambda state: state.update(block=block),
                  change=lambda state: state.update(block=replacement))


def test_authorization_cannot_hide_pending_work(monkeypatch, authorized_flow):
    with pytest.raises(Exception):
        check(monkeypatch, before_change=lambda state: state.update(
            pending={'live-attempt': {}}, block={'reason': 'two_slow_windows'}))
