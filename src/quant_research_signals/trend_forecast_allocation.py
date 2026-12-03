"""Frozen R70 completed-label, held-risk, price-path and clock hypotheses.

Only close-observed data enter these pure formation rules. The account adapter
retains the existing 20-session decision and next-observed-open execution clock.
"""

from itertools import combinations, product

import numpy as np
import pandas as pd

from quant_research_signals.model import require
from quant_research_signals.trend import live_risk_cap
from quant_research_signals.trend_spiral import (
    SYMBOLS, allocate_trend_weights, _amount_magnitude, calculate_trend_targets, _capped_waterfill,
    _empty, _risk_feasible_step, trend58_parent, _valid,
)


def _original_risk_step(view, day, parent, optimum):
    """Keep the parent's exact gross and interpolate under original S."""
    direction = optimum - parent
    step = _risk_feasible_step(view, day, parent, direction, 1.)
    target = parent + step * direction
    require(abs(float(target.sum() - parent.sum())) <= 1e-10
            and target.ge(-1e-10).all() and target.le(.1875 + 1e-10).all(),
            "forecast interpolation leaves the parent's feasible budget")
    return target.clip(lower=0.), float(step)


def _completed_labels(view, day, symbol, signal_cache=None):
    """Twelve historical decisions and their subsequently completed labels."""
    index = view['prices'].index
    t = index.get_loc(day)
    if t < 303:
        return 0., {'ready': False, 'positive_signals': 0, 'positive_hits': 0,
                    'up_windows': 0}
    prices = view['prices'][symbol]
    returns = view['returns'][symbol]
    amount = view['amount'][symbol]
    signal_cache = {} if signal_cache is None else signal_cache
    signal_count = hits = up_count = 0
    for number in range(12):
        start = t - 240 + 20 * number
        end = start + 20
        path = prices.iloc[start:end + 1].to_numpy(dtype=float)
        history = returns.iloc[start - 62:start + 1].to_numpy(dtype=float)
        cash = amount.iloc[start - 62:start + 1].to_numpy(dtype=float)
        sigma = float(view['sigma'][symbol].iloc[start])
        if (len(path) != 21 or len(history) != 63 or len(cash) != 63
                or not np.isfinite(path).all() or not (path > 0).all()
                or not np.isfinite(history).all() or not np.isfinite(cash).all()
                or not (cash >= 0).all() or cash.sum() <= 0
                or not np.isfinite(sigma) or sigma <= 0):
            return 0., {'ready': False, 'positive_signals': 0, 'positive_hits': 0,
                        'up_windows': 0}
        anchor_day = index[start]
        if anchor_day not in signal_cache:
            chosen, valid, _ = _amount_magnitude(view, anchor_day, relative=False)
            signal_cache[anchor_day] = (chosen, valid)
        chosen, valid = signal_cache[anchor_day]
        if not bool(valid[symbol]):
            return 0., {'ready': False, 'positive_signals': 0, 'positive_hits': 0,
                        'up_windows': 0}
        positive = bool(chosen[symbol])
        up = bool(path[-1] > path[0])
        signal_count += positive
        hits += positive and up
        up_count += up
    edge = ((hits + 1) / (signal_count + 2) - (up_count + 1) / 14
            if signal_count else 0.)
    return float(edge), {'ready': True, 'positive_signals': int(signal_count),
                         'positive_hits': int(hits), 'up_windows': int(up_count)}


