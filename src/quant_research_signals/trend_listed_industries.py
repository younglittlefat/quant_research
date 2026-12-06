"""Frozen Round 82, nine markets and twenty pre-2020 listed industry ETFs."""

import numpy as np
import pandas as pd

from quant_research_signals.model import require
from quant_research_signals.trend_growth import NINE_SYMBOLS, prepare_growth_state
from quant_research_signals.trend_macro_offense import rank_commodities
from quant_research_signals.trend_industry_rotation import equal_target, highest_score
from quant_research_signals.trend_mature_industries import (
    INDUSTRY_GROUPS as MATURE_GROUPS, SYMBOLS as MATURE_SYMBOLS,
    sector_parent_target, finish_sector_target,
)
from quant_research_signals.trend_spiral import calculate_prepared_trend_targets


CSI300 = '510300.SH'
CHIP = '512480.SH'
METAL = '512400.SH'
FUTURE_METAL = '159980.SZ'
FUTURE_CHEMICAL = '159981.SZ'
DOWNSTREAM = ('930713.CSI', '931079.CSI', '931160.CSI')
INDUSTRY_GROUPS = {
    **MATURE_GROUPS,
    '930713.CSI': ('512930.SH', '515070.SH'),
    '931079.CSI': ('515050.SH',),
    '931160.CSI': ('515880.SH',),
}
ADDED_SYMBOLS = ('512930.SH', '515050.SH', '515070.SH', '515880.SH')
INDUSTRY_SYMBOLS = (*MATURE_SYMBOLS[9:], *ADDED_SYMBOLS)
SYMBOLS = (*MATURE_SYMBOLS, *ADDED_SYMBOLS)


def _prepare(view):
    require(tuple(view['prices'].columns) == SYMBOLS, 'listed industry pool differs from frozen 29-slot order')
    groups = view['industry_groups']
    require(isinstance(groups, dict) and set(groups) == set(INDUSTRY_GROUPS)
            and all(isinstance(groups[key], (tuple, list)) and
                    len(groups[key]) == len(INDUSTRY_GROUPS[key]) and
                    set(groups[key]) == set(INDUSTRY_GROUPS[key]) for key in INDUSTRY_GROUPS),
            'listed industry index members differ from frozen source')
    state = prepare_growth_state(view)
    state['groups'] = {key: INDUSTRY_GROUPS[key] for key in sorted(INDUSTRY_GROUPS)}
    state['returns'] = np.log(state['prices'] / state['prices'].shift(1))
    return state


def _zeros():
    return equal_target(SYMBOLS)


def _single(code):
    return equal_target(SYMBOLS, (code,))


def _basket(rows, selected):
    target = _zeros()
    if selected:
        for key in selected:
            members = rows[key]['members']
            target.loc[list(members)] += 1. / (len(selected) * len(members))
    return target


def _parent(state, day):
    return sector_parent_target(state, day, SYMBOLS)


def _finish(state, day, candidate, facts, *, parent=None):
    return finish_sector_target(state, day, candidate, facts, symbols=SYMBOLS, parent=parent)


def _score(state, day, length, code):
    value = state['momentum'][length].at[day, code]
    return float(value) if pd.notna(value) and np.isfinite(value) else None


def _rows(state, day, length):
    rows = {}
    for key, group in state['groups'].items():
        members = tuple(code for code in group if _score(state, day, length, code) is not None)
        if members:
            rows[key] = {'members': members}
    return rows


def _mean(state, day, length, members):
    return float(state['momentum'][length].loc[day, list(members)].mean())


def _prior_strength(state, day):
    pos = state['prices'].index.get_loc(day)
    if pos < 146:
        return {}, {}
    earlier = state['prices'].index[pos - 20]
    units = {code: (code,) for code in NINE_SYMBOLS}
    units.update(state['groups'])
    rows = {}
    for key, group in units.items():
        members = tuple(code for code in group if _score(state, earlier, 126, code) is not None
                        and _score(state, day, 20, code) is not None)
        if members:
            old = _mean(state, earlier, 126, members)
            recent = _mean(state, day, 20, members)
            rows[key] = {'members': members, 'old': old, 'recent': recent,
                         'current': _mean(state, day, 126, members)}
    return rows, {key: row for key, row in rows.items() if row['old'] > 0 and row['recent'] > 0}


def _residual(state, day):
    pos = state['prices'].index.get_loc(day)
    if pos < 126 or _score(state, day, 126, CSI300) is None:
        return {}
    market = state['returns'][CSI300].iloc[pos - 82:pos - 19].to_numpy()
    centered = market - market.mean()
    variance = float(np.dot(centered, centered))
    if len(market) != 63 or not np.isfinite(market).all() or variance <= 0:
        return {}
    market_recent = _score(state, day, 20, CSI300)
    rows = {}
    for key, row in _rows(state, day, 126).items():
        members = row['members']
        daily = state['returns'].loc[:, list(members)].iloc[pos - 82:pos - 19].mean(axis=1).to_numpy()
        if len(daily) != 63 or not np.isfinite(daily).all():
            continue
        beta = float(np.dot(centered, daily - daily.mean()) / variance)
        slow = _mean(state, day, 126, members)
        recent = _mean(state, day, 20, members)
        if slow > 0 and np.isfinite(beta):
            rows[key] = {**row, 'raw': recent, 'unit': recent - market_recent,
                         'residual': recent - beta * market_recent, 'beta': beta}
    return rows


