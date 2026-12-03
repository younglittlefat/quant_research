"""Close-observed seven-ETF horizon, loss, bucket, range, and episode rules."""

import numpy as np
import pandas as pd

from quant_research_signals.model import require
from quant_research_signals.trend import live_risk_cap
from quant_research_signals.trend_spiral import (
    SYMBOLS, allocate_trend_weights, _budget_limited, _budget_trace, calculate_trend_targets,
    _capped_waterfill, _empty, _source_panels, trend58_parent, _valid,
)


EQUITY = SYMBOLS[:3]
GOLD = (SYMBOLS[3],)
INDUSTRIAL = SYMBOLS[4:6]
AGRICULTURE = (SYMBOLS[6],)


def _horizon_selection(view, day, history, horizon, ready):
    selected = pd.Series(False, index=SYMBOLS)
    if len(history) == 253:
        momentum = history.iloc[-1] / history.iloc[-(horizon + 1)] - 1.
        selected = ready & momentum.gt(0)
    return selected


def _horizon_ready(view, day):
    history = view['prices'].loc[:day].tail(253)
    if len(history) != 253:
        return history, pd.Series(False, index=SYMBOLS)
    ready = (np.isfinite(history).all() & history.gt(0).all() &
             np.isfinite(view['sigma'].loc[day]) & view['sigma'].loc[day].gt(0))
    return history, ready


