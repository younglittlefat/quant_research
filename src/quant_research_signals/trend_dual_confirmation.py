"""Reinvest risk saved by minimum variance in mature parent legs confirmed by the slow trend."""

import numpy as np
import pandas as pd

from quant_research_signals.model import require
from quant_research_signals.trend_forecast_allocation import trend_held_minimum_variance
from quant_research_signals.trend_spiral import (
    SYMBOLS, _budget_limited, _budget_trace, calculate_trend_targets, _risk_feasible_step,
    t43_reference, trend58_reference,
)


_CAP = .1875
_GROSS_CAP = .75


def _original_targets(values):
    minimum = trend_held_minimum_variance(values, role='original_r70')
    trend58 = trend58_reference(values, role='original_t58')
    t43 = t43_reference(values, role='original_t43')
    require(minimum.decisions.equals(trend58.decisions)
            and minimum.decisions.equals(t43.decisions), 'original formation phases differ')
    return (minimum.targets['original_r70'], trend58.targets['original_t58'],
            t43.targets['original_t43'])


def _mature(view, day):
    index = view['prices'].index
    row = index.get_loc(day)
    if row < 252:
        return pd.Series(False, index=SYMBOLS)
    window = view['prices'].iloc[row - 252:row + 1]
    return (np.isfinite(window).all() & window.gt(0).all()).reindex(SYMBOLS)


def _double_confirmed(base, t43):
    return base & t43.gt(0)


def _all_parent_legs(base, t43):
    return base


def _t43_disagreed(base, t43):
    return base & ~t43.gt(0)


def _augment(view, day, parent, trend58, t43, selector):
    """Walk inverse-volatility lambda across leg-cap breakpoints."""
    require(parent.index.equals(pd.Index(SYMBOLS))
            and trend58.index.equals(parent.index) and t43.index.equals(parent.index),
            'original target symbols differ')
    sigma = view['sigma'].loc[day]
    mature = _mature(view, day)
    base = (trend58.gt(0) & mature & np.isfinite(sigma) & sigma.gt(0)
            & parent.lt(_CAP))
    eligible = selector(base, t43)
    target = parent.copy()
    facts = {'parent_gross': float(parent.sum()), 'mature_count': int(mature.sum()),
             't58_mature_count': int(base.sum()), 'eligible_count': int(eligible.sum()),
             'eligible_symbols': list(eligible.index[eligible]), 'lambda_segments': [],
             'added_gross': 0., 'stop': 'no_eligible'}
    if not eligible.any():
        return target, facts
    capacity = (_CAP - parent.loc[eligible]).clip(lower=0.)
    rate = 1. / sigma.loc[eligible]
    breakpoint = capacity / rate
    breakpoints = np.sort(breakpoint.to_numpy(dtype=float))
    require(np.isfinite(breakpoints).all() and (breakpoints > 0).all()
            and np.isfinite(rate).all() and rate.gt(0).all(),
            'eligible inverse-volatility path invalid')
    previous = 0.
    facts['stop'] = 'all_eligible_at_cap'
    for boundary in np.unique(breakpoints):
        unsaturated = pd.Series(False, index=SYMBOLS)
        unsaturated.loc[breakpoint.index] = breakpoint.gt(previous)
        direction = pd.Series(0., index=SYMBOLS)
        direction.loc[unsaturated] = rate.loc[unsaturated]
        if not direction.ne(0).any():
            break
        segment = float(boundary - previous)
        if segment <= 0:
            continue
        cash = max(0., _GROSS_CAP - float(target.sum()))
        capital_step = cash / float(direction.sum())
        upper = min(segment, capital_step)
        if upper <= 0:
            facts['stop'] = 'gross_cap'
            break
        risk_step = _risk_feasible_step(view, day, target, direction, upper)
        target = target + risk_step * direction
        facts['lambda_segments'].append({'from': previous, 'to': float(boundary),
                                          'upper': float(upper), 'actual_step': float(risk_step),
                                          'active': list(unsaturated.index[unsaturated])})
        if risk_step < upper:
            facts['stop'] = 'risk_cap'
            break
        if capital_step < segment:
            facts['stop'] = 'gross_cap'
            break
        previous = float(boundary)
    require(target.ge(parent - 1e-10).all() and target.le(_CAP + 1e-10).all()
            and float(target.sum()) <= _GROSS_CAP + 1e-10,
            'increment path reduces parent or breaches original capital caps')
    facts['added_gross'] = float(target.sum() - parent.sum())
    facts['final_gross'] = float(target.sum())
    return target, facts


def _policy(values, selector, *, role, policy_config_sha256, source_gate_sha256):
    parent, trend58, t43 = _original_targets(values)

    def rule(view, day):
        return _augment(view, day, parent.loc[day], trend58.loc[day],
                        t43.loc[day], selector)

    return calculate_trend_targets(values, rule, role=role,
                                   policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_dual_confirmed_reinvestment(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _policy(values, _double_confirmed, role=role,
                   policy_config_sha256=policy_config_sha256,
                   source_gate_sha256=source_gate_sha256)


def trend_parent_leg_reinvestment(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _policy(values, _all_parent_legs, role=role,
                   policy_config_sha256=policy_config_sha256,
                   source_gate_sha256=source_gate_sha256)


def trend_t43_disagreed_reinvestment(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _policy(values, _t43_disagreed, role=role,
                   policy_config_sha256=policy_config_sha256,
                   source_gate_sha256=source_gate_sha256)


def trend_r70_budgeted_reinvestment(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    parent, trend58, t43 = _original_targets(values)

    def rule(view, day):
        original = parent.loc[day]
        candidate, facts = _augment(view, day, original, trend58.loc[day],
                                    t43.loc[day], _double_confirmed)
        target = _budget_limited(view, day, original, float(candidate.sum()))
        return target, {**facts, **_budget_trace(candidate, target)}

    return calculate_trend_targets(values, rule, role=role,
                                   policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)