def _downstream(state, day):
    rows = {}
    for key in DOWNSTREAM:
        group = state['groups'][key]
        members = tuple(code for code in group if _score(state, day, 126, code) is not None)
        if members and _mean(state, day, 126, members) > 0:
            recent = _mean(state, day, 20, members)
            if recent > 0:
                rows[key] = {'members': members, 'recent': recent}
    return rows


def _relay(state, day):
    rows = _downstream(state, day)
    pos = state['prices'].index.get_loc(day)
    upstream = False
    if pos >= 20 and _score(state, day, 126, CHIP) is not None:
        earlier = state['prices'].index[pos - 20]
        slow = _score(state, earlier, 63, CHIP)
        upstream = slow is not None and slow > 0
    return rows, upstream and len(rows) >= 2


def _consolidation(state, day):
    pos = state['prices'].index.get_loc(day)
    if pos < 252:
        return False
    long = _score(state, day, 126, CSI300)
    recent = _score(state, day, 20, CSI300)
    if _score(state, day, 252, CSI300) is None or long is None or recent is None:
        return False
    prior = state['prices'][CSI300].iloc[pos - 63:pos]
    now = state['prices'].at[day, CSI300]
    return long > 0 and recent <= 0 and float(prior.min()) <= now <= float(prior.max())


def _highs(state, day):
    if not _consolidation(state, day):
        return {}, {}
    pos = state['prices'].index.get_loc(day)
    market_log = np.log(state['prices'][CSI300].iloc[pos - 252:pos + 1].to_numpy())
    relative, absolute = {}, {}
    for key, row in _rows(state, day, 252).items():
        members = row['members']
        if _mean(state, day, 126, members) <= 0:
            continue
        logs = np.log(state['prices'].loc[:, list(members)].iloc[pos - 252:pos + 1].to_numpy()).mean(axis=1)
        rel, own = logs - market_log, logs
        if rel[-1] > rel[:-1].max():
            relative[key] = {**row, 'margin': float(rel[-1] - rel[:-1].max())}
        if own[-1] > own[:-1].max():
            absolute[key] = {**row, 'margin': float(own[-1] - own[:-1].max())}
    return relative, absolute


def _cyclical(state, day):
    ranked = rank_commodities(state, day)
    winner = ranked[0] if ranked else None
    parent = (_single(winner), {'winning_class': (), 'selected': (winner,)}) if winner else _parent(state, day)
    return winner, parent


def calculate_listed_targets(values, policy, *, role, policy_config_sha256, source_gate_sha256):
    """Calculate targets on the original 29-carrier formation clock."""
    return calculate_prepared_trend_targets(
        values, _prepare, lambda view, state, day: policy(state, day),
        symbols=SYMBOLS, role=role, policy_config_sha256=policy_config_sha256,
        source_gate_sha256=source_gate_sha256)


def _run(values, policy, *, role, policy_config_sha256, source_gate_sha256):
    return calculate_listed_targets(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                                    source_gate_sha256=source_gate_sha256)


