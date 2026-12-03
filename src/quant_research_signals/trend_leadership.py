"""Frozen Round 78 leadership rules on the observed 28-ETF formation clock."""

from fractions import Fraction
from math import ceil, sqrt

import numpy as np
import pandas as pd

from quant_research_signals.trend_eight_universe import EIGHT_SYMBOLS
from quant_research_signals.trend_global_rotation import GROUPS
from quant_research_signals.trend_industry_rotation import _group_scores, _prepared, _target, _winner
from quant_research_signals.trend_spiral import calculate_trend_targets


def _prepare(view, symbols):
    state = _prepared(view, symbols)
    prices = state['prices']
    positive = prices.gt(0) & np.isfinite(prices)
    ready253 = positive.rolling(253, min_periods=253).sum().eq(253)
    ready147 = positive.rolling(147, min_periods=147).sum().eq(147)
    state['momentum'][252] = np.log(prices / prices.shift(252)).where(ready253)
    state['momentum'][5] = np.log(prices / prices.shift(5)).where(state['mature'])
    state['old126'] = np.log(prices.shift(20) / prices.shift(146)).where(ready147)
    state['prior20_low'] = prices.shift(1).rolling(20, min_periods=20).min()
    return state


def _classes(state, day):
    momentum = state['momentum'][252].loc[day]
    classes = []
    for number, group in enumerate(GROUPS):
        legs = momentum.loc[list(group)]
        if legs.isna().any():
            continue
        score = sum((Fraction.from_float(float(value)) for value in legs), Fraction()) / len(group)
        if score > 0:
            classes.append((number, score, tuple(code for code in group if legs[code] > 0)))
    return sorted(classes, key=lambda row: (-row[1], row[0]))


def _class_target(state, classes):
    return _target(state['symbols'], classes[0][2] if classes else ())


def _satellite(state, day, *, control):
    classes = _classes(state, day)
    parent = _class_target(state, classes)
    selected = None
    groups = {}
    if classes and classes[0][0] == 0:
        groups = _group_scores(state, day, region=True)
        equity_members = set(classes[0][2])
        momentum = state['momentum'][63].loc[day]
        qualified = {index: row[63] - float(momentum[row['reference']])
                     for index, row in groups.items()
                     if row['reference'] in equity_members and row[126] > 0 and
                     row[63] - momentum[row['reference']] > 0}
        selected = _winner(qualified)
    if selected is None or control == 'core':
        return parent, {'parent_class': classes[0][0] if classes else None,
                        'selected_group': selected}
    chosen = (groups[selected]['reference'],) if control == 'index' else groups[selected]['members']
    return .5 * parent + .5 * _target(state['symbols'], chosen), {
        'parent_class': 0, 'selected_group': selected, 'selected_members': chosen}


def _rank_policy(*, control):
    previous_first = None
    incumbent = None

    def policy(state, day):
        nonlocal previous_first, incumbent
        groups = _group_scores(state, day)
        ranked = sorted((index for index, row in groups.items() if row[126] > 0),
                        key=lambda index: (-groups[index][126], index))
        first = ranked[0] if ranked else None
        if incumbent not in ranked[:2]:
            incumbent = first if first is not None and first == previous_first else None
        candidate = incumbent
        previous_first = first
        selected = (first if control == 'immediate' else
                    first if control == 'same_dates' and candidate is not None else candidate)
        target = (_target(state['symbols'], groups[selected]['members']) if selected is not None
                  else _class_target(state, _classes(state, day)))
        return target, {'leader': first, 'held_group': candidate, 'selected_group': selected,
                        'eligible_groups': len(ranked)}

    return policy


def _pullback(state, day, *, control):
    old = state['old126'].loc[day]
    old_positive = sorted((code for code in state['symbols'] if pd.notna(old[code]) and old[code] > 0),
                          key=lambda code: (-old[code], code))
    top = old_positive[:ceil(len(old_positive) / 4)]
    current = state['momentum'][126].loc[day]
    top = [code for code in top if pd.notna(current[code]) and current[code] > 0]
    m20, m5 = state['momentum'][20].loc[day], state['momentum'][5].loc[day]
    recovered = [code for code in top if m20[code] < 0 and m5[code] > 0]
    selected = None
    if recovered:
        if control == 'hot':
            selected = min(top, key=lambda code: (-m20[code], code))
        else:
            selected = min(recovered, key=lambda code: (m20[code], code))
    target = (_target(state['symbols'], (selected,)) if selected is not None
              else _class_target(state, _classes(state, day)))
    return target, {'old_positive': len(old_positive), 'old_top': tuple(top),
                    'recovered': len(recovered), 'selected': selected}


