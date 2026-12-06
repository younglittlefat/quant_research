"""Dispatch a frozen research account matrix to the daily Rust service."""
from quant_research_backtest_service.daily import RUST_LANES, research_submit

from .contracts import require


def uses_orders(ledger):
    return getattr(ledger, 'central_lane', None) in RUST_LANES and not getattr(ledger, 'fixture_id', None)


def reject_legacy_dispatch(ledger):
    require(not uses_orders(ledger), 'Use research run with the frozen Rust order plan for this lane')


def submit(ledger, *, trial_id, definition_sha256, idempotency_key):
    from .session import require_session
    state = ledger.status()['state']
    ledger._preflight(state)
    task = require_session(ledger, state, batch=True, order_plan=(trial_id, definition_sha256))
    require(task and task['status'] == 'active', 'Rust research submission requires its active frozen task')
    return research_submit(ledger.central_lane, task['run_id'], trial_id, definition_sha256, idempotency_key)