def trend_listed_prior_strength(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        _, eligible = _prior_strength(state, day)
        chosen = highest_score({key: row['old'] for key, row in eligible.items()})
        return _finish(state, day, _basket(eligible, (chosen,)) if chosen else None,
                       {'trigger': chosen is not None, 'selected_unit': chosen})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_listed_present_strength(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        rows, eligible = _prior_strength(state, day)
        triggered = bool(eligible)
        current = {key: row for key, row in rows.items() if row['recent'] > 0}
        chosen = highest_score({key: row['current'] for key, row in current.items()}) if triggered else None
        return _finish(state, day, _basket(current, (chosen,)) if chosen else None,
                       {'trigger': triggered, 'selected_unit': chosen})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_listed_skip_unconfirmed(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        rows, _ = _prior_strength(state, day)
        old = {key: row for key, row in rows.items() if row['old'] > 0}
        chosen = highest_score({key: row['old'] for key, row in old.items()})
        return _finish(state, day, _basket(old, (chosen,)) if chosen else None,
                       {'trigger': chosen is not None, 'selected_unit': chosen})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_listed_residual_leader(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        rows = _residual(state, day)
        chosen = highest_score({key: row['residual'] for key, row in rows.items() if row['residual'] > 0})
        return _finish(state, day, _basket(rows, (chosen,)) if chosen else None,
                       {'trigger': chosen is not None, 'selected_group': chosen})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_listed_raw_recent(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        rows = _residual(state, day)
        triggered = any(row['residual'] > 0 for row in rows.values())
        chosen = highest_score({key: row['raw'] for key, row in rows.items()}) if triggered else None
        return _finish(state, day, _basket(rows, (chosen,)) if chosen else None,
                       {'trigger': triggered, 'selected_group': chosen})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_listed_unit_beta(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        rows = _residual(state, day)
        triggered = any(row['residual'] > 0 for row in rows.values())
        chosen = highest_score({key: row['unit'] for key, row in rows.items()}) if triggered else None
        return _finish(state, day, _basket(rows, (chosen,)) if chosen else None,
                       {'trigger': triggered, 'selected_group': chosen})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_listed_downstream_relay(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        rows, triggered = _relay(state, day)
        chosen = tuple(sorted(rows)) if triggered else ()
        return _finish(state, day, _basket(rows, chosen) if triggered else None,
                       {'trigger': triggered, 'selected_groups': chosen})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_listed_relay_upstream(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        _, triggered = _relay(state, day)
        return _finish(state, day, _single(CHIP) if triggered else None,
                       {'trigger': triggered, 'selected': CHIP if triggered else None})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_listed_relay_one(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        rows, triggered = _relay(state, day)
        chosen = highest_score({key: row['recent'] for key, row in rows.items()}) if triggered else None
        return _finish(state, day, _basket(rows, (chosen,)) if chosen else None,
                       {'trigger': triggered, 'selected_group': chosen})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_listed_relay_independent(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        rows = _downstream(state, day)
        triggered = len(rows) >= 2
        chosen = tuple(sorted(rows)) if triggered else ()
        return _finish(state, day, _basket(rows, chosen) if triggered else None,
                       {'trigger': triggered, 'selected_groups': chosen})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_listed_relative_new_high(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        rows, _ = _highs(state, day)
        chosen = highest_score({key: row['margin'] for key, row in rows.items()})
        return _finish(state, day, _basket(rows, (chosen,)) if chosen else None,
                       {'trigger': chosen is not None, 'selected_group': chosen})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_listed_break_leader(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        rows, _ = _highs(state, day)
        eligible = _rows(state, day, 252)
        eligible = {key: row for key, row in eligible.items() if _mean(state, day, 126, row['members']) > 0}
        triggered = bool(rows)
        chosen = highest_score({key: _mean(state, day, 126, row['members']) for key, row in eligible.items()}) if triggered else None
        return _finish(state, day, _basket(eligible, (chosen,)) if chosen else None,
                       {'trigger': triggered, 'selected_group': chosen})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_listed_break_market(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        rows, _ = _highs(state, day)
        triggered = bool(rows)
        return _finish(state, day, _single(CSI300) if triggered else None,
                       {'trigger': triggered, 'selected': CSI300 if triggered else None})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_listed_absolute_high(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        _, rows = _highs(state, day)
        chosen = highest_score({key: row['margin'] for key, row in rows.items()})
        return _finish(state, day, _basket(rows, (chosen,)) if chosen else None,
                       {'trigger': chosen is not None, 'selected_group': chosen})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def metal_equity_decision(state, day):
    """The frozen TS82-05 target and gate, shared by funded successors."""
    winner, parent = _cyclical(state, day)
    slow = _score(state, day, 126, METAL)
    fast = _score(state, day, 20, METAL)
    future = _score(state, day, 126, FUTURE_METAL)
    triggered = winner == FUTURE_METAL and slow is not None and slow > future and fast is not None and fast > 0
    target, facts = _finish(state, day, _single(METAL) if triggered else None,
                            {'trigger': triggered, 'commodity_parent': winner}, parent=parent)
    return target, facts, winner, parent, triggered


def trend_listed_metal_equity(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        target, facts, _, _, _ = metal_equity_decision(state, day)
        return target, facts
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_listed_cyclical_parent(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        winner, parent = _cyclical(state, day)
        return _finish(state, day, None, {'trigger': winner is not None, 'commodity_parent': winner}, parent=parent)
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_listed_metal_unconfirmed(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        winner, parent = _cyclical(state, day)
        triggered = winner == FUTURE_METAL and _score(state, day, 126, METAL) is not None
        return _finish(state, day, _single(METAL) if triggered else None,
                       {'trigger': triggered, 'commodity_parent': winner}, parent=parent)
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_listed_passive29(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        visible = state['valid'].loc[day]
        return visible.astype(float) / len(SYMBOLS), {'visible_slots': int(visible.sum())}
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_listed_industry13(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        target = _zeros()
        visible = state['valid'].loc[day]
        count = 0
        for group in state['groups'].values():
            members = [code for code in group if visible[code]]
            if members:
                count += 1
                target.loc[members] = 1. / (len(state['groups']) * len(members))
        return target, {'visible_groups': count}
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


LISTED_RULES = (
    trend_listed_prior_strength, trend_listed_present_strength, trend_listed_skip_unconfirmed,
    trend_listed_residual_leader, trend_listed_raw_recent, trend_listed_unit_beta,
    trend_listed_downstream_relay, trend_listed_relay_upstream, trend_listed_relay_one,
    trend_listed_relay_independent, trend_listed_relative_new_high, trend_listed_break_leader,
    trend_listed_break_market, trend_listed_absolute_high, trend_listed_metal_equity,
    trend_listed_cyclical_parent, trend_listed_metal_unconfirmed,
    trend_listed_passive29, trend_listed_industry13,
)
