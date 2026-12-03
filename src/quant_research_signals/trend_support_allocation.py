"""R72 support, holding-horizon, and economic-group allocation hypotheses.

All rules use information visible at the formation close.  The existing
20-session formation and next-observed-open account clock stay with the caller.
"""

import numpy as np
import pandas as pd

from quant_research_signals.model import require
from quant_research_signals.trend import live_risk_cap
from quant_research_signals.trend_forecast_allocation import (
    _box_minimum_variance, _original_risk_step,
)
from quant_research_signals.trend_horizon_allocation import (
    AGRICULTURE, EQUITY, GOLD, INDUSTRIAL,
)
from quant_research_signals.trend_spiral import (
    SYMBOLS, allocate_trend_weights, _budget_limited, calculate_trend_targets, _capped_waterfill, _empty,
    _t43_selection, trend58_parent,
)


GROUPS = (
    ('EQUITY', EQUITY),
    ('GOLD', GOLD),
    ('INDUSTRIAL', INDUSTRIAL),
    ('AGRICULTURE', AGRICULTURE),
)
LEG_CAP = .1875


def _sample(view, day, symbols, periods):
    history = view['returns'].loc[:day, symbols].tail(periods)
    require(len(history) == periods and np.isfinite(history.to_numpy()).all(),
            'selected leg return history incomplete')
    sample = history.cov().to_numpy(dtype=float)
    require(np.isfinite(sample).all() and (np.diag(sample) > 0).all(),
            'selected leg return covariance invalid')
    return history, sample


def _qp_target(view, day, parent, symbols, matrix):
    optimum = _empty(view)
    optimum.loc[symbols] = _box_minimum_variance(matrix, float(parent.sum()))
    target, step = _original_risk_step(view, day, parent, optimum)
    return target, step, optimum


def _mature_extra(view, day):
    """Require all 253 observed adjusted closes and the actual 63 returns."""
    history = view['prices'].loc[:day].tail(253)
    ready = pd.Series(False, index=SYMBOLS)
    if len(history) != 253:
        return ready
    returns = view['returns'].loc[:day].tail(63)
    if len(returns) != 63:
        return ready
    sigma = view['sigma'].loc[day]
    ready = (np.isfinite(history).all() & history.gt(0).all()
             & np.isfinite(returns).all() & np.isfinite(sigma) & sigma.gt(0))
    return ready.astype(bool)


def _support_target(view, day, *, extra_selection):
    parent, _, _, _ = trend58_parent(view, day)
    gross = float(parent.sum())
    held = parent.index[parent.gt(0)]
    mature = _mature_extra(view, day)
    mature_extra = mature & parent.eq(0)
    extra = extra_selection(view, day, mature) & parent.eq(0)
    eligible = parent.gt(0) | extra
    selected = eligible.index[eligible]
    if not len(held):
        require(gross == 0, 'positive parent gross with no parent legs')
        return parent, {'parent_gross': 0., 'held_count': 0,
                        'mature_total_count': int(mature.sum()),
                        'mature_extra_count': int(mature_extra.sum()),
                        'extra_count': int(extra.sum()), 'selected_count': 0,
                        'realized_positive_extra_count': 0,
                        'risk_step': 0., 'target_gross': 0.}
    _, sample = _sample(view, day, selected, 63)
    matrix = .5*(sample + np.diag(np.diag(sample)))
    target, step, optimum = _qp_target(view, day, parent, selected, matrix)
    return target, {
        'parent_gross': gross, 'held_count': len(held),
        'mature_total_count': int(mature.sum()),
        'mature_extra_count': int(mature_extra.sum()),
        'extra_count': int(extra.sum()),
        'extra_symbols': list(extra.index[extra]),
        'selected_count': len(selected),
        'qp_positive_extra_count': int(optimum.loc[extra.index[extra]].gt(1e-12).sum()),
        'realized_positive_extra_count': int(target.loc[extra.index[extra]].gt(1e-12).sum()),
        'qp_zero_legs': int(optimum.loc[selected].le(1e-12).sum()),
        'qp_full_cap_legs': int(optimum.loc[selected].ge(LEG_CAP-1e-12).sum()),
        'risk_step': step, 'target_gross': float(target.sum()),
    }


def _positive_t43(view, day, mature):
    original_target = allocate_trend_weights(view, day, _t43_selection(view, day))
    return mature & original_target.gt(0)


def _all_mature(view, day, mature):
    return mature


