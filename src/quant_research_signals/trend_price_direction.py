"""Close-observed Round 66 price direction hypotheses and direct controls.

No source IO or account state enters this pure formation module.
"""
import numpy as np
import pandas as pd

from quant_research_signals.model import require
from quant_research_signals.trend_spiral import (
    SYMBOLS, GOLD, _valid, allocate_trend_weights, calculate_trend_targets, trend58_parent,
    _budget_limited, _budget_trace,
)


# Round 66 candidate definitions are close-observed pure formations.


def _cost_basis_selection(view, day, *, amount_weighted):
    prices = view['prices'].loc[:day].tail(63)
    amounts = view['amount'].loc[:day].tail(63)
    selected = pd.Series(False, index=SYMBOLS)
    if len(prices) != 63:
        return selected, {'history_ready': False, 'eligible_count': 0}
    eligible = (_valid(view, day) & np.isfinite(prices).all() & prices.gt(0).all()
                & np.isfinite(amounts).all() & amounts.gt(0).all())
    usable = eligible.index[eligible]
    basis = pd.Series(np.nan, index=SYMBOLS)
    if len(usable):
        ready_prices, ready_amounts = prices[usable], amounts[usable]
        if amount_weighted:
            basis.loc[usable] = ready_amounts.sum() / (ready_amounts / ready_prices).sum()
        else:
            basis.loc[usable] = 63 / (1 / ready_prices).sum()
    selected = eligible & view['prices'].loc[day].gt(basis)
    return selected, {'history_ready': True, 'eligible_count': int(eligible.sum()),
                      'selected_count': int(selected.sum()),
                      'cost_basis_proxy': basis.loc[usable].to_dict()}


