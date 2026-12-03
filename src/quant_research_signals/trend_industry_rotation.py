"""Frozen Round 77 close-observed industry and 28-ETF rotation rules."""

import numpy as np
import pandas as pd

from quant_research_signals.model import require
from quant_research_signals.trend_eight_universe import EIGHT_SYMBOLS
from quant_research_signals.trend_spiral import calculate_trend_targets


def _prepared(view, symbols):
    require(tuple(symbols[:8]) == EIGHT_SYMBOLS and len(symbols) == 28,
            'industry universe differs from frozen 28-slot order')
    groups = view['industry_groups']
    require(isinstance(groups, dict) and bool(groups), 'industry tracker groups are missing')
    members = [code for group in groups.values() for code in group['members']]
    require(len(members) == len(set(members)) and set(members) <= set(symbols[8:]) and
            all(group['members'] and group['region_reference'] in EIGHT_SYMBOLS
                for group in groups.values()), 'industry tracker group differs from frozen pool')

    prices = view['prices']
    observed = prices.gt(0) & np.isfinite(prices)
    prices = prices.where(observed)
    mature = observed.rolling(127, min_periods=127).sum().eq(127)
    momentum = {length: np.log(prices / prices.shift(length)).where(mature)
                for length in (20, 63, 126)}
    amount = view['amount']
    positive_amount = amount.gt(0) & np.isfinite(amount)
    turn_ready = positive_amount.rolling(83, min_periods=83).sum().eq(83)
    recent = amount.rolling(20, min_periods=20).mean()
    preceding = amount.shift(20).rolling(63, min_periods=63).mean()
    turnover = np.log(recent / preceding).where(turn_ready)
    prior_ready = observed.shift(1, fill_value=False).rolling(63, min_periods=63).sum().eq(63)
    breakout = observed & prior_ready & prices.gt(prices.shift(1).rolling(63, min_periods=63).max())
    return {'groups': groups, 'symbols': symbols, 'prices': prices, 'mature': mature,
            'momentum': momentum, 'turnover': turnover, 'returns': np.log(prices / prices.shift(1)),
            'breakout': breakout}


def _target(symbols, selected=()):
    target = pd.Series(0., index=symbols)
    if selected:
        target.loc[list(selected)] = 1. / len(selected)
    return target


def _winner(scores):
    """Highest score, with ascending frozen index or ETF code breaking ties."""
    return min(scores, key=lambda key: (-scores[key], key)) if scores else None


def _leader(state, day, pool, *, rank=126):
    mature = state['momentum'][126].loc[day]
    score = state['momentum'][rank].loc[day]
    scores = {code: float(score[code]) for code in pool
              if pd.notna(mature[code]) and mature[code] > 0}
    return _winner(scores)


def _fallback(state, day):
    return _leader(state, day, EIGHT_SYMBOLS)


def _group_scores(state, day, *, amount=False, region=False):
    momentum = state['momentum']
    scores = {}
    for index, group in state['groups'].items():
        reference = group['region_reference']
        if region and pd.isna(momentum[126].at[day, reference]):
            continue
        usable = tuple(code for code in group['members']
                       if pd.notna(momentum[126].at[day, code]) and
                       (not amount or pd.notna(state['turnover'].at[day, code])))
        if not usable:
            continue
        scores[index] = {'members': usable, 'reference': reference,
                         **{length: float(momentum[length].loc[day, list(usable)].mean())
                            for length in (20, 63, 126)}}
        if amount:
            scores[index]['turnover'] = float(state['turnover'].loc[day, list(usable)].mean())
    return scores


def _group_target(state, day, selected, groups):
    if selected is None:
        fallback = _fallback(state, day)
        return _target(state['symbols'], (fallback,) if fallback else ()), {
            'selected_group': None, 'fallback': fallback}
    return _target(state['symbols'], groups[selected]['members']), {
        'selected_group': selected, 'selected_members': groups[selected]['members'], 'fallback': None}


