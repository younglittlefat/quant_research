"""Pure request/fill trace checks for an empty-start native cash policy."""
from copy import deepcopy

import pandas as pd

from .experiment import EvidenceError


TRACE_COLUMNS = ('trade_date', 'formation', 'ts_code', 'target_weight', 'reason', 'priority')


def _require(condition, message, **context):
    if not condition:
        raise EvidenceError('stateful_policy', message, **context)


class TracedPolicy:
    """Capture the policy request before the cash engine adds reserve sales."""
    def __init__(self, policy):
        self.policy = policy
        self.slot_limit = policy.slot_limit
        self.rows = []

    def requests(self, formation, day, quantities):
        requests = self.policy.requests(formation, day, quantities)
        for code, request in requests.items():
            self.rows.append({'trade_date': day, 'formation': formation, 'ts_code': code,
                              'target_weight': request['target_weight'], 'reason': request['reason'],
                              'priority': request.get('priority', 999999)})
        # The engine is allowed to replace a request with a common reserve sale.
        return deepcopy(requests)

    def on_fill(self, code, day, filled, quantity):
        return self.policy.on_fill(code, day, filled, quantity)

    def frame(self):
        return pd.DataFrame(self.rows, columns=TRACE_COLUMNS)


def audit_policy_trace(tables, policy, market, *, delay, withdrawal):
    """Rebuild requests using native positions and actual ordered fill callbacks.

    The caller supplies a fresh, hash-bound original policy. No old holding
    sequence is used to produce a new account: these are the new account's own
    independently audited cash-book tables.
    """
    _require(not getattr(policy, 'started', False) and not getattr(policy, 'expiry', {})
             and not getattr(policy, 'pending_expiry', {}), 'policy audit must start without inherited state')
    days = pd.DatetimeIndex(tables['daily_equity'].trade_date)
    _require(days.is_unique and days.is_monotonic_increasing and len(days), 'invalid policy account calendar')
    grouped = {}
    for name in ('positions', 'orders', 'targets', 'stateful_requests'):
        table = tables[name]
        _require('trade_date' in table and pd.to_datetime(table.trade_date).isin(days).all(),
                 'policy table leaves account calendar', table=name)
        grouped[name] = {pd.Timestamp(day): rows for day, rows in table.groupby('trade_date', sort=False)}
    requests_checked = 0
    callbacks = 0
    prior_month = None
    for day in days:
        positions = grouped['positions'].get(day)
        quantities = {} if positions is None else {
            r.ts_code: int(r.position_before + r.position_adjustment)
            for r in positions.itertuples() if r.position_before + r.position_adjustment > 0}
        if day == days[0]:
            _require(not quantities, 'stateful annual account inherited holdings')
        if positions is not None:
            _require(not positions.ts_code.duplicated().any(), 'duplicate native position rows')
            _require(int(positions.position_after.gt(0).sum()) <= policy.slot_limit,
                     'native filled positions exceed policy slots', day=str(day))
        formation = market.prior_session(day, delay)
        requests = policy.requests(formation, day, quantities)
        recorded = grouped['stateful_requests'].get(day)
        actual = {} if recorded is None else {
            r.ts_code: {'target_weight': float(r.target_weight), 'reason': r.reason, 'priority': float(r.priority)}
            for r in recorded.itertuples()}
        expected = {code: {'target_weight': float(r['target_weight']), 'reason': r['reason'],
                           'priority': float(r.get('priority', 999999))} for code, r in requests.items()}
        _require(actual == expected and (recorded is None or len(recorded) == len(actual)),
                 'request trace differs from fresh original policy', day=str(day))
        if recorded is not None:
            _require(pd.to_datetime(recorded.formation).eq(formation).all(), 'policy request uses wrong source clock')
        native = grouped['targets'].get(day)
        bycode = {} if native is None else {r.ts_code: r for r in native.itertuples()}
        _require(native is None or len(native) == len(bycode), 'duplicate native target requests')
        _require(set(expected) <= set(bycode), 'cash engine omitted a policy request', day=str(day))
        for code, row in bycode.items():
            _require(pd.Timestamp(row.formation) == formation, 'native request uses wrong source clock')
            if row.reason == 'reserve_refill':
                _require(withdrawal and prior_month != (day.year, day.month) and quantities.get(code, 0) > 0
                         and pd.isna(row.target_weight) and row.requested_quantity <= 0,
                         'unbound reserve request substituted for policy', day=str(day), instrument=code)
            else:
                _require(code in expected and row.reason == expected[code]['reason']
                         and float(row.target_weight) == expected[code]['target_weight'],
                         'native target differs from captured policy request', day=str(day), instrument=code)
        expected_order = sorted(bycode, key=lambda code: (
            0 if pd.notna(bycode[code].requested_quantity) and bycode[code].requested_quantity < 0 else 1,
            999999 if bycode[code].reason == 'reserve_refill' else expected[code]['priority'], code))
        _require(list(bycode) == expected_order, 'native execution changed frozen policy priority', day=str(day))
        orders = grouped['orders'].get(day)
        if orders is not None:
            _require(not orders.ts_code.duplicated().any() and list(orders.ts_code) == list(bycode),
                     'native order inventory differs from target requests')
            for row in orders.itertuples():
                _require(int(row.old_quantity) == quantities.get(row.ts_code, 0),
                         'fill callback starts from wrong native quantity')
                policy.on_fill(row.ts_code, day, int(row.fill_quantity), int(row.old_quantity + row.fill_quantity))
                callbacks += 1
        else:
            _require(not bycode, 'native requests have no order outcomes')
        requests_checked += len(expected)
        prior_month = (day.year, day.month)
    return {'status': 'passed', 'sessions': len(days), 'requests_checked': requests_checked,
            'fill_callbacks_checked': callbacks, 'initial_policy_state': 'empty',
            'source_clock': 'native_prior_session',
            'scope': 'Exact original policy requests and state transitions on this newly funded native account; no proxy weights or old account state.'}