def _completed_policy(values, orientation, *, role, policy_config_sha256, source_gate_sha256):
    signal_cache = {}

    def rule(view, day):
        parent, _, _, _ = trend58_parent(view, day)
        held = parent.index[parent.gt(0)]
        gross = float(parent.sum())
        if held.empty:
            return parent, {'parent_gross': 0., 'ready_held': 0,
                            'risk_step': 0., 'target_gross': 0.}
        edges, facts = {}, {}
        for symbol in held:
            edge, fact = _completed_labels(view, day, symbol, signal_cache)
            edges[symbol], facts[symbol] = edge, fact
        sigma = view['sigma'].loc[day, held]
        require(np.isfinite(sigma).all() and sigma.gt(0).all(),
                'held trend leg has invalid current volatility')
        factors = pd.Series({symbol: orientation(edges[symbol]) for symbol in held})
        score = factors / sigma
        optimum = _empty(view)
        optimum.loc[held] = _capped_waterfill(score, gross)
        target, step = _original_risk_step(view, day, parent, optimum)
        return target, {'parent_gross': gross, 'ready_held': sum(
            fact['ready'] for fact in facts.values()), 'edges': edges,
            'historical_labels': facts, 'risk_step': step,
            'target_gross': float(target.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_completed_signal_tilt(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _completed_policy(values, lambda edge: 1. + edge, role=role,
                             policy_config_sha256=policy_config_sha256,
                             source_gate_sha256=source_gate_sha256)


def trend_completed_signal_neutral(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _completed_policy(values, lambda edge: 1., role=role,
                             policy_config_sha256=policy_config_sha256,
                             source_gate_sha256=source_gate_sha256)


def trend_completed_signal_reverse(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _completed_policy(values, lambda edge: 1. - edge, role=role,
                             policy_config_sha256=policy_config_sha256,
                             source_gate_sha256=source_gate_sha256)


def _kkt_ok(matrix, weights, gross, cap=.1875):
    """Necessary and sufficient box-simplex KKT test for positive definite C."""
    matrix = np.asarray(matrix, dtype=float)
    diagonal = np.diag(matrix)
    if not np.isfinite(matrix).all() or not np.isfinite(diagonal).all() or not (diagonal > 0).all():
        return False
    matrix = matrix / float(diagonal.max())
    tol_w = 1e-10
    tol_g = 1e-10 * max(1., float(np.max(np.abs(matrix))))
    if (not np.isfinite(weights).all() or abs(float(weights.sum()) - gross) > tol_w
            or (weights < -tol_w).any() or (weights > cap + tol_w).any()):
        return False
    gradient = 2. * matrix @ weights
    lower = weights <= tol_w
    upper = weights >= cap - tol_w
    free = ~(lower | upper)
    if free.any():
        lam = float(np.mean(gradient[free]))
        return (np.max(np.abs(gradient[free] - lam)) <= tol_g
                and (not lower.any() or np.min(gradient[lower]) >= lam - tol_g)
                and (not upper.any() or np.max(gradient[upper]) <= lam + tol_g))
    low = float(np.max(gradient[upper])) if upper.any() else -np.inf
    high = float(np.min(gradient[lower])) if lower.any() else np.inf
    return low <= high + tol_g


def _box_minimum_variance(matrix, gross, cap=.1875):
    """Enumerate at most seven active bounds, returning the first KKT solution."""
    matrix = np.asarray(matrix, dtype=float)
    n = len(matrix)
    require(matrix.shape == (n, n) and n > 0 and np.isfinite(matrix).all()
            and (np.diag(matrix) > 0).all() and gross >= 0
            and gross <= n * cap + 1e-10, 'invalid held-risk optimization inputs')
    matrix = matrix / float(np.diag(matrix).max())
    require(np.allclose(matrix, matrix.T, rtol=0, atol=1e-12),
            'held-risk covariance is not symmetric')
    if gross <= 1e-12:
        return np.zeros(n)
    if abs(gross - n * cap) <= 1e-12:
        return np.full(n, cap)
    for count in range(n + 1):
        for active in combinations(range(n), count):
            for bounds in product((0., cap), repeat=count):
                fixed = np.zeros(n)
                fixed[list(active)] = bounds
                free = [i for i in range(n) if i not in active]
                remaining = gross - float(fixed.sum())
                if remaining < -1e-10 or remaining > len(free) * cap + 1e-10:
                    continue
                if free:
                    core = matrix[np.ix_(free, free)]
                    rhs = -2. * matrix[np.ix_(free, active)] @ fixed[list(active)]
                    system = np.block([[2. * core, -np.ones((len(free), 1))],
                                       [np.ones((1, len(free))), np.zeros((1, 1))]])
                    try:
                        solution = np.linalg.solve(system, np.r_[rhs, remaining])
                    except np.linalg.LinAlgError:
                        continue
                    fixed[free] = solution[:-1]
                if _kkt_ok(matrix, fixed, gross, cap):
                    return np.clip(fixed, 0., cap)
    raise ValueError('held-risk active-set solve has no KKT-feasible optimum')


def _held_variance_policy(values, diagonal, *, role, policy_config_sha256, source_gate_sha256):
    def rule(view, day):
        parent, _, _, _ = trend58_parent(view, day)
        held = parent.index[parent.gt(0)]
        gross = float(parent.sum())
        if held.empty:
            return parent, {'parent_gross': 0., 'held_count': 0, 'risk_step': 0.}
        history = view['returns'].loc[:day, held].tail(63)
        require(len(history) == 63 and np.isfinite(history.to_numpy()).all(),
                'held trend covariance history incomplete')
        sample = history.cov().to_numpy()
        require(np.isfinite(sample).all() and (np.diag(sample) > 0).all(),
                'held trend covariance invalid')
        matrix = (np.diag(np.diag(sample)) if diagonal
                  else .5 * (sample + np.diag(np.diag(sample))))
        optimum = _box_minimum_variance(matrix, gross)
        direction = _empty(view)
        direction.loc[held] = optimum
        target, step = _original_risk_step(view, day, parent, direction)
        return target, {'parent_gross': gross, 'held_count': len(held),
                        'qp_zero_legs': int((optimum <= 1e-10).sum()),
                        'qp_full_cap_legs': int((optimum >= .1875 - 1e-10).sum()),
                        'risk_step': step, 'target_gross': float(target.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_held_minimum_variance(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _held_variance_policy(values, False, role=role,
                                 policy_config_sha256=policy_config_sha256,
                                 source_gate_sha256=source_gate_sha256)


def trend_held_diagonal_variance(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _held_variance_policy(values, True, role=role,
                                 policy_config_sha256=policy_config_sha256,
                                 source_gate_sha256=source_gate_sha256)


def _price_path_signs(view, day):
    history = view['prices'].loc[:day].tail(126)
    signs = pd.Series(False, index=SYMBOLS)
    endpoints = pd.Series(False, index=SYMBOLS)
    ready = pd.Series(False, index=SYMBOLS)
    if len(history) != 126:
        return signs, endpoints, ready
    sigma = view['sigma'].loc[day]
    for symbol in SYMBOLS:
        prices = history[symbol].to_numpy(dtype=float)
        if (not np.isfinite(prices).all() or not (prices > 0).all()
                or not np.isfinite(sigma[symbol]) or sigma[symbol] <= 0):
            continue
        ready[symbol] = True
        endpoints[symbol] = bool(prices[-1] > prices[0])
        if np.all(prices == prices[0]):
            continue
        log_prices = np.log(prices)
        # Pair x=k with x=125-k: the centered intercept cancels exactly.
        numerator = sum((62.5 - k) * (log_prices[125 - k] - log_prices[k])
                        for k in range(63))
        signs[symbol] = bool(numerator > 0.)
    return signs, endpoints, ready


def _regression_policy(values, endpoint, *, role, policy_config_sha256, source_gate_sha256):
    def rule(view, day):
        slope, ends, ready = _price_path_signs(view, day)
        selected = ends if endpoint else slope
        return allocate_trend_weights(view, day, selected), {
            'ready_count': int(ready.sum()), 'selected_count': int(selected.sum()),
            'slope_endpoint_disagreements': int((slope != ends).sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_regression_slope(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _regression_policy(values, False, role=role,
                              policy_config_sha256=policy_config_sha256,
                              source_gate_sha256=source_gate_sha256)


def trend_regression_endpoint(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _regression_policy(values, True, role=role,
                              policy_config_sha256=policy_config_sha256,
                              source_gate_sha256=source_gate_sha256)


def _directional_states(view, through, *, fixed_anchor):
    """Advance each post-listing state once per visible close, never backdating."""
    prices = view['prices'].loc[:through]
    states = pd.DataFrame(0, index=prices.index, columns=SYMBOLS, dtype=int)
    root_twenty = np.sqrt(20.)
    for symbol in SYMBOLS:
        observed = prices[symbol].to_numpy(dtype=float)
        valid = np.isfinite(observed) & (observed > 0)
        log_prices = np.full(len(observed), np.nan)
        log_prices[valid] = np.log(observed[valid])
        state_rows = np.zeros(len(observed), dtype=int)
        direction = 0
        initialized = False
        anchor = high = low = 0.
        for row in range(len(observed)):
            if not initialized and (row < 64 or not valid[row]
                                    or not valid[row - 64:row].all()):
                continue
            require(valid[row] and valid[row - 64:row].all(),
                    f'directional state has a missing post-start close: {symbol}')
            current = log_prices[row]
            # Prior 63 log returns end at yesterday, so today's shock cannot
            # alter today's confirmation distance.
            prior = np.diff(log_prices[row - 64:row])
            require(len(prior) == 63 and np.isfinite(prior).all(),
                    f'directional prior-return history incomplete: {symbol}')
            distance = float(np.std(prior, ddof=1) * root_twenty)
            require(np.isfinite(distance) and distance >= 0.,
                    f'directional volatility distance invalid: {symbol}')
            if not initialized:
                if distance > 0.:
                    initialized = True
                    anchor = high = low = current
                continue
            if direction == 0:
                if distance > 0. and current - anchor >= distance:
                    direction = 1
                    anchor = high = low = current
                elif distance > 0. and anchor - current >= distance:
                    direction = -1
                    anchor = high = low = current
            elif direction == 1:
                reference = anchor if fixed_anchor else high
                if distance > 0. and reference - current >= distance:
                    direction = -1
                    anchor = high = low = current
                elif not fixed_anchor:
                    high = max(high, current)
            else:
                reference = anchor if fixed_anchor else low
                if distance > 0. and current - reference >= distance:
                    direction = 1
                    anchor = high = low = current
                elif not fixed_anchor:
                    low = min(low, current)
            state_rows[row] = direction
        states[symbol] = state_rows
    return states


def _directional_policy(values, fixed_anchor, *, role, policy_config_sha256, source_gate_sha256):
    states = switches = None

    def rule(view, day):
        nonlocal states, switches
        if states is None:
            states = _directional_states(
                view, view['decision_dates'][-1], fixed_anchor=fixed_anchor)
            changed = states.ne(states.shift())
            changed.iloc[0] = False
            switches = changed.cumsum()
        sigma = view['sigma'].loc[day]
        selected = (states.loc[day].eq(1) & _valid(view, day)
                    & np.isfinite(sigma))
        return allocate_trend_weights(view, day, selected), {
            'up_state_count': int(states.loc[day].eq(1).sum()),
            'selected_count': int(selected.sum()),
            'confirmed_switches_through_day': int(switches.loc[day].sum())}

    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_directional_change(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _directional_policy(values, False, role=role,
                               policy_config_sha256=policy_config_sha256,
                               source_gate_sha256=source_gate_sha256)


def trend_directional_fixed_anchor(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _directional_policy(values, True, role=role,
                               policy_config_sha256=policy_config_sha256,
                               source_gate_sha256=source_gate_sha256)


def _variance_ratio(prices):
    """Twelve nonoverlapping 20-return sums over the latest 240 log returns."""
    series = np.asarray(prices, dtype=float)
    require(series.shape == (253,) and np.isfinite(series).all()
            and (series > 0).all(), 'variance-clock price history invalid')
    daily = np.diff(np.log(series))[-240:]
    if not np.isfinite(daily).all() or np.all(daily == daily[0]):
        return None
    denominator = 20. * float(np.var(daily, ddof=1))
    if not np.isfinite(denominator) or denominator <= 0.:
        return None
    groups = daily.reshape(12, 20).sum(axis=1)
    ratio = float(np.var(groups, ddof=1) / denominator)
    return ratio if np.isfinite(ratio) and ratio >= 0. else None


def _variance_clock(view, day):
    history = view['prices'].loc[:day].tail(253)
    ratios = pd.Series(np.nan, index=SYMBOLS)
    fast = pd.Series(False, index=SYMBOLS)
    slow = pd.Series(False, index=SYMBOLS)
    ready = pd.Series(False, index=SYMBOLS)
    if len(history) != 253:
        return ratios, fast, slow, ready
    fast_chosen, fast_valid, _ = _amount_magnitude(view, day, relative=False)
    amount = view['amount'].loc[:day].tail(63)
    for symbol in SYMBOLS:
        prices = history[symbol].to_numpy(dtype=float)
        cash = amount[symbol].to_numpy(dtype=float)
        if (not fast_valid[symbol] or not np.isfinite(prices).all()
                or not (prices > 0).all() or len(cash) != 63
                or not np.isfinite(cash).all() or not (cash >= 0).all()
                or cash.sum() <= 0):
            continue
        ratio = _variance_ratio(prices)
        if ratio is None:
            continue
        ratios[symbol] = ratio
        fast[symbol] = bool(fast_chosen[symbol])
        slow[symbol] = bool(prices[-1] > prices[0])
        ready[symbol] = True
    return ratios, fast, slow, ready


def _variance_policy(values, choose, *, role, policy_config_sha256, source_gate_sha256):
    def rule(view, day):
        ratios, fast, slow, ready = _variance_clock(view, day)
        selected = pd.Series(
            {symbol: (bool(choose(ratios[symbol], fast[symbol], slow[symbol]))
                      if ready[symbol] else False) for symbol in SYMBOLS})
        return allocate_trend_weights(view, day, selected), {
            'ready_count': int(ready.sum()), 'selected_count': int(selected.sum()),
            'fast_branch_count': int((ready & ratios.gt(1.)).sum()),
            'fast_slow_disagreements': int((ready & (fast != slow)).sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_variance_clock_choice(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _variance_policy(values, lambda ratio, fast, slow: fast if ratio > 1. else slow,
                            role=role, policy_config_sha256=policy_config_sha256,
                            source_gate_sha256=source_gate_sha256)


def trend_variance_clock_reverse(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _variance_policy(values, lambda ratio, fast, slow: slow if ratio > 1. else fast,
                            role=role, policy_config_sha256=policy_config_sha256,
                            source_gate_sha256=source_gate_sha256)


def trend_variance_clock_fixed_mix(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        ratios, fast, slow, ready = _variance_clock(view, day)
        fast_target = allocate_trend_weights(view, day, ready & fast)
        slow_target = allocate_trend_weights(view, day, ready & slow)
        combined = (fast_target + slow_target) / 2.
        return live_risk_cap(combined, view, day), {
            'ready_count': int(ready.sum()),
            'fast_selected_count': int((ready & fast).sum()),
            'slow_selected_count': int((ready & slow).sum()),
            'fast_branch_count': int((ready & ratios.gt(1.)).sum()),
            'pre_final_risk_gross': float(combined.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


R70_FUNCTIONS = (
    trend_completed_signal_tilt, trend_completed_signal_neutral,
    trend_completed_signal_reverse, trend_held_minimum_variance,
    trend_held_diagonal_variance, trend_regression_slope,
    trend_regression_endpoint, trend_directional_change,
    trend_directional_fixed_anchor, trend_variance_clock_choice,
    trend_variance_clock_reverse, trend_variance_clock_fixed_mix,
)
