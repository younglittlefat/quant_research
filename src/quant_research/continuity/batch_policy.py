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


@contextmanager
def authorized_batch(policy_ref, observation_root):
    policy = json.loads(pinned(policy_ref).read_bytes())
    require(policy.get('schema') == 'native_batch_flow_authorization_v1'
            and policy.get('authorization') == AUTHORIZATION
            and policy.get('author') == '/root', 'unknown batch flow authorization')
    require(policy.get('batch_size') == 10 and policy.get('max_workers') == 3
            and policy.get('subagents') == 0 and policy.get('central_writer') == '/root',
            'batch resource/writer scope changed')
    require(policy.get('correctness_gates') == 'blocking'
            and policy.get('speed_and_flow_gates') == 'record_only'
            and policy.get('batch_signature') is True, 'batch gate classification changed')
    root = nas_output(observation_root)
    root.mkdir(parents=True, exist_ok=True)
    token = _scope.set(dict(policy_ref=policy_ref, root=root, owner_pid=os.getpid()))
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