def trend_horizon_sleeves(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    """Independent 21/63/252 positive-momentum sleeves, each one third of target."""
    def rule(view, day):
        history, ready = _horizon_ready(view, day)
        sleeves, counts = [], {}
        for horizon in (21, 63, 252):
            selected = _horizon_selection(view, day, history, horizon, ready)
            sleeves.append(allocate_trend_weights(view, day, selected))
            counts[str(horizon)] = int(selected.sum())
        combined = sum(sleeves, _empty(view)) / 3.
        return live_risk_cap(combined, view, day), {
            'ready_count': int(ready.sum()), 'selected_by_horizon': counts,
            'pre_final_risk_gross': float(combined.sum()),
        }
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_horizon_long_only(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Identical three sleeves using the same 252-session signal and readiness."""
    def rule(view, day):
        history, ready = _horizon_ready(view, day)
        selected = _horizon_selection(view, day, history, 252, ready)
        target = allocate_trend_weights(view, day, selected)
        return live_risk_cap(target, view, day), {
            'ready_count': int(ready.sum()), 'selected_by_horizon': {'252': int(selected.sum())},
        }
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _loss_share_trim(view, day):
    parent, _, _, _ = trend58_parent(view, day)
    held = parent.index[parent.gt(0)]
    if not len(held):
        return parent, parent, {'loss_days': 0, 'trimmed_count': 0, 'released_gross': 0.}
    history = view['returns'].loc[:day, held].tail(63)
    require(len(history) == 63 and np.isfinite(history).all().all(),
            'complete held-leg 63-session loss history required')
    portfolio = history.to_numpy() @ parent.loc[held].to_numpy()
    loss = portfolio < 0
    if not loss.any():
        return parent, parent, {'loss_days': 0, 'trimmed_count': 0, 'released_gross': 0.}
    contribution = (-parent.loc[held] * history.loc[loss].mean()).clip(lower=0.)
    total = float(contribution.sum())
    if total <= 0:
        return parent, parent, {'loss_days': int(loss.sum()), 'trimmed_count': 0,
                                'released_gross': 0.}
    limit = total / len(held)
    reduced = contribution[contribution.gt(limit)]
    target = parent.copy()
    target.loc[reduced.index] *= limit / reduced
    target = live_risk_cap(target, view, day)
    return target, parent, {'loss_days': int(loss.sum()), 'trimmed_count': len(reduced),
                            'released_gross': float(parent.sum() - target.sum()),
                            'loss_share_budget': limit}


def trend_loss_share_trim(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        target, _, facts = _loss_share_trim(view, day)
        return target, facts
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_loss_share_budgeted_parent(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        candidate, parent, facts = _loss_share_trim(view, day)
        target = _budget_limited(view, day, parent, float(candidate.sum()))
        return target, {**facts, **_budget_trace(candidate, target)}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _economic_target(view, day, groups):
    _, chosen, _, _ = trend58_parent(view, day)
    sigma = view['sigma'].loc[day]
    chosen &= np.isfinite(sigma) & sigma.gt(0)
    target = _empty(view)
    group_facts = {}
    for label, symbols, budget in groups:
        eligible = [symbol for symbol in symbols if chosen[symbol]]
        allocation = min(budget, len(eligible) * .1875)
        if eligible:
            score = 1. / sigma.loc[eligible]
            target.loc[eligible] = _capped_waterfill(score, allocation)
        group_facts[label] = {'selected_count': len(eligible), 'target_before_risk': allocation,
                              'cash_before_risk': budget - allocation}
    return live_risk_cap(target, view, day), {
        'groups': group_facts, 'gross_before_risk': float(target.sum()),
    }


def trend_economic_buckets(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        return _economic_target(view, day, (
            ('equity', EQUITY, .25), ('gold', GOLD, .25),
            ('industrial', INDUSTRIAL, .25), ('agriculture', AGRICULTURE, .25),
        ))
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_economic_single_bucket(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        return _economic_target(view, day, (('all_seven', SYMBOLS, 1.),))
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _range_inputs(view, day):
    high, low, close, factor = _source_panels(
        view, 'observed_high', 'observed_low', 'observed_close', 'observed_adj_factor')
    high, low = high.loc[:day].tail(64), low.loc[:day].tail(64)
    close, factor = close.loc[:day].tail(64), factor.loc[:day].tail(64)
    ready = pd.Series(False, index=SYMBOLS)
    if len(high) != 64:
        return high, low, close, ready
    valid = (np.isfinite(high) & np.isfinite(low) & np.isfinite(close) &
             np.isfinite(factor) & high.gt(0) & low.gt(0) & close.gt(0) & factor.gt(0))
    H, L, C = high * factor, low * factor, close * factor
    valid &= np.isfinite(H) & np.isfinite(L) & np.isfinite(C) & H.ge(C) & C.ge(L)
    ready = valid.all() & _valid(view, day) & np.isfinite(view['sigma'].loc[day])
    return H, L, C, ready


def trend_range_expansion(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        high, low, _, ready = _range_inputs(view, day)
        selected = pd.Series(False, index=SYMBOLS)
        if len(high) == 64:
            up = high.diff().iloc[1:]
            down = -low.diff().iloc[1:]
            positive = up.where(up.gt(0) & up.gt(down), 0.).sum()
            negative = down.where(down.gt(0) & down.gt(up), 0.).sum()
            selected = ready & positive.gt(negative)
        return allocate_trend_weights(view, day, selected), {
            'ready_count': int(ready.sum()), 'selected_count': int(selected.sum()),
        }
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_range_close63(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        _, _, close, ready = _range_inputs(view, day)
        selected = pd.Series(False, index=SYMBOLS)
        if len(close) == 64:
            selected = ready & close.iloc[-1].gt(close.iloc[0])
        return allocate_trend_weights(view, day, selected), {
            'ready_count': int(ready.sum()), 'selected_count': int(selected.sum()),
        }
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _episode_rule(*, budgeted_parent):
    anchors = {symbol: None for symbol in SYMBOLS}
    prior_parent = {symbol: False for symbol in SYMBOLS}
    prior_selected = {symbol: False for symbol in SYMBOLS}

    def rule(view, day):
        parent, _, _, _ = trend58_parent(view, day)
        target = parent.copy()
        opened = paused = resumed = 0
        for symbol in SYMBOLS:
            active = bool(parent[symbol] > 0)
            if not active:
                anchors[symbol] = None
                target[symbol] = 0.
            else:
                price = float(view['prices'].loc[day, symbol])
                require(np.isfinite(price) and price > 0, 'active episode has no observed price')
                if not prior_parent[symbol]:
                    anchors[symbol] = price
                    opened += 1
                else:
                    require(anchors[symbol] is not None, 'active episode has no anchor')
                    if price < anchors[symbol]:
                        target[symbol] = 0.
                        paused += 1
                    elif not prior_selected[symbol]:
                        resumed += 1
            prior_parent[symbol] = active
            prior_selected[symbol] = bool(target[symbol] > 0)
        candidate = live_risk_cap(target, view, day)
        facts = {'opened_episodes': opened, 'paused_legs': paused, 'resumed_legs': resumed,
                 'candidate_gross': float(candidate.sum())}
        if budgeted_parent:
            matched = _budget_limited(view, day, parent, float(candidate.sum()))
            return matched, {**facts, **_budget_trace(candidate, matched)}
        return candidate, facts
    return rule


def trend_episode_anchor(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return calculate_trend_targets(values, _episode_rule(budgeted_parent=False), role=role,
                                   policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_episode_budgeted_parent(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return calculate_trend_targets(values, _episode_rule(budgeted_parent=True), role=role,
                                   policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)
