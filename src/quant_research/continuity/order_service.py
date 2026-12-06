"""Dispatch a frozen research account matrix to the daily Rust service."""
import json
from pathlib import Path
import subprocess
import sys

from .contracts import require


def uses_orders(ledger):
    lanes = json.loads((Path(__file__).resolve().parents[1] / 'data/rust_order_lanes.json').read_bytes())
    return getattr(ledger, 'central_lane', None) in lanes and not getattr(ledger, 'fixture_id', None)


def reject_legacy_dispatch(ledger):
    require(not uses_orders(ledger), 'Use research run with the frozen Rust order plan for this lane')


def submit(ledger, *, trial_id, definition_sha256, idempotency_key):
    from .session import require_session
    state = ledger.status()['state']
    ledger._preflight(state)
    task = require_session(ledger, state, batch=True)
    require(task and task['status'] == 'active', 'Rust research submission requires its active frozen task')
    mandate = ledger.mandate(state)
    if mandate.get('efficiency_policy', {}).get('execution_mode') == 'signed_service_batch_v1':
        from .provider_binding import _signed_service_scope
        _, plans, _, _ = _signed_service_scope(task, mandate, ledger.workspace)
        require(any((plan['trial_id'], plan['definition_sha256']) == (trial_id, definition_sha256)
                    for plan in plans.values()), 'Rust order plan differs from the frozen signed batch')
    script = ledger.workspace / 'ops/backtest_service/routing.py'
    response = subprocess.check_output([sys.executable, '-s', '-B', str(script), 'research-submit',
        ledger.central_lane, task['run_id'], trial_id, definition_sha256, idempotency_key], cwd=ledger.workspace)
    return json.loads(response)