def trend_union_minimum_variance(values, *, role='candidate',
                                 policy_config_sha256='', source_gate_sha256=''):
    """Use T43 positive mature legs to expand the true TREND58 support."""
    def rule(view, day):
        return _support_target(view, day, extra_selection=_positive_t43)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_mature_universe_minimum_variance(values, *, role='control',
                                           policy_config_sha256='', source_gate_sha256=''):
    """Same support QP and readiness, with the extra-leg T43 sign removed."""
    def rule(view, day):
        return _support_target(view, day, extra_selection=_all_mature)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _holding_horizon_target(view, day, *, matrix_builder):
    parent, _, _, _ = trend58_parent(view, day)
    held = parent.index[parent.gt(0)]
    if not len(held):
        return parent, {'parent_gross': 0., 'held_count': 0,
                        'history_ready': False, 'risk_step': 0., 'target_gross': 0.}
    history = view['returns'].loc[:day, held].tail(240)
    if len(history) != 240 or not np.isfinite(history.to_numpy()).all():
        return parent, {'parent_gross': float(parent.sum()), 'held_count': len(held),
                        'history_ready': False, 'risk_step': 0.,
                        'target_gross': float(parent.sum())}
    daily = history.cov().to_numpy(dtype=float)
    require(np.isfinite(daily).all() and (np.diag(daily) > 0).all(),
            'long held covariance invalid')
    matrix, window_count = matrix_builder(history, daily)
    target, step, optimum = _qp_target(view, day, parent, held, matrix)
    return target, {'parent_gross': float(parent.sum()), 'held_count': len(held),
                    'history_ready': True, 'history_sessions': len(history),
                    'twenty_day_windows_used': window_count,
                    'qp_zero_legs': int((optimum.loc[held] <= 1e-12).sum()),
                    'qp_full_cap_legs': int((optimum.loc[held] >= LEG_CAP-1e-12).sum()),
                    'risk_step': step, 'target_gross': float(target.sum())}


def _twenty_day_matrix(history, daily):
    windows = history.rolling(20, min_periods=20).sum().iloc[19:]
    require(len(windows) == 221 and np.isfinite(windows.to_numpy()).all(),
            'twenty-day overlapping windows incomplete')
    held_horizon = windows.cov().to_numpy(dtype=float)/20.
    require(np.isfinite(held_horizon).all(), 'held-horizon covariance invalid')
    return .5*(held_horizon + np.diag(np.diag(daily))), len(windows)


def _daily_matrix(history, daily):
    return .5*(daily + np.diag(np.diag(daily))), 0


def trend_holding_horizon_minimum_variance(values, *, role='candidate',
                                           policy_config_sha256='', source_gate_sha256=''):
    """Price the 20-session hold with 221 completed overlapping windows."""
    def rule(view, day):
        return _holding_horizon_target(view, day, matrix_builder=_twenty_day_matrix)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_long_daily_minimum_variance(values, *, role='control',
                                      policy_config_sha256='', source_gate_sha256=''):
    """Same 240-day readiness and parent support, using ordinary daily risk."""
    def rule(view, day):
        return _holding_horizon_target(view, day, matrix_builder=_daily_matrix)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _group_evidence(view, day):
    """All ready legs enter group statistics, including negative M_i legs."""
    returns = view['returns'].loc[:day].tail(63)
    amount = view['amount'].loc[:day].tail(63)
    sigma = view['sigma'].loc[day]
    ready = pd.Series(False, index=SYMBOLS)
    magnitude = pd.Series(np.nan, index=SYMBOLS)
    if len(returns) == len(amount) == 63:
        ready = (np.isfinite(returns).all() & np.isfinite(amount).all()
                 & amount.ge(0).all() & amount.sum().gt(0)
                 & np.isfinite(sigma) & sigma.gt(0))
        magnitude.loc[ready] = ((returns.loc[:, ready] * amount.loc[:, ready]).sum()
                                 / amount.loc[:, ready].sum())
        ready &= np.isfinite(magnitude)
    evidence = {}
    for label, members in GROUPS:
        eligible = [code for code in members if ready[code]]
        mean = float(magnitude.loc[eligible].mean()) if eligible else None
        if eligible:
            equal_return = returns.loc[:, eligible].mean(axis=1)
            daily = equal_return.to_numpy(dtype=float)
            volatility = (0. if np.all(daily == daily[0])
                          else float(equal_return.std(ddof=1)*np.sqrt(252)))
        else:
            volatility = None
        positive = (mean is not None and volatility is not None
                    and np.isfinite(mean) and np.isfinite(volatility)
                    and mean > 0 and volatility > 0)
        evidence[label] = {'ready_symbols': eligible, 'ready_count': len(eligible),
                           'mean_magnitude': mean, 'group_sigma': volatility,
                           'positive': bool(positive),
                           'capacity': LEG_CAP*len(eligible) if positive else 0.}
    return evidence, returns, sigma, ready


