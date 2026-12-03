"""Close-observed slow momentum, amount clock, and rebound breadth rules.

These rules only form targets. The existing account owns the 20-session phase,
next observable opening, cash, lot sizes, costs, and trading restrictions.
"""

from fractions import Fraction

import numpy as np
import pandas as pd

from quant_research_signals.trend import live_risk_cap
from quant_research_signals.trend_forecast_allocation import _original_risk_step
from quant_research_signals.trend_spiral import (
    SYMBOLS, allocate_trend_weights, calculate_trend_targets, _empty, trend58_parent,
)


def _slow_ready(view, day):
    history = view['prices'].loc[:day].tail(253)
    ready = pd.Series(False, index=SYMBOLS)
    ratios = pd.Series(None, index=SYMBOLS, dtype=object)
    positive = pd.Series(False, index=SYMBOLS)
    if len(history) == 253:
        sigma = view['sigma'].loc[day]
        ready = (np.isfinite(history).all() & history.gt(0).all()
                 & np.isfinite(sigma) & sigma.gt(0))
        first, last = history.iloc[0], history.iloc[-1]
        positive.loc[ready] = last.loc[ready].gt(first.loc[ready])
        for code in SYMBOLS:
            if ready[code]:
                # Ranking by the positive price ratio is mathematically the
                # log-return ranking, with exact scale ties and no overflow.
                ratios[code] = (Fraction.from_float(float(last[code]))
                                / Fraction.from_float(float(first[code])))
    return ready, ratios, positive


def _top_four(view, day, *, rank_score, positive_only):
    ready, ratios, positive = _slow_ready(view, day)
    eligible = ready & (positive if positive_only else True)
    scores = rank_score(view, day, ratios)
    order = sorted((code for code in SYMBOLS if eligible[code]),
                   key=lambda code: (-scores[code], SYMBOLS.index(code)))
    chosen = order[:4]
    weights = _empty(view)
    weights.loc[chosen] = .1875
    return live_risk_cap(weights, view, day), {
        'ready_count': int(ready.sum()), 'positive_count': int((ready & positive).sum()),
        'selected_count': len(chosen), 'selected_symbols': chosen,
        'pre_risk_gross': float(weights.sum()),
    }


def _rank_momentum(view, day, ratios):
    return ratios


def _rank_low_volatility(view, day, ratios):
    return -view['sigma'].loc[day]


