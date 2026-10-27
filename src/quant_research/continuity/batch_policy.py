"""Explicit user-authorized flow policy; never relaxes correctness or CAS.

The scope is lexical and Root-local. Existing gate state, baselines, counters,
blocks and history remain unchanged; speed decisions are recorded separately.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
import json
import os
from pathlib import Path

from .cell_spec import nas_output, pinned
from .contracts import require

_scope = ContextVar('authorized_native_batch_flow', default=None)
AUTHORIZATION = 'user_20261024_native_batch10'
WORKER_AUTHORIZATION = 'user_20261028_native_worker_capacity'


@contextmanager
def authorized_batch(policy_ref, observation_root, *, defer_M_deliveries=False, lane=None):
    policy = json.loads(pinned(policy_ref).read_bytes())
    require(policy.get('schema') == 'native_batch_flow_authorization_v1'
            and policy.get('authorization') in (AUTHORIZATION, WORKER_AUTHORIZATION)
            and policy.get('author') == '/root', 'unknown batch flow authorization')
    if policy['authorization'] == AUTHORIZATION:
        require(policy.get('max_workers') == 3, 'original batch worker scope changed')
    else:
        require(policy.get('max_workers') in (6, 8), 'unknown authorized worker tier')
        text = pinned(policy.get('user_authorization_ref')).read_text(encoding='utf8')
        require('提高Python计算worker上限' in text and '不得拖垮系统' in text,
                'worker policy lacks the explicit user authorization')
    require(policy.get('batch_size') == 10
            and policy.get('subagents') == 0 and policy.get('central_writer') == '/root',
            'batch resource/writer scope changed')
    require(policy.get('correctness_gates') == 'blocking'
            and policy.get('speed_and_flow_gates') == 'record_only'
            and policy.get('batch_signature') is True, 'batch gate classification changed')
    root = nas_output(observation_root)
    root.mkdir(parents=True, exist_ok=True)
    require(type(defer_M_deliveries) is bool and (not defer_M_deliveries or lane),
            'deferred M proposals require an explicit lane')
    token = _scope.set(dict(policy_ref=policy_ref, root=root, owner_pid=os.getpid(),
                           defer_M_deliveries=defer_M_deliveries, lane=lane))
    try:
        yield policy
    finally:
        _scope.reset(token)


def record_flow(reason, *, disposition='record_only', **details):
    scope = _scope.get()
    if scope is None:
        return False
    require(scope['owner_pid'] == os.getpid(), 'flow policy crossed owner process')
    require(disposition in ('record_only', 'cell_STOP'), 'unknown gate disposition')
    record = dict(schema='native_batch_flow_observation_v1', reason=reason,
        disposition=disposition, policy_ref=scope['policy_ref'], owner_pid=os.getpid(),
        UTC=datetime.now(timezone.utc).isoformat(), details=details)
    with (scope['root']/'flow-observations.jsonl').open('a', encoding='utf-8') as stream:
        stream.write(json.dumps(record, ensure_ascii=False, sort_keys=True)+'\n')
    return True


def speed_only(reason):
    """Never classify runtime drift, correctness, unknown or evidence as speed."""
    return reason == 'two_slow_windows' and _scope.get() is not None


def collecting_is_record_only():
    return _scope.get() is not None


def current_policy_ref():
    scope = _scope.get()
    return dict(scope['policy_ref']) if scope else None


def current_observation_root():
    scope = _scope.get()
    require(scope is not None and scope['owner_pid'] == os.getpid(),
            'batch observations require the registered Root owner')
    return str(scope['root'])


def flow_summary_required(lane, run_id):
    """Only record-only flow diagnostics are shared; no financial state cache."""
    scope = _scope.get()
    if scope is None:
        return True
    key = (lane, run_id)
    checked = scope.setdefault('flow_summary_checked', set())
    if key in checked:
        return False
    checked.add(key)
    return True


def stage_M_delivery_proposal(ledger, entry):
    """Durable uncommitted input for the original API; never research progress."""
    scope = _scope.get()
    if scope is None or not scope['defer_M_deliveries']:
        return None
    from ..adapters.storage import read_json, write_json
    from ..core.experiment import canonical_hash
    require(scope['owner_pid'] == os.getpid(), 'only Root can stage an M request')
    lane = getattr(ledger, 'central_lane', None)
    lane = lane or ledger.status()['state']['lane']
    require(lane == scope['lane'] and entry.get('comparison_id')
            and entry.get('economic_review_ref') is None,
            'only raw M delivery requests of this batch lane may be deferred')
    root = scope['root']/'uncommitted-M-delivery-proposals'
    root.mkdir(exist_ok=True)
    path = root/(canonical_hash(entry['item_id'])+'.json')
    row = {key:value for key, value in entry.items() if value is not None}
    proposal = dict(schema='native_uncommitted_M_delivery_proposal_v1',
        lane=lane, policy_ref=scope['policy_ref'], accepted_by_central=False, entry=row)
    if path.exists():
        require(read_json(path) == proposal, 'saved M delivery proposal changed')
    else:
        prior = load_M_delivery_proposals(scope['root'], lane=lane, policy_ref=scope['policy_ref'])
        cells = {record['comparison_id'] for record in prior} | {row['comparison_id']}
        require(len(cells) <= 10, 'M proposal batch exceeds ten distinct cells')
        write_json(path, proposal)
    return row


def load_M_delivery_proposals(observation_root, *, lane, policy_ref):
    from ..adapters.storage import read_json
    root = nas_output(observation_root)/'uncommitted-M-delivery-proposals'
    rows = []
    for path in sorted(root.glob('*.json')):
        value = read_json(path)
        require(value['schema'] == 'native_uncommitted_M_delivery_proposal_v1'
                and value['accepted_by_central'] is False and value['lane'] == lane
                and value['policy_ref'] == policy_ref, 'deferred proposal lineage changed')
        rows.append(value['entry'])
    require(len({row['comparison_id'] for row in rows}) <= 10
            and len({row['item_id'] for row in rows}) == len(rows),
            'duplicate or oversized deferred batch')
    return rows


def completed_M_delivery_proposal(observation_root, *, lane, policy_ref, comparison_id):
    """Select the raw successful M while retaining every earlier failure row."""
    rows = load_M_delivery_proposals(observation_root, lane=lane, policy_ref=policy_ref)
    matching = [row for row in rows if row['comparison_id'] == comparison_id
                and row['item_id'] == comparison_id and row['status'] == 'completed'
                and not row.get('economic_review_ref')]
    require(len(matching) == 1, 'one exact completed raw M proposal is required')
    return matching[0]
