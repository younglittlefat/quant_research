"""Frozen Round 79 nine-market growth rules; targets only, never executions."""

from fractions import Fraction

import numpy as np
import pandas as pd

from quant_research_signals.model import require
from quant_research_signals.trend_eight_universe import EIGHT_SYMBOLS
from quant_research_signals.trend_global_rotation import GROUPS
from quant_research_signals.trend_spiral import calculate_prepared_trend_targets


GROWTH = '159941.SZ'
GOLD = '518880.SH'
SP500 = '513500.SH'
NINE_SYMBOLS = (*EIGHT_SYMBOLS, GROWTH)


def prepare_growth_state(view):
    prices = view['prices']
    valid = prices.gt(0) & np.isfinite(prices)
    momentum = {}
    for length in (20, 63, 126, 252):
        complete = valid.rolling(length + 1, min_periods=length + 1).sum().eq(length + 1)
        score = np.log(prices / prices.shift(length)).where(complete)
        momentum[length] = score.where(np.isfinite(score))
    return {'prices': prices, 'valid': valid, 'momentum': momentum}


def equal_growth_target(selected):
    target = pd.Series(0., index=NINE_SYMBOLS)
    if selected:
        target.loc[list(selected)] = 1. / len(selected)
    return target


def rank_growth_scores(scores):
    return sorted((code for code in scores.index if pd.notna(scores[code]) and scores[code] > 0),
                  key=lambda code: (-float(scores[code]), code))


def growth_class_target(state, day, groups):
    scores = state['momentum'][252].loc[day]
    winner = None
    winning_score = Fraction()
    for group in groups:
        values = scores.loc[list(group)]
        if values.isna().any():
            continue
        mean = sum((Fraction.from_float(float(value)) for value in values), Fraction()) / len(group)
        if mean > winning_score:
            winner, winning_score = group, mean
    selected = tuple(code for code in winner if scores[code] > 0) if winner else ()
    return equal_growth_target(selected), {'winning_class': tuple(winner) if winner else (),
                              'selected': selected}


