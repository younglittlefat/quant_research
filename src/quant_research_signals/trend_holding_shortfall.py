"""Same-gross holding-window shortfall allocation on the signed R73 parent.

This pure layer reads completed adjusted closes at each 20-session formation.
It neither creates an account nor changes the cohort's order clock.
"""

import numpy as np
import pandas as pd
from scipy.optimize import linprog

from quant_research_signals.model import require
from quant_research_signals.trend_equity_state_switch import trend_equity_state_budgeted_minimum
from quant_research_signals.trend_forecast_allocation import _box_minimum_variance
from quant_research_signals.trend_spiral import SYMBOLS, calculate_trend_targets


LEG_CAP = .1875
TAIL_COUNT = 13
WINDOW_COUNT = 126
LP_TOL = 1e-9  # Objective units are percentage points of 20-session return.
LP_OPTIONS = {'primal_feasibility_tolerance': LP_TOL,
              'dual_feasibility_tolerance': LP_TOL}


def _sample(view, day, parent):
    held = parent.index[parent.gt(0)]
    if len(held) < 2:
        return None
    path = view['prices'].loc[:day, held].tail(146)
    if (len(path) != 146 or not np.isfinite(path.to_numpy()).all()
            or not path.gt(0).all().all()):
        return None
    daily = view['returns'].loc[:day, held].tail(63)
    if len(daily) != 63 or not np.isfinite(daily.to_numpy()).all():
        return None
    prices = path.to_numpy(dtype=float)
    windows = prices[20:] / prices[:-20] - 1.
    covariance = daily.cov().to_numpy(dtype=float) * 252.
    require(windows.shape == (WINDOW_COUNT, len(held))
            and np.isfinite(windows).all() and np.isfinite(covariance).all()
            and (np.diag(covariance) > 0).all(),
            'holding shortfall returns or original covariance invalid')
    return held, windows, covariance


def _expected_shortfall(returns, weights):
    losses = np.maximum(0., -returns @ weights)
    return float(np.sort(losses)[-TAIL_COUNT:].mean())


def _solve_tail(returns, parent):
    """Two linear programs: minimum tail ES, then minimum L1 on that face."""
    n = len(parent)
    require(returns.shape == (WINDOW_COUNT, n) and np.isfinite(returns).all()
            and np.isfinite(parent).all(), 'invalid holding shortfall LP inputs')
    gross = float(parent.sum())
    # Percent scaling keeps HiGHS' fixed tolerances meaningful for ETF returns.
    scaled = returns * 100.
    require(np.isfinite(scaled).all() and gross >= 0.
            and gross <= n*LEG_CAP + LP_TOL,
            'holding shortfall LP scaled returns or budget invalid')
    variables = n + 1 + WINDOW_COUNT  # x, alpha, then one z for each window
    scenario = np.zeros((WINDOW_COUNT, variables))
    scenario[:, :n] = -scaled
    scenario[:, n] = -1.
    scenario[np.arange(WINDOW_COUNT), n + 1 + np.arange(WINDOW_COUNT)] = -1.
    objective = np.zeros(variables)
    objective[n] = 1.
    objective[n + 1:] = 1. / TAIL_COUNT
    equality = np.zeros((1, variables))
    equality[0, :n] = 1.
    bounds = [(0., LEG_CAP)] * n + [(0., None)] * (1 + WINDOW_COUNT)
    first = linprog(objective, A_ub=scenario, b_ub=np.zeros(WINDOW_COUNT),
                    A_eq=equality, b_eq=np.array([gross]), bounds=bounds,
                    method='highs-ds', options=LP_OPTIONS)
    require(first.success and np.isfinite(first.fun),
            f'holding shortfall first LP failed: {first.message}')
    # d_i >= |x_i - parent_i|; constrain the first objective to its optimum.
    extended = variables + n
    constraints = np.zeros((WINDOW_COUNT + 1 + 2*n, extended))
    constraints[:WINDOW_COUNT, :variables] = scenario
    constraints[WINDOW_COUNT, :variables] = objective
    right = np.zeros(WINDOW_COUNT + 1 + 2*n)
    right[WINDOW_COUNT] = first.fun + LP_TOL
    for i in range(n):
        constraints[WINDOW_COUNT + 1 + 2*i, i] = 1.
        constraints[WINDOW_COUNT + 1 + 2*i, variables + i] = -1.
        right[WINDOW_COUNT + 1 + 2*i] = parent[i]
        constraints[WINDOW_COUNT + 2 + 2*i, i] = -1.
        constraints[WINDOW_COUNT + 2 + 2*i, variables + i] = -1.
        right[WINDOW_COUNT + 2 + 2*i] = -parent[i]
    second_objective = np.zeros(extended)
    second_objective[variables:] = 1.
    second_equality = np.zeros((1, extended))
    second_equality[0, :n] = 1.
    second = linprog(second_objective, A_ub=constraints, b_ub=right,
                     A_eq=second_equality, b_eq=np.array([gross]),
                     bounds=bounds + [(0., None)] * n,
                     method='highs-ds', options=LP_OPTIONS)
    require(second.success and np.isfinite(second.fun),
            f'holding shortfall L1 LP failed: {second.message}')
    optimum = second.x[:n].copy()
    require(np.isfinite(optimum).all() and (optimum >= -LP_TOL).all()
            and (optimum <= LEG_CAP + LP_TOL).all()
            and abs(float(optimum.sum()) - gross) <= LP_TOL,
            'holding shortfall LP violates the gross or leg bounds')
    optimum = np.clip(optimum, 0., LEG_CAP)
    residual = gross - float(optimum.sum())
    if residual:
        adjustable = np.flatnonzero((optimum < LEG_CAP if residual > 0 else optimum > 0))
        require(len(adjustable) > 0 and abs(residual) <= LP_TOL,
                'holding shortfall LP gross cannot be restored')
        optimum[adjustable[0]] += residual
    achieved = _expected_shortfall(returns, optimum) * 100.
    require(achieved <= first.fun + 5*LP_TOL,
            'holding shortfall L1 solution leaves the first optimum face')
    return optimum, {'lp_optimum_es': float(first.fun / 100.),
                     'lp_second_stage_es': float(achieved / 100.),
                     'lp_l1_turnover': float(np.abs(optimum - parent).sum()),
                     'lp_tolerance_percent_points': LP_TOL}


