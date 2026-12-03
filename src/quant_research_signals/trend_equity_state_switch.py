"""Select between the original tail budget and held-leg minimum variance using the observed equity trend."""

import numpy as np

from quant_research_signals.model import require
from quant_research_signals.trend_forecast_allocation import trend_held_minimum_variance
from quant_research_signals.trend_spiral import (
    CN, _budget_limited, _budget_trace, calculate_trend_targets,
    portfolio_tail_budget,
)


_EQUITIES = (CN, '159920.SZ')


def _original_arms(values):
    """Call each original public formation function on this cohort's phase."""
    tail = portfolio_tail_budget(values, role='original_r64')
    minimum = trend_held_minimum_variance(values, role='original_r70')
    require(tail.decisions.equals(minimum.decisions), 'original formation phases differ')
    return tail.targets['original_r64'], minimum.targets['original_r70']


def _equity_q(view, day):
    """252-session equal-weight log trend; None means either leg lacks history."""
    prices = view['prices']
    row = prices.index.get_loc(day)
    if row < 252:
        return None
    history = prices.loc[:, _EQUITIES].iloc[row - 252:row + 1].to_numpy(dtype=float)
    if history.shape != (253, 2) or not np.isfinite(history).all() or not (history > 0).all():
        return None
    q = float(np.mean(np.log(history[-1]) - np.log(history[0])))
    return q if np.isfinite(q) else None


def _combined(values, choice, *, role, policy_config_sha256, source_gate_sha256):
    tail, minimum = _original_arms(values)

    def rule(view, day):
        q = _equity_q(view, day)
        original_tail = tail.loc[day]
        original_minimum = minimum.loc[day]
        target, choice_facts = choice(view, day, q, original_tail, original_minimum)
        facts = {'equity_q': q, 'q_ready': q is not None,
                 'r64_original_gross': float(original_tail.sum()),
                 'r70_original_gross': float(original_minimum.sum()),
                 **choice_facts}
        return target, facts

    return calculate_trend_targets(values, rule, role=role,
                                   policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _forward(view, day, q, tail, minimum):
    if q is not None and q < 0:
        return tail, {'selected_original': 'r64'}
    return minimum, {'selected_original': 'r70' if q is not None else 'r70_missing_q'}


def _reverse(view, day, q, tail, minimum):
    if q is None:
        return minimum, {'selected_original': 'r70_missing_q'}
    if q < 0:
        return minimum, {'selected_original': 'r70'}
    return tail, {'selected_original': 'r64'}


def _half(view, day, q, tail, minimum):
    return .5 * (tail + minimum), {'selected_original': 'half_original_arms'}


def _budgeted_minimum(view, day, q, tail, minimum):
    candidate, _ = _forward(view, day, q, tail, minimum)
    target = _budget_limited(view, day, minimum, float(candidate.sum()))
    return target, {'selected_original': 'budgeted_r70',
                    **_budget_trace(candidate, target)}


def trend_equity_state_switch(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _combined(values, _forward, role=role, policy_config_sha256=policy_config_sha256,
                     source_gate_sha256=source_gate_sha256)


def trend_equity_state_reverse(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _combined(values, _reverse, role=role, policy_config_sha256=policy_config_sha256,
                     source_gate_sha256=source_gate_sha256)


def trend_equity_state_half(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _combined(values, _half, role=role, policy_config_sha256=policy_config_sha256,
                     source_gate_sha256=source_gate_sha256)


def trend_equity_state_budgeted_minimum(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _combined(values, _budgeted_minimum, role=role,
                     policy_config_sha256=policy_config_sha256,
                     source_gate_sha256=source_gate_sha256)