def _breadth(state, day, *, gate):
    groups = _group_scores(state, day)
    eligible = {index: row[126] for index, row in groups.items()
                if row[126] > 0 and row[20] > 0}
    n, b = len(groups), len(eligible)
    selected = _winner(eligible) if eligible and (not gate or n >= 3 and 2 * b > n) else None
    target, facts = _group_target(state, day, selected, groups)
    return target, {**facts, 'mature_groups': n, 'broad_positive_groups': b}


def _regional(state, day, *, control=None):
    groups = _group_scores(state, day, region=True)
    momentum = state['momentum']
    qualified = {index: row[63] - float(momentum[63].at[day, row['reference']])
                 for index, row in groups.items()
                 if row[126] > 0 and row[63] - momentum[63].at[day, row['reference']] > 0
                 and row[20] - momentum[20].at[day, row['reference']] > 0}
    selected = _winner(qualified)
    if control == 'index' and selected is not None:
        code = groups[selected]['reference']
        return _target(state['symbols'], (code,)), {
            'selected_group': selected, 'selected_reference': code, 'fallback': None}
    if control == 'absolute' and selected is not None:
        absolute = {index: row[63] for index, row in groups.items() if row[126] > 0}
        selected = _winner(absolute)
    target, facts = _group_target(state, day, selected, groups)
    return target, {**facts, 'regional_qualified': len(qualified)}


def _turnover(state, day, *, gate):
    groups = _group_scores(state, day, amount=True)
    eligible = {index: row[126] for index, row in groups.items()
                if row[126] > 0 and (gate is None or
                                     gate == 'positive' and row['turnover'] > 0 or
                                     gate == 'reverse' and row['turnover'] <= 0)}
    selected = _winner(eligible)
    target, facts = _group_target(state, day, selected, groups)
    return target, {**facts, 'turnover_qualified': len(eligible)}


def _market_scores(state, day, *, mode):
    groups = _group_scores(state, day, region=True)
    returns = state['returns'].loc[:day].tail(63)
    if len(returns) != 63:
        return {}, groups
    scores = {}
    for index, row in groups.items():
        if row[126] <= 0:
            continue
        region = returns[row['reference']]
        group = returns.loc[:, list(row['members'])].mean(axis=1)
        if not (np.isfinite(region).all() and np.isfinite(group).all()):
            continue
        down, up = region.lt(0), region.gt(0)
        if int(down.sum()) < 10 or int(up.sum()) < 10:
            continue
        if mode == 'down':
            score = float(group.loc[down].mean())
        elif mode == 'up':
            score = float(group.loc[up].mean())
        else:
            centered = region - region.mean()
            variance = float(centered.pow(2).sum())
            if variance <= 0:
                continue
            beta = float((centered * (group - group.mean())).sum() / variance)
            score = float(group.mean() - beta * region.mean())
        if np.isfinite(score) and score > 0:
            scores[index] = score
    return scores, groups


def _downmarket(state, day, *, mode):
    scores, groups = _market_scores(state, day, mode=mode)
    target, facts = _group_target(state, day, _winner(scores), groups)
    return target, {**facts, 'market_qualified': len(scores)}


def _events(state, day, *, mode):
    prices = state['prices']
    position = prices.index.get_loc(day)
    positive = state['momentum'][126].loc[day]
    scores = state['momentum'][20].loc[day]
    eligible, dates = {}, {}
    for code in state['symbols']:
        if pd.isna(positive[code]) or positive[code] <= 0:
            continue
        recent = state['breakout'][code].iloc[max(0, position - 19):position + 1]
        found = [when for when in recent.index[recent] if when <= day]
        if not found:
            continue
        if mode in ('latest', 'immediate'):
            found = found[-1:]
        for when in reversed(found):
            event_position = prices.index.get_loc(when)
            event_close = float(prices.at[when, code])
            after = prices[code].iloc[event_position + 1:position + 1]
            if prices.at[day, code] < event_close:
                continue
            if mode != 'immediate' and (len(after) < 3 or
                                        not after.iloc[:3].ge(event_close).all()):
                continue
            if mode == 'mature' and not after.ge(event_close).all():
                continue
            eligible[code] = float(scores[code])
            dates[code] = when
            break
    return eligible, dates