def trend_slow_dual_momentum(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    """Positive 252-session return, then four strongest eligible returns."""
    def rule(view, day):
        return _top_four(view, day, rank_score=_rank_momentum, positive_only=True)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_slow_dual_low_volatility(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Same positive set, slots, and budget; rank by lower 63-session risk."""
    def rule(view, day):
        return _top_four(view, day, rank_score=_rank_low_volatility, positive_only=True)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_slow_relative_only(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Same slow ranking and readiness, with the positive-return gate removed."""
    def rule(view, day):
        return _top_four(view, day, rank_score=_rank_momentum, positive_only=False)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _amount_horizon(amounts):
    """Smallest count of whole observed sessions meeting 63 median-day amounts."""
    if len(amounts) != 252 or not np.isfinite(amounts).all() or np.any(amounts < 0):
        return None
    # Every finite float is an integer divided by a power of two. Convert all
    # amounts to one common binary unit, so the median budget and every prefix
    # compare exactly, including equality and values near float overflow.
    ratios = [float(value).as_integer_ratio() for value in amounts]
    exponent = max(denominator.bit_length() - 1 for _, denominator in ratios)
    units = [numerator << (exponent - denominator.bit_length() + 1)
             for numerator, denominator in ratios]
    ordered = sorted(units)
    budget_twice = 63 * (ordered[125] + ordered[126])
    if budget_twice <= 0:
        return None
    spent_twice = 0
    for count, amount in enumerate(reversed(units), start=1):
        spent_twice += 2 * amount
        if spent_twice >= budget_twice:
            return count
    return None


def _activity_ready(view, day):
    prices = view['prices'].loc[:day].tail(253)
    amounts = view['amount'].loc[:day].tail(272)
    current = {}
    old = {}
    if len(prices) != 253 or len(amounts) != 272:
        return prices, current, old
    sigma = view['sigma'].loc[day]
    ready = (np.isfinite(prices).all() & prices.gt(0).all()
             & np.isfinite(amounts).all() & amounts.ge(0).all()
             & np.isfinite(sigma) & sigma.gt(0))
    for code in SYMBOLS:
        if not ready[code]:
            continue
        a = amounts[code].to_numpy(dtype=float, copy=False)
        k = _amount_horizon(a[-252:])
        k_old = _amount_horizon(a[:252])  # ending at t minus 20 sessions
        if k is not None and k_old is not None:
            current[code], old[code] = k, k_old
    return prices, current, old


def _activity_target(view, day, *, horizon):
    prices, current, old = _activity_ready(view, day)
    chosen = pd.Series(False, index=SYMBOLS)
    for code in current:
        k = horizon(code, current, old)
        chosen[code] = bool(prices[code].iloc[-1] > prices[code].iloc[-(k + 1)])
    return allocate_trend_weights(view, day, chosen), {
        'ready_count': len(current), 'selected_count': int(chosen.sum()),
        'current_horizon': current, 'old_horizon': old,
    }


def _current_horizon(code, current, old):
    return current[code]


def _fixed_horizon(code, current, old):
    return 63


def _old_horizon(code, current, old):
    return old[code]


def trend_activity_horizon(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    """Let the most recent 252 amounts choose today's whole-session lookback."""
    def rule(view, day):
        return _activity_target(view, day, horizon=_current_horizon)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_activity_fixed63(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Same 253/272 readiness and allocation with a fixed 63-session return."""
    def rule(view, day):
        return _activity_target(view, day, horizon=_fixed_horizon)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_activity_lag20(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Apply the horizon known 20 sessions ago to today's price history."""
    def rule(view, day):
        return _activity_target(view, day, horizon=_old_horizon)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _rebound_breadth(view, day, parent):
    """Find unheld long-decline rebounds and the other mature legs' votes."""
    prices = view['prices'].loc[:day].tail(253)
    base = pd.Series(False, index=SYMBOLS)
    majority = pd.Series(False, index=SYMBOLS)
    other_up_counts = {}
    other_ready_counts = {}
    if len(prices) != 253:
        return base, majority, other_up_counts, other_ready_counts, 0
    sigma = view['sigma'].loc[day]
    ready = (np.isfinite(prices).all() & prices.gt(0).all()
             & np.isfinite(sigma) & sigma.gt(0))
    p252, p20, now = prices.iloc[0], prices.iloc[-21], prices.iloc[-1]
    rebound = ready & parent.eq(0) & p20.lt(p252) & now.gt(p20)
    up = ready & now.gt(p20)
    for code in SYMBOLS:
        if not rebound[code]:
            continue
        other_count = int(ready.sum()) - 1
        if other_count < 3:
            continue
        other_up = int(up.sum()) - 1
        base[code] = True
        majority[code] = 2 * other_up > other_count
        other_up_counts[code] = other_up
        other_ready_counts[code] = other_count
    return base, majority, other_up_counts, other_ready_counts, int(ready.sum())


def _rebound_majority(base, majority):
    return base & majority


def _rebound_any(base, majority):
    return base


def _rebound_nonmajority(base, majority):
    return base & ~majority


def _rebound_target(view, day, *, select):
    parent, _, _, _ = trend58_parent(view, day)
    gross = float(parent.sum())
    base, majority, other_up, other_ready, ready_count = _rebound_breadth(
        view, day, parent)
    chosen = select(base, majority) if gross > 0 else pd.Series(False, index=SYMBOLS)
    step = 0.
    target = parent
    if chosen.any():
        sigma = view['sigma'].loc[day, chosen]
        relative_inverse = sigma.min() / sigma
        transfer = gross / 4.
        optimum = parent * .75
        optimum.loc[chosen] = transfer * relative_inverse / relative_inverse.sum()
        target, step = _original_risk_step(view, day, parent, optimum)
    return target, {
        'parent_gross': gross, 'ready_count': ready_count,
        'base_rebound_count': int(base.sum()),
        'majority_count': int((base & majority).sum()),
        'nonmajority_count': int((base & ~majority).sum()),
        'selected_count': int(chosen.sum()),
        'selected_symbols': list(chosen.index[chosen]),
        'other_up_counts': other_up, 'other_ready_counts': other_ready,
        'risk_step': step, 'target_gross': float(target.sum()),
        'gross_residual': gross - float(target.sum()),
    }


def trend_rebound_breadth(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    """Move one quarter of the true parent gross into majority-backed rebounds."""
    def rule(view, day):
        return _rebound_target(view, day, select=_rebound_majority)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_rebound_no_breadth(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Same rebound and risk rules without other-leg majority confirmation."""
    def rule(view, day):
        return _rebound_target(view, day, select=_rebound_any)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_rebound_nonmajority(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Only rebounds with no strict majority among other mature legs."""
    def rule(view, day):
        return _rebound_target(view, day, select=_rebound_nonmajority)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


MARKET_CLOCK_RULES = (
    trend_slow_dual_momentum, trend_slow_dual_low_volatility, trend_slow_relative_only,
    trend_activity_horizon, trend_activity_fixed63, trend_activity_lag20,
    trend_rebound_breadth, trend_rebound_no_breadth, trend_rebound_nonmajority,
)