def _broken_class(state, day, members):
    prices = state['prices'].loc[:day, list(members)].tail(64)
    daily = np.log(prices.iloc[1:].to_numpy() / prices.iloc[:-1].to_numpy()).mean(axis=1)
    path = np.r_[0., daily.cumsum()]
    loss = float(path.max() - path[-1])
    sigma = float(np.std(daily, ddof=1))
    return loss > 2 * sigma * sqrt(20), loss, sigma


def _trail(state, day, *, control):
    classes = _classes(state, day)
    parent = _class_target(state, classes)
    if not classes:
        return parent, {'parent_class': None, 'broken': False, 'selected_class': None}
    broken, loss, sigma = _broken_class(state, day, classes[0][2])
    selected = classes[0]
    if broken:
        selected = None
        if control != 'cash':
            selected = next((row for row in classes[1:]
                             if not _broken_class(state, day, row[2])[0]), None)
    target = _target(state['symbols'], selected[2] if selected is not None else ())
    return target, {'parent_class': classes[0][0], 'broken': broken,
                    'selected_class': selected[0] if selected is not None else None,
                    'class_loss': loss, 'class_sigma': sigma}


def _channel_policy(*, control):
    cursor = -1
    active = None
    pending = None

    def policy(state, day):
        nonlocal cursor, active, pending
        prices = state['prices'].to_numpy()
        breakout = state['breakout'].to_numpy()
        low = state['prior20_low'].to_numpy()
        if active is None:
            active = [False] * len(state['symbols'])
            pending = [[] for _ in state['symbols']]
        end = state['prices'].index.get_loc(day)
        for pos in range(cursor + 1, end + 1):
            for col in range(len(state['symbols'])):
                price = prices[pos, col]
                if not np.isfinite(price) or price <= 0:
                    active[col] = False
                    pending[col].clear()
                    continue
                if active[col] and np.isfinite(low[pos, col]) and price < low[pos, col]:
                    active[col] = False
                    pending[col].clear()
                    continue  # Exit wins over a new breakout on this close.
                remaining = []
                for event_price, confirmations in pending[col]:
                    if price >= event_price:
                        confirmations += 1
                        if confirmations == 3:
                            active[col] = True
                        else:
                            remaining.append((event_price, confirmations))
                pending[col] = remaining
                if breakout[pos, col]:
                    pending[col].append((price, 0))
        cursor = end
        m126, m20 = state['momentum'][126].loc[day], state['momentum'][20].loc[day]
        eligible = {code: float(m20[code]) for col, code in enumerate(state['symbols'])
                    if active[col] and pd.notna(m126[code]) and m126[code] > 0}
        if control == 'same_dates' and eligible:
            eligible = {code: float(m20[code]) for code in state['symbols']
                        if pd.notna(m126[code]) and m126[code] > 0}
        selected = _winner(eligible)
        return _target(state['symbols'], (selected,) if selected else ()), {
            'active_count': sum(active), 'eligible_count': len(eligible), 'selected': selected}

    return policy


def _run(values, policy, *, role, policy_config_sha256, source_gate_sha256):
    symbols = tuple(values['prices'].columns)
    state = None

    def rule(view, day):
        nonlocal state
        if state is None:
            state = _prepare(view, symbols)
        return policy(state, day)

    return calculate_trend_targets(values, rule, role=role,
                                   policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256,
                                   max_leg_weight=1.0, symbols=symbols)


def trend_leadership_equity_satellite(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _satellite(s, d, control='satellite'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_leadership_satellite_index(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _satellite(s, d, control='index'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_leadership_class_core(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _satellite(s, d, control='core'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_leadership_rank_residence(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, _rank_policy(control='candidate'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_leadership_rank_immediate(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, _rank_policy(control='immediate'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_leadership_rank_same_dates(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, _rank_policy(control='same_dates'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_leadership_pullback_recovery(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _pullback(s, d, control='candidate'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_leadership_pullback_hot(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _pullback(s, d, control='hot'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_leadership_class_trail(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _trail(s, d, control='rotate'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_leadership_trail_cash(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _trail(s, d, control='cash'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_leadership_channel_residence(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, _channel_policy(control='candidate'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_leadership_channel_same_dates(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, _channel_policy(control='same_dates'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


LEADERSHIP_RULES = (
    trend_leadership_equity_satellite, trend_leadership_satellite_index,
    trend_leadership_class_core, trend_leadership_rank_residence,
    trend_leadership_rank_immediate, trend_leadership_rank_same_dates,
    trend_leadership_pullback_recovery, trend_leadership_pullback_hot,
    trend_leadership_class_trail, trend_leadership_trail_cash,
    trend_leadership_channel_residence, trend_leadership_channel_same_dates,
)