def trend_cost_basis_above(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        chosen, facts = _cost_basis_selection(view, day, amount_weighted=True)
        return allocate_trend_weights(view, day, chosen), facts
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_cost_equal_amount(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        chosen, facts = _cost_basis_selection(view, day, amount_weighted=False)
        return allocate_trend_weights(view, day, chosen), facts
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _fast_risk_target(view, day, *, lagged):
    parent, _, _, _ = trend58_parent(view, day)
    held = parent.index[parent.gt(0)]
    if not len(held):
        return parent, {'parent_gross': 0.0, 'risk_window': 'lagged_21' if lagged else 'current_21'}
    history = view['returns'].loc[:day, held].tail(42)
    require(len(history) == 42, '21-session risk window unavailable')
    window = history.iloc[:21] if lagged else history.iloc[-21:]
    require(window.notna().all().all() and np.isfinite(window).all().all(),
            'held risk window incomplete')
    portfolio = window.to_numpy() @ parent.loc[held].to_numpy()
    sigma = float(np.std(portfolio, ddof=1) * np.sqrt(252))
    require(np.isfinite(sigma), 'portfolio risk window is nonfinite')
    factor = min(1., .045 / sigma) if sigma > 0 else 1.
    target = parent * factor
    return target, {'parent_gross': float(parent.sum()), 'risk_sigma21': sigma,
                    'risk_factor': factor, 'risk_window': 'lagged_21' if lagged else 'current_21'}


def trend_fast_risk_cap(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        return _fast_risk_target(view, day, lagged=False)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_lagged_risk_cap(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        return _fast_risk_target(view, day, lagged=True)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _channel_states(view, exit_window, *, through=None):
    prices = view['prices'].loc[:through] if through is not None else view['prices']
    # A missing, infinite, zero, or negative observation clears the position.
    ready = (prices.gt(0) & np.isfinite(prices)).rolling(64, min_periods=64).sum().eq(64)
    prior_high = prices.shift(1).rolling(63, min_periods=63).max()
    prior_low = prices.shift(1).rolling(exit_window, min_periods=exit_window).min()
    enter = prices.gt(prior_high)
    leave = prices.lt(prior_low)
    event = pd.DataFrame(np.where(~ready, 0., np.where(enter, 1.,
                         np.where(leave, 0., np.nan))), index=prices.index, columns=prices.columns)
    return event.ffill().fillna(0.).eq(1.)


def _channel_policy(values, *, exit_window, role, policy_config_sha256, source_gate_sha256):
    states = None
    def rule(view, day):
        nonlocal states
        if states is None:
            states = _channel_states(view, exit_window, through=view['decision_dates'][-1])
        chosen = states.loc[day] & _valid(view, day)
        return allocate_trend_weights(view, day, chosen), {'selected_count': int(chosen.sum()),
                                               'channel_exit_window': exit_window}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_channel_fast_exit(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _channel_policy(values, exit_window=20, role=role,
                           policy_config_sha256=policy_config_sha256,
                           source_gate_sha256=source_gate_sha256)


def trend_channel_slow_exit(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _channel_policy(values, exit_window=63, role=role,
                           policy_config_sha256=policy_config_sha256,
                           source_gate_sha256=source_gate_sha256)


def _metal_gold_state(view, day):
    metal, gold = '159980.SZ', GOLD
    prices = view['prices'].loc[:day, [metal, gold]].tail(63)
    if (len(prices) != 63 or not np.isfinite(prices).all().all()
            or not prices.gt(0).all().all()):
        return False, False, {'history_ready': False}
    ratio = np.log(prices[metal] / prices[gold])
    centered = ratio - ratio.iloc[0]
    spread = float(centered.iloc[-1] - centered.mean())
    above = spread > 0
    return True, above, {'history_ready': True, 'relative_log_price': float(ratio.iloc[-1]),
                         'relative_log_mean63': float(ratio.mean()),
                         'centered_spread': spread}


def _metal_gold_target(view, day, *, defensive_when_above):
    from quant_research_signals.trend import live_risk_cap
    parent, _, _, _ = trend58_parent(view, day)
    ready, above, facts = _metal_gold_state(view, day)
    defensive = ready and (above if defensive_when_above else not above)
    target = parent.copy()
    if defensive:
        target.loc[[code for code in SYMBOLS if code not in (GOLD, '159985.SZ')]] = 0.
        target = live_risk_cap(target, view, day)
    return target, parent, {**facts, 'defensive': defensive,
                            'parent_gross': float(parent.sum()),
                            'retained_gross': float(target.sum())}


def trend_metal_gold_cycle(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        target, _, facts = _metal_gold_target(view, day, defensive_when_above=False)
        return target, facts
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_metal_gold_cycle_reverse(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        target, _, facts = _metal_gold_target(view, day, defensive_when_above=True)
        return target, facts
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_metal_gold_cycle_budgeted_parent(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        candidate, parent, facts = _metal_gold_target(view, day, defensive_when_above=False)
        target = _budget_limited(view, day, parent, float(candidate.sum()))
        return target, {**facts, **_budget_trace(candidate, target)}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _market_residual_selection(view, day, *, remove_factor):
    history = view['returns'].loc[:day].tail(63)
    chosen = pd.Series(False, index=SYMBOLS)
    if len(history) != 63:
        return chosen, {'history_ready': False, 'eligible_count': 0}
    eligible = (_valid(view, day) & np.isfinite(view['sigma'].loc[day])
                & history.notna().all() & np.isfinite(history).all())
    candidates = eligible.index[eligible]
    estimated, applied, intercepts = {}, {}, {}
    for code in candidates:
        other = candidates.drop(code)
        if len(other) < 3:
            continue
        common = history.loc[:, other].mean(axis=1)
        variance = float(common.var(ddof=1))
        if not np.isfinite(variance) or variance <= 0:
            continue
        beta = float(history[code].cov(common) / variance)
        intercept = float((history[code] - (beta * common if remove_factor else 0)).mean())
        if not np.isfinite(beta) or not np.isfinite(intercept):
            continue
        estimated[code] = beta
        applied[code] = beta if remove_factor else 0.
        intercepts[code] = intercept
        chosen[code] = intercept > 0
    return chosen, {'history_ready': bool(estimated), 'eligible_count': len(estimated),
                    'selected_count': int(chosen.sum()), 'beta_estimated': estimated,
                    'beta_applied': applied,
                    'intercept': intercepts}


def trend_market_residual(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        chosen, facts = _market_residual_selection(view, day, remove_factor=True)
        return allocate_trend_weights(view, day, chosen), facts
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_unadjusted_mean(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        chosen, facts = _market_residual_selection(view, day, remove_factor=False)
        return allocate_trend_weights(view, day, chosen), facts
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)