def _risk_step(parent, optimum, covariance):
    """Farthest point on the parent-to-optimum line under both risk limits."""
    direction = optimum - parent
    pvar = float(parent @ covariance @ parent)
    capvar = .045 ** 2
    tolerance = 1e-12  # annual variance units; permits parent roundoff only
    require(np.isfinite(pvar) and pvar >= 0. and pvar <= capvar + tolerance,
            'signed shortfall parent exceeds the original risk cap')
    if not np.any(direction):
        return parent.copy(), 0., pvar, pvar
    a = float(direction @ covariance @ direction)
    cross = float(parent @ covariance @ direction)
    require(np.isfinite([a, cross]).all() and a >= -tolerance,
            'shortfall covariance line invalid')
    a = max(0., a)
    limit = min(pvar, capvar)
    variance = lambda step: pvar + 2. * cross * step + a * step * step
    if variance(1.) <= limit + tolerance:
        step = 1.
    elif cross >= 0.:
        step = 0.
    elif a <= 0.:
        step = 0.
    else:
        discriminant = cross*cross - a*(pvar - limit)
        step = (min(1., max(0., (-cross + np.sqrt(discriminant))/a))
                if discriminant >= 0. else 0.)
    target = parent + step*direction
    actual = float(target @ covariance @ target)
    require(actual <= pvar + tolerance and actual <= capvar + tolerance,
            'shortfall target exceeds parent or common risk')
    return target, float(step), pvar, actual


def _tail_target(view, day, parent, sample, *, stress):
    held, windows, covariance = sample
    weights = parent.loc[held].to_numpy(dtype=float)
    # The marginal control pairs each leg's nonnegative loss ranks. Positive
    # returns become zero loss and cannot offset another leg's bad window.
    ordered = (np.sort(np.minimum(windows, 0.), axis=0) if stress else windows)
    optimum, lp = _solve_tail(ordered, weights)
    actual, step, original_risk, actual_risk = _risk_step(weights, optimum, covariance)
    target = parent.copy()
    target.loc[held] = actual
    require(abs(float(target.sum() - parent.sum())) <= 1e-10
            and target.ge(0).all() and target.le(LEG_CAP + 1e-12).all(),
            'shortfall target changes original gross or leg cap')
    facts = {'parent_gross': float(parent.sum()), 'held_count': len(held),
             'original_joint_es': _expected_shortfall(windows, weights),
             'actual_joint_es': _expected_shortfall(windows, actual),
             'actual_optimization_es': _expected_shortfall(ordered, actual),
             'original_risk': float(np.sqrt(original_risk)),
             'actual_risk': float(np.sqrt(actual_risk)),
             'risk_step': step, 'optimized_weights': {symbol: float(weight)
                                                     for symbol, weight in zip(held, optimum)},
             'stress': 'marginal_comonotonic' if stress else 'joint_original_windows',
             **lp}
    return target, facts