def run_growth_policy(values, policy, *, role, policy_config_sha256, source_gate_sha256):
    return calculate_prepared_trend_targets(
        values, prepare_growth_state, policy, symbols=NINE_SYMBOLS, role=role,
        policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def _class_rule(values, groups, **identity):
    return run_growth_policy(values, lambda view, state, day: growth_class_target(state, day, groups), **identity)


def trend_growth_separate_growth(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _class_rule(values, (*GROUPS, (GROWTH,)), role=role,
                       policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_growth_growth_in_equity(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _class_rule(values, ( (*GROUPS[0], GROWTH), *GROUPS[1:]), role=role,
                       policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def _growth_gold_policy(view, state, day, *, equal):
    scores = state['momentum'][252].loc[day, [GROWTH, GOLD]]
    selected = tuple(rank_growth_scores(scores))
    if not equal:
        selected = selected[:1]
    return equal_growth_target(selected), {'eligible': tuple(rank_growth_scores(scores)), 'selected': selected}


def trend_growth_growth_gold(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return run_growth_policy(values, lambda v, s, d: _growth_gold_policy(v, s, d, equal=False), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_growth_pair_equal(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return run_growth_policy(values, lambda v, s, d: _growth_gold_policy(v, s, d, equal=True), role=role,
                policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def _hold(values, code, **identity):
    seen = False

    def policy(view, state, day):
        nonlocal seen
        seen |= bool(state['valid'].at[day, code])
        return equal_growth_target((code,) if seen else ()), {'first_observation_reached': seen}

    return run_growth_policy(values, policy, **identity)


def trend_growth_growth_hold(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _hold(values, GROWTH, role=role, policy_config_sha256=policy_config_sha256,
                 source_gate_sha256=source_gate_sha256)


def trend_growth_gold_hold(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _hold(values, GOLD, role=role, policy_config_sha256=policy_config_sha256,
                 source_gate_sha256=source_gate_sha256)


def _repair(values, *, substitute, **identity):
    def policy(view, state, day):
        parent, _ = growth_class_target(state, day, GROUPS)
        m = state['momentum']
        slow, fast, recent = (m[k].at[day, GROWTH] for k in (252, 63, 20))
        us = m[63].at[day, SP500]
        triggered = (pd.notna(slow) and slow <= 0 and pd.notna(fast) and fast > 0
                     and pd.notna(recent) and recent > 0 and pd.notna(us) and fast > us)
        target = equal_growth_target((substitute,)) if triggered else parent
        return target, {'repair_trigger': bool(triggered), 'selected': substitute if triggered else None}

    return run_growth_policy(values, policy, **identity)


def trend_growth_bear_repair(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _repair(values, substitute=GROWTH, role=role,
                   policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_growth_repair_sp500(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _repair(values, substitute=SP500, role=role,
                   policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def _opening_flags(view):
    flags = view['opening_halts']
    prices = view['prices']
    require(isinstance(flags, pd.DataFrame) and flags.index.equals(prices.index)
            and flags.columns.equals(prices.columns), 'opening halt panel does not align with prices')
    require((flags.isna() | flags.isin([True, False])).all().all(), 'invalid opening halt flag')
    return flags


def _accessible(flags, day, code):
    window = flags.loc[:day, code].tail(20)
    return len(window) == 20 and window.notna().all() and int(window.eq(True).sum()) < 3


def _access(values, *, cash, **identity):
    flags = None

    def policy(view, state, day):
        nonlocal flags
        if flags is None:
            flags = _opening_flags(view)
        ranked = rank_growth_scores(state['momentum'][126].loc[day])
        top = ranked[0] if ranked else None
        triggered = top is not None and not _accessible(flags, day, top)
        selected = (None if cash else next((code for code in ranked if _accessible(flags, day, code)), None)) if triggered else top
        return equal_growth_target((selected,) if selected else ()), {
            'price_leader': top, 'access_trigger': bool(triggered), 'selected': selected}

    return run_growth_policy(values, policy, **identity)


def trend_growth_opening_access(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _access(values, cash=False, role=role, policy_config_sha256=policy_config_sha256,
                   source_gate_sha256=source_gate_sha256)


def trend_growth_access_cash(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _access(values, cash=True, role=role, policy_config_sha256=policy_config_sha256,
                   source_gate_sha256=source_gate_sha256)


def trend_growth_price_leader9(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(view, state, day):
        ranked = rank_growth_scores(state['momentum'][126].loc[day])
        selected = ranked[0] if ranked else None
        return equal_growth_target((selected,) if selected else ()), {'selected': selected}

    return run_growth_policy(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def _nav_panel(view):
    nav = view['published_nav']
    require(isinstance(nav, pd.DataFrame) and isinstance(nav.index, pd.DatetimeIndex)
            and nav.index.name == 'nav_date' and nav.index.is_unique and nav.index.is_monotonic_increasing
            and {'ann_date', 'adj_nav'}.issubset(nav.columns), 'invalid published NAV panel')
    return nav.loc[nav.index.isin(view['prices'].index)]


def _nav_score(nav, state, day, *, market):
    prices = state['prices']
    calendar = prices.index
    current = state['momentum'][126].at[day, GROWTH]
    if pd.isna(current):
        return np.nan, None, None
    visible = nav.loc[(nav.index <= day) & (nav['ann_date'] < day)]
    if visible.empty:
        return np.nan, None, None
    end = visible.index[-1]
    end_pos, day_pos = calendar.get_loc(end), calendar.get_loc(day)
    if day_pos - end_pos > 5 or end_pos < 126:
        return np.nan, end, None
    anchor = calendar[end_pos - 126]
    if anchor not in nav.index or not (nav.at[anchor, 'ann_date'] < day):
        return np.nan, end, anchor
    # Both arms require exactly the same two released NAV endpoints and 127
    # genuinely observed on-market closes in the anchored window.
    start_nav, end_nav = nav.at[anchor, 'adj_nav'], nav.at[end, 'adj_nav']
    if (pd.isna(start_nav) or pd.isna(end_nav) or not np.isfinite(start_nav)
            or not np.isfinite(end_nav) or start_nav <= 0 or end_nav <= 0
            or pd.isna(state['momentum'][126].at[end, GROWTH])):
        return np.nan, end, anchor
    ratio = (prices.at[end, GROWTH] / prices.at[anchor, GROWTH]) if market else (end_nav / start_nav)
    score = np.log(ratio)
    return (float(score) if np.isfinite(score) else np.nan), end, anchor


def _published(values, *, market, **identity):
    nav = None

    def policy(view, state, day):
        nonlocal nav
        if nav is None:
            nav = _nav_panel(view)
        scores = state['momentum'][126].loc[day].copy()
        scores[GROWTH], end, anchor = _nav_score(nav, state, day, market=market)
        ranked = rank_growth_scores(scores)
        selected = ranked[0] if ranked else None
        return equal_growth_target((selected,) if selected else ()), {
            'selected': selected, 'nav_end': str(end.date()) if end is not None else None,
            'nav_anchor': str(anchor.date()) if anchor is not None else None,
            'growth_score': float(scores[GROWTH]) if pd.notna(scores[GROWTH]) else None}

    return run_growth_policy(values, policy, **identity)


def trend_growth_published_nav(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _published(values, market=False, role=role, policy_config_sha256=policy_config_sha256,
                      source_gate_sha256=source_gate_sha256)


def trend_growth_released_market_rank(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _published(values, market=True, role=role, policy_config_sha256=policy_config_sha256,
                      source_gate_sha256=source_gate_sha256)


def trend_growth_passive9(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(view, state, day):
        target = state['valid'].loc[day].astype(float) / len(NINE_SYMBOLS)
        return target, {'visible_slots': int(state['valid'].loc[day].sum())}

    return run_growth_policy(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


GROWTH_RULES = (
    trend_growth_separate_growth, trend_growth_growth_in_equity,
    trend_growth_growth_gold, trend_growth_pair_equal,
    trend_growth_growth_hold, trend_growth_gold_hold,
    trend_growth_bear_repair, trend_growth_repair_sp500,
    trend_growth_opening_access, trend_growth_access_cash,
    trend_growth_price_leader9, trend_growth_published_nav,
    trend_growth_released_market_rank, trend_growth_passive9,
)