def _variable_capacity_waterfill(scores, capacities, budget):
    """Proportional group scores, redistributing each saturated group's excess."""
    scores = np.asarray(scores, dtype=float)
    capacities = np.asarray(capacities, dtype=float)
    require(len(scores) == len(capacities) and np.isfinite(scores).all()
            and np.isfinite(capacities).all() and (scores > 0).all()
            and (capacities > 0).all() and budget >= 0
            and budget <= capacities.sum()+1e-12, 'group waterfill infeasible')
    result = np.zeros(len(scores))
    open_groups = np.arange(len(scores))
    remaining = float(budget)
    while len(open_groups) and remaining > 1e-12:
        proposed = remaining*scores[open_groups]/scores[open_groups].sum()
        saturated = proposed >= capacities[open_groups]-result[open_groups]
        if not saturated.any():
            result[open_groups] += proposed
            remaining = 0.
            break
        closed = open_groups[saturated]
        assigned = capacities[closed]-result[closed]
        result[closed] = capacities[closed]
        remaining -= float(assigned.sum())
        open_groups = open_groups[~saturated]
    require(abs(float(result.sum())-budget) <= 1e-10,
            'group waterfill residual differs from budget')
    return result


def _strength_score(group):
    return group['mean_magnitude']/group['group_sigma']


def _inverse_group_risk(group):
    return 1./group['group_sigma']


def _group_qp(view, day, eligible, budget, sigma):
    _, sample = _sample(view, day, eligible, 63)
    matrix = .5*(sample+np.diag(np.diag(sample)))
    return _box_minimum_variance(matrix, budget)


def _group_diagonal(view, day, eligible, budget, sigma):
    return _capped_waterfill(1./sigma.loc[eligible], budget).to_numpy(dtype=float)


def _group_target(view, day, *, group_score, leg_allocator):
    parent, _, _, _ = trend58_parent(view, day)
    gross = float(parent.sum())
    evidence, _, sigma, ready = _group_evidence(view, day)
    active = [(label, group) for label, group in evidence.items() if group['positive']]
    budget = min(gross, sum(group['capacity'] for _, group in active))
    before = _empty(view)
    if budget > 0:
        scores = [group_score(group) for _, group in active]
        capacities = [group['capacity'] for _, group in active]
        allocations = _variable_capacity_waterfill(scores, capacities, budget)
        for (label, group), allocation in zip(active, allocations):
            members = group['ready_symbols']
            before.loc[members] = leg_allocator(view, day, members,
                                                float(allocation), sigma)
            evidence[label]['budget'] = float(allocation)
    for label, group in evidence.items():
        group.setdefault('budget', 0.)
    target = live_risk_cap(before, view, day)
    scale = float(target.sum()/before.sum()) if before.sum() > 0 else 0.
    return target, parent, {
        'parent_gross': gross, 'ready_count': int(ready.sum()),
        'included_groups': [label for label, _ in active],
        'nonzero_group_count': sum(group['budget'] > 0 for group in evidence.values()),
        'budget_before_risk': float(budget),
        'gross_before_risk': float(before.sum()),
        'risk_scale': scale, 'target_gross': float(target.sum()),
        'groups': evidence,
    }


def _group_policy(values, *, group_score, leg_allocator, role,
                  policy_config_sha256, source_gate_sha256):
    def rule(view, day):
        target, _, facts = _group_target(view, day, group_score=group_score,
                                        leg_allocator=leg_allocator)
        return target, facts
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_group_strength_allocation(values, *, role='candidate',
                                    policy_config_sha256='', source_gate_sha256=''):
    return _group_policy(values, group_score=_strength_score, leg_allocator=_group_qp,
                         role=role, policy_config_sha256=policy_config_sha256,
                         source_gate_sha256=source_gate_sha256)


def trend_group_inverse_risk(values, *, role='control',
                             policy_config_sha256='', source_gate_sha256=''):
    return _group_policy(values, group_score=_inverse_group_risk, leg_allocator=_group_qp,
                         role=role, policy_config_sha256=policy_config_sha256,
                         source_gate_sha256=source_gate_sha256)


def trend_group_diagonal_legs(values, *, role='control',
                              policy_config_sha256='', source_gate_sha256=''):
    return _group_policy(values, group_score=_strength_score,
                         leg_allocator=_group_diagonal, role=role,
                         policy_config_sha256=policy_config_sha256,
                         source_gate_sha256=source_gate_sha256)


def trend_group_budgeted_parent(values, *, role='control',
                                policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        candidate, parent, facts = _group_target(
            view, day, group_score=_strength_score, leg_allocator=_group_qp)
        target = _budget_limited(view, day, parent, float(candidate.sum()))
        return target, {**facts, 'requested_candidate_gross': float(candidate.sum()),
                        'realized_target_gross': float(target.sum()),
                        'gross_residual': float(candidate.sum()-target.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


SUPPORT_ALLOCATION_RULES = (
    trend_union_minimum_variance, trend_mature_universe_minimum_variance,
    trend_holding_horizon_minimum_variance, trend_long_daily_minimum_variance,
    trend_group_strength_allocation, trend_group_inverse_risk,
    trend_group_diagonal_legs, trend_group_budgeted_parent,
)