def _event_policy(state, day, *, mode):
    eligible, dates = _events(state, day, mode='mature' if mode == 'gross' else mode)
    if mode == 'gross':
        selected = _leader(state, day, state['symbols'], rank=20) if eligible else None
    else:
        selected = _winner(eligible)
    return _target(state['symbols'], (selected,) if selected else ()), {
        'eligible_events': len(eligible), 'selected': selected,
        'breakout_date': str(dates[selected].date()) if selected in dates else None}


def _run(values, policy, *, role, policy_config_sha256, source_gate_sha256):
    symbols = tuple(values['prices'].columns)
    state = None

    def rule(view, day):
        nonlocal state
        if state is None:
            state = _prepared(view, symbols)
        return policy(state, day)

    return calculate_trend_targets(values, rule, role=role,
                                   policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256,
                                   max_leg_weight=1.0, symbols=symbols)


def trend_industry_breadth(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _breadth(s, d, gate=True), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_industry_no_breadth(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _breadth(s, d, gate=False), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_industry_regional(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _regional(s, d), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_industry_regional_index(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _regional(s, d, control='index'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_industry_regional_absolute(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _regional(s, d, control='absolute'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_industry_turnover(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _turnover(s, d, gate='positive'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_industry_turn_no_gate(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _turnover(s, d, gate=None), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_industry_turn_reverse(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _turnover(s, d, gate='reverse'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_industry_downmarket(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _downmarket(s, d, mode='down'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_industry_upmarket(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _downmarket(s, d, mode='up'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_industry_region_residual(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _downmarket(s, d, mode='residual'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_industry_mature_event(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _event_policy(s, d, mode='mature'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_industry_latest_event(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _event_policy(s, d, mode='latest'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_industry_immediate_event(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _event_policy(s, d, mode='immediate'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_industry_event_gross_m20(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _run(values, lambda s, d: _event_policy(s, d, mode='gross'), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_industry_passive28(values, *, role='passive28', policy_config_sha256='', source_gate_sha256=''):
    def passive(state, day):
        available = state['prices'].loc[day].gt(0)
        target = pd.Series(0., index=state['symbols'])
        target.loc[available] = 1. / 28.
        return target, {'available_slots': int(available.sum()), 'reserved_slot_weight': 1. / 28.}
    return _run(values, passive, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_industry_leader28(values, *, role='leader28', policy_config_sha256='', source_gate_sha256=''):
    def leader(state, day):
        selected = _leader(state, day, state['symbols'])
        return _target(state['symbols'], (selected,) if selected else ()), {'selected': selected}
    return _run(values, leader, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_industry_leader8(values, *, role='leader8', policy_config_sha256='', source_gate_sha256=''):
    def leader(state, day):
        selected = _fallback(state, day)
        return _target(state['symbols'], (selected,) if selected else ()), {'selected': selected}
    return _run(values, leader, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


INDUSTRY_RULES = (
    trend_industry_breadth, trend_industry_regional, trend_industry_turnover,
    trend_industry_downmarket, trend_industry_mature_event,
    trend_industry_no_breadth, trend_industry_regional_index,
    trend_industry_regional_absolute, trend_industry_turn_no_gate,
    trend_industry_turn_reverse, trend_industry_upmarket,
    trend_industry_region_residual, trend_industry_latest_event,
    trend_industry_immediate_event, trend_industry_event_gross_m20,
    trend_industry_passive28, trend_industry_leader28, trend_industry_leader8,
)
