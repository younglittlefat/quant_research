"""Retire an unfinished historical supplement task without claiming completion.

A retired task keeps every comparison, delivery, account, result, failure and
clock record. Its status is no longer ``active``, so it cannot register new work
and no longer blocks a new task in its lane. Nothing is closed out, published
as a research result or counted as complete. The receipt records why and on
whose authorization the task was retired, and is archived and read back.
"""
from datetime import datetime, timezone
from pathlib import Path

from .contracts import require, verify_ref
from ..adapters.storage import ResearchTiming, file_hash, read_json, write_json

SCHEMA = 'historical_supplement_retirement_v1'


def _reference(path):
    path = Path(path)
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def _projections(ledger, lane, run_id):
    """Local task projections that mirror this central body."""
    paths = {ledger.workspace/'artifacts'/'research-sessions'/run_id/'session.json'}
    pointer = ledger.workspace/'artifacts'/'research-sessions'/('active-'+lane+'.json')
    if pointer.is_file():
        target = read_json(pointer)
        if target.get('run_id') == run_id:
            paths.add(Path(target['path']))
    result = []
    for path in sorted(paths):
        if path.is_file() and read_json(path).get('record', {}).get('run_id') == run_id:
            result.append(path)
    return result


def retire_session(ledger, *, run_id, reason, authorization_ref, output):
    """Mark one active historical supplement task ``retired`` and keep all of its evidence."""
    store = getattr(ledger, 'store', None)
    require(store is not None, 'retirement updates the central task record')
    require(str(reason).strip(), 'write why the task is retired')
    verify_ref(authorization_ref, ledger.workspace)
    state = ledger.status()['state']
    lane = state['lane']
    require(not state['lease'], 'another execution holds the lane')
    require(not any(t['status'] in ('planned', 'retryable', 'running') for t in state['trials'].values()),
            'resolve pending trials before retirement')
    key = lane+'/'+run_id
    body, revision = store.get('research_session', key)
    require(body['run_id'] == run_id and body['lane'] == lane, 'task identity differs')
    require(body['scope'] == 'historical_supplement' and body['status'] == 'active',
            'only an active historical supplement task can be retired')
    require(not body.get('pending'), 'task has pending work')
    output = Path(output)
    require(not output.exists(), 'retirement output already exists; keep the earlier attempt')
    timing = Path(body['timing_path'])
    clock_before = _reference(timing) if timing.is_file() else None
    timer = ResearchTiming(timing, run_id=run_id, lane=lane) if clock_before else None
    events = timer._task_events() if timer else []
    clock_open = len(events) == 1 and events[0].get('event') == 'task_started'
    deliveries = body.get('deliveries', [])
    statuses = {}
    for row in deliveries:
        statuses[row.get('status')] = statuses.get(row.get('status'), 0)+1
    receipt = {'schema': SCHEMA, 'run_id': run_id, 'lane': lane, 'scope': body['scope'],
               'started_at': body['started_at'], 'retired_at': datetime.now(timezone.utc).isoformat(),
               'reason': reason, 'authorization_ref': authorization_ref,
               'mandate_sha256': body.get('mandate_sha256'), 'active_version': state['active_version'],
               'period_scope_ref': body.get('period_scope_ref'), 'period_plan_ref': body.get('period_plan_ref'),
               'comparisons': len(body.get('comparisons', [])), 'deliveries': len(deliveries),
               'delivery_status_counts': statuses, 'before_revision': revision,
               'timing_path': str(timing), 'clock_before_ref': clock_before,
               'clock_finished_now': clock_open, 'clock_task_events_before': len(events),
               'completion_claimed': False, 'closeout_published': False,
               'retained': 'all comparisons, deliveries, accounts, results, failures and clock records'}
    output.mkdir(parents=True)
    receipt_path = output/'retirement.json'
    write_json(receipt_path, receipt)
    with store.batch_connections():
        archived = store.archive_evidence([_reference(receipt_path)], ledger.workspace)
    store.put('operational_review', key+'/retirement', {**receipt, 'receipt_ref': _reference(receipt_path)})
    if clock_open:
        timer.finish_task(status='retired')
    updated = {**body, 'status': 'retired', 'retirement_ref': _reference(receipt_path)}
    new_revision = store.put('research_session', key, updated, expected=revision)
    for path in _projections(ledger, lane, run_id):
        write_json(path, {'record': updated, 'revision': new_revision}, compact=True)
    stored, check = store.get('research_session', key)
    require(check == new_revision and stored['status'] == 'retired', 'retirement readback differs')
    return {'run_id': run_id, 'lane': lane, 'status': 'retired', 'retirement_ref': updated['retirement_ref'],
            'comparisons': receipt['comparisons'], 'deliveries': receipt['deliveries'],
            'archive': archived, 'revision': new_revision}