def _joint(view, day, parent, sample):
    return _tail_target(view, day, parent, sample, stress=False)


def _marginal(view, day, parent, sample):
    return _tail_target(view, day, parent, sample, stress=True)


def _risk_matched(view, day, parent, sample):
    candidate, candidate_facts = _joint(view, day, parent, sample)
    held, windows, covariance = sample
    p = parent.loc[held].to_numpy(dtype=float)
    desired = candidate.loc[held].to_numpy(dtype=float)
    target_variance = float(desired @ covariance @ desired)
    parent_variance = float(p @ covariance @ p)
    minimum = _box_minimum_variance(covariance, float(parent.sum()))
    minimum_variance = float(minimum @ covariance @ minimum)
    tolerance = 1e-12
    require(minimum_variance <= target_variance + tolerance,
            'same-gross minimum variance exceeds the candidate risk')
    if parent_variance <= target_variance + tolerance:
        step = 0.
    else:
        low, high = 0., 1.
        for _ in range(80):
            middle = (low + high) / 2.
            weights = p + middle * (minimum - p)
            if float(weights @ covariance @ weights) <= target_variance:
                high = middle
            else:
                low = middle
        step = high
    chosen = p + step * (minimum - p)
    result = parent.copy()
    result.loc[held] = chosen
    actual_variance = float(chosen @ covariance @ chosen)
    require(abs(float(result.sum() - parent.sum())) <= 1e-10
            and result.ge(0).all() and result.le(LEG_CAP + 1e-12).all()
            and actual_variance <= parent_variance + tolerance
            and actual_variance <= .045**2 + tolerance
            and abs(actual_variance - target_variance) <= tolerance,
            'same-risk variance control is infeasible')
    return result, {'parent_gross': float(parent.sum()),
                    'candidate_actual_es': candidate_facts['actual_joint_es'],
                    'candidate_actual_risk': candidate_facts['actual_risk'],
                    'matched_actual_risk': float(np.sqrt(actual_variance)),
                    'minimum_variance_risk': float(np.sqrt(minimum_variance)),
                    'variance_line_step': float(step),
                    'matched_actual_es': _expected_shortfall(windows, chosen)}


def _policy(values, target_rule, *, role, policy_config_sha256, source_gate_sha256):
    original = trend_equity_state_budgeted_minimum(values, role='original_state_minvar')
    parent_targets = original.targets['original_state_minvar']

    def rule(view, day):
        parent = parent_targets.loc[day].copy()
        require(parent.index.equals(pd.Index(SYMBOLS)) and np.isfinite(parent).all()
                and parent.ge(0).all() and parent.le(LEG_CAP + 1e-12).all(),
                'signed state-minimum parent differs from seven-leg bounds')
        sample = _sample(view, day, parent)
        if sample is None:
            return parent, {'parent_gross': float(parent.sum()),
                            'held_count': int(parent.gt(0).sum()),
                            'holding_history_ready': False, 'risk_step': 0.}
        target, facts = target_rule(view, day, parent, sample)
        return target, {'holding_history_ready': True, **facts}

    result = calculate_trend_targets(values, rule, role=role,
                        policy_config_sha256=policy_config_sha256,
                        source_gate_sha256=source_gate_sha256)
    require(result.decisions.equals(original.decisions),
            'state-minimum parent and shortfall formation phases differ')
    return result


def trend_joint_holding_shortfall(values, *, role='candidate',
                                  policy_config_sha256='', source_gate_sha256=''):
    """Minimize joint 13-of-126 completed-window loss on parent held legs."""
    return _policy(values, _joint, role=role, policy_config_sha256=policy_config_sha256,
                   source_gate_sha256=source_gate_sha256)


def trend_marginal_holding_shortfall(values, *, role='control',
                                     policy_config_sha256='', source_gate_sha256=''):
    """Same LP after per-leg losses are paired in common worst-to-best order."""
    return _policy(values, _marginal, role=role, policy_config_sha256=policy_config_sha256,
                   source_gate_sha256=source_gate_sha256)


def trend_tail_risk_matched_variance(values, *, role='control',
                                     policy_config_sha256='', source_gate_sha256=''):
    """Closest-to-parent variance minimum with the joint candidate's risk."""
    return _policy(values, _risk_matched, role=role,
                   policy_config_sha256=policy_config_sha256,
                   source_gate_sha256=source_gate_sha256)
