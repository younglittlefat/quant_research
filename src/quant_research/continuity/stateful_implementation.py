"""Explicit historical slot-policy inputs and observed native request checks."""
import math

import numpy as np
import pandas as pd

from .contracts import require
from ..core.experiment import canonical_hash


KIND = 'stateful_slot_requests_v1'
FIELDS = {'version', 'policy_kind', 'signal_start', 'required_instruments', 'participation',
          'policy_source_sha256', 'allowed_instruments', 'slot_limit', 'entry_weight'}


def prepare_stateful_check(adapter, inputs, details, sessions, constraints):
    """Check actual frozen source observations, without inventing target weights."""
    from ..runner import frame_identity
    d = details['implementation']
    require(set(d) == FIELDS and d['version'] == 3 and d['policy_kind'] == KIND,
            'unknown stateful policy declaration')
    require(adapter.lane == 'bank_fire_cashflow' and details.get('input_kind') == KIND,
            'stateful slot contract is only implemented for native FIRE cash policies')
    require(d['required_instruments'] == [] and d['participation'] == {},
            'stateful optional-entry policy cannot claim unconditional instrument participation')
    require(adapter.sources.get('stateful_policy') == d['policy_source_sha256']
            and isinstance(d['policy_source_sha256'], str) and len(d['policy_source_sha256']) == 64
            and all(c in '0123456789abcdef' for c in d['policy_source_sha256']),
            'stateful policy is not bound to the account source identity')
    require(type(d['slot_limit']) is int and d['slot_limit'] > 0
            and type(d['entry_weight']) in (float, int) and math.isfinite(d['entry_weight'])
            and 0 < d['entry_weight'] <= 1
            and d['entry_weight'] * d['slot_limit'] <= constraints['max_gross'] + 1e-9,
            'stateful slots exceed the admitted gross allocation')
    allowed = d['allowed_instruments']
    require(isinstance(allowed, list) and allowed and len(set(allowed)) == len(allowed)
            and all(isinstance(c, str) and c for c in allowed)
            and set(allowed) <= set(constraints['assets']),
            'stateful source carriers leave precise historical asset scope')
    require({'formation_date', 'ts_code', 'available_at'} <= set(inputs) and len(inputs)
            and 'target_weight' not in inputs,
            'stateful policy needs actual observation inputs, not proxy target weights')
    formations = pd.to_datetime(inputs.formation_date)
    visible = pd.to_datetime(inputs.available_at)
    require(formations.notna().all() and visible.notna().all() and (visible <= formations).all()
            and set(inputs.ts_code) <= set(allowed)
            and not inputs.duplicated(['formation_date', 'ts_code']).any(),
            'stateful observation clock, carriers or row identities differ')
    calendar = pd.DatetimeIndex(sessions)
    market = pd.DatetimeIndex(adapter.market.calendar)
    require(len(calendar) >= 2 and calendar.is_unique and calendar.is_monotonic_increasing
            and calendar.isin(market).all() and market.is_unique and market.is_monotonic_increasing,
            'stateful account needs the complete admitted execution calendar')
    first = market.get_loc(calendar[0]); last = market.get_loc(calendar[-1])
    require(first > 0 and calendar.equals(market[first:last + 1]), 'stateful execution calendar has missing sessions')
    start = pd.Timestamp(d['signal_start'])
    all_decisions = market[first - 1:last]
    require(start in all_decisions, 'stateful signal start is outside the actual decision calendar')
    decisions = pd.DatetimeIndex(details['decisions'])
    require(decisions.equals(all_decisions[all_decisions >= start]),
            'stateful daily callback schedule differs from actual execution calendar')
    require((formations < calendar[-1]).all() and (formations <= start).any(),
            'stateful input window lacks an initially visible observation')
    lo, hi = constraints['holding_sessions']
    require(lo <= 1 <= hi, 'stateful daily exit callbacks need an explicit historical cadence scope')
    require('stateful_requests' in adapter.account_tables,
            'stateful account has no immutable actual policy request trace')
    return {'schema': 3, 'status': 'passed', 'declaration': d,
            'constraints_sha256': canonical_hash(constraints), 'targets_sha256': frame_identity(inputs),
            'receipt_sha256': frame_identity(details['receipt']),
            'decision_dates': [str(day.date()) for day in decisions],
            'calendar_sha256': canonical_hash([str(day.date()) for day in calendar]),
            'scope': 'Frozen original source inputs and bounded slots. Actual requests, holdings and fill callbacks require native policy audit; target interventions are unavailable before account state exists.'}


def inspect_stateful_participation(tables, check, delay):
    """Independently check the preserved native request and filled-position bounds."""
    from ..runner import frame_identity
    d = check['declaration']; trace = tables.get('stateful_requests')
    require(check.get('schema') == 3 and d.get('policy_kind') == KIND and type(delay) is int and delay >= 1,
            'invalid stateful implementation check')
    require(trace is not None and {'trade_date', 'formation', 'ts_code', 'target_weight', 'reason', 'priority'} <= set(trace),
            'stateful request trace missing')
    require(frame_identity(tables['frozen_targets']) == check['targets_sha256']
            and frame_identity(tables['formation_receipt']) == check['receipt_sha256'],
            'stateful frozen inputs differ from implementation identity')
    calendar = pd.DatetimeIndex(tables['daily_equity'].trade_date)
    require(canonical_hash([str(day.date()) for day in calendar]) == check['calendar_sha256'],
            'stateful cash calendar differs from prepared calendar')
    dates = pd.to_datetime(trace.trade_date); formations = pd.to_datetime(trace.formation)
    weights = trace.target_weight.to_numpy(dtype=float)
    require(dates.isin(calendar).all() and (formations < dates).all()
            and not trace.duplicated(['trade_date', 'ts_code']).any()
            and set(trace.ts_code) <= set(d['allowed_instruments'])
            and np.isfinite(weights).all() and np.isin(weights, [0., d['entry_weight']]).all()
            and np.isfinite(trace.priority.to_numpy(dtype=float)).all(),
            'actual stateful requests leave the frozen clock, carriers or entry size')
    positive_counts = trace[trace.target_weight.gt(0)].groupby('trade_date').size()
    require((positive_counts <= d['slot_limit']).all(), 'actual stateful entries exceed slot capacity')
    inputs = tables['frozen_targets']
    first_known = pd.to_datetime(inputs.formation_date).groupby(inputs.ts_code).min()
    entries = trace[trace.target_weight.gt(0)]
    known = entries.ts_code.map(first_known)
    require(known.notna().all() and (known <= pd.to_datetime(entries.formation)).all(),
            'stateful entry predates its frozen source observation')
    positions = tables['positions']; held = positions[positions.position_after.gt(0)]
    require((held.groupby('trade_date').size() <= d['slot_limit']).all()
            and set(held.ts_code) <= set(d['allowed_instruments']), 'filled stateful positions leave admitted slots or carriers')
    start = pd.Timestamp(d['signal_start']); orders = tables['orders']
    active = orders[pd.to_datetime(orders.formation).ge(start) & orders.fill_quantity.ne(0)] if len(orders) else orders
    return {'status': 'passed', 'check_sha256': canonical_hash(check), 'required_instruments': {},
            'policy_requests': len(trace), 'new_rule_fills': len(active),
            'observation': 'new_rule_fills_observed' if len(active) else 'no_new_rule_fills',
            'scope': 'Optional triggers are not mandatory holdings. Fresh original-policy request/fill reproduction is separately bound in the native audit.'}
