"""An admitted family cannot erase an old gate's history or unresolved STOP."""
from copy import deepcopy
from types import SimpleNamespace

import pytest

from quant_research.continuity.model_transition import verify_preserved_gate
from quant_research.continuity import model_transition
from quant_research.adapters import storage


class SavedGateFolder:
    def __init__(self, contents):
        self.contents = contents

    def __truediv__(self, name):
        return SimpleNamespace(read_bytes=lambda: self.contents[name])


def check(monkeypatch, *, change=None, recovered=False, broken_prefix=False):
    before = dict(lane='bank_fire_cashflow', comparable_key='original-Base', stage='compute',
                  max_inflight=3, parallel_pilot=True, baseline_source_ref=None,
                  baseline={'median_seconds': 12.5}, baseline_pending=[], successful_cells=91,
                  failed_attempts=2, unknown_attempts=1, window_count=17, pending={}, block=None,
                  recovery_count=3, entry_version='old')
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
