"""Frozen Round 81 targets for the nine-market plus sixteen-industry pool."""

import numpy as np
import pandas as pd

from quant_research_signals.model import require
from quant_research_signals.trend_global_rotation import GROUPS
from quant_research_signals.trend_growth import (
    GROWTH, NINE_SYMBOLS, growth_class_target, prepare_growth_state,
)
from quant_research_signals.trend_industry_rotation import equal_target, highest_score
from quant_research_signals.trend_spiral import calculate_prepared_trend_targets


CHIP = '512480.SH'
CSI300 = '510300.SH'
INDUSTRY_GROUPS = {
    '000932.SH': ('159928.SZ', '512600.SH'),
    '000933.SH': ('159929.SZ',),
    '000819.SH': ('512400.SH',),
    '399975.SZ': ('512000.SH', '512880.SH'),
    '399989.SZ': ('512170.SH',),
    '399967.SZ': ('512560.SH', '512660.SH', '512680.SH', '512810.SH'),
    '399986.SZ': ('512700.SH', '512800.SH'),
    '399971.SZ': ('512980.SH',),
    '931775.CSI': ('512200.SH',),
    'H30184.CSI': (CHIP,),
}
INDUSTRY_SYMBOLS = tuple(sorted(code for members in INDUSTRY_GROUPS.values() for code in members))
SYMBOLS = (*NINE_SYMBOLS, *INDUSTRY_SYMBOLS)


def _prepare(view):
    prices = view['prices']
    require(tuple(prices.columns) == SYMBOLS, 'mature industry pool differs from frozen 25-slot order')
    groups = view['industry_groups']
    require(isinstance(groups, dict) and set(groups) == set(INDUSTRY_GROUPS)
            and all(isinstance(groups[key], (list, tuple)) and
                    len(groups[key]) == len(INDUSTRY_GROUPS[key]) and
                    set(groups[key]) == set(INDUSTRY_GROUPS[key]) for key in INDUSTRY_GROUPS),
            'industry index members differ from frozen source')
    state = prepare_growth_state(view)
    state['groups'] = {key: INDUSTRY_GROUPS[key] for key in sorted(groups)}
    state['amount'] = view['amount']
    state['returns'] = np.log(state['prices'] / state['prices'].shift(1))
    return state


def _zeros():
    return equal_target(SYMBOLS)


def _single(code):
    return equal_target(SYMBOLS, (code,))


def _group_target(members, selected):
    target = _zeros()
    if selected:
        each_group = 1. / len(selected)
        for key in selected:
            chosen = members[key]
            target.loc[list(chosen)] += each_group / len(chosen)
    return target


def sector_parent_target(state, day, symbols):
    nine, facts = growth_class_target(state, day, GROUPS)
    target = equal_target(symbols)
    target.loc[list(NINE_SYMBOLS)] = nine.to_numpy()
    return target, facts


def finish_sector_target(state, day, candidate, facts, *, symbols, parent=None):
    if parent is None:
        parent = sector_parent_target(state, day, symbols)
    fallback, parent_facts = parent
    target = candidate if candidate is not None else fallback
    return target, {**facts, 'parent_winning_class': parent_facts['winning_class'],
                    'parent_selected': parent_facts['selected']}


def _parent(state, day):
    return sector_parent_target(state, day, SYMBOLS)


def _finish(state, day, candidate, *, facts, parent=None):
    return finish_sector_target(state, day, candidate, facts, symbols=SYMBOLS, parent=parent)


def _lowest(scores):
    return min(scores, key=lambda key: (scores[key], key)) if scores else None


def _score(state, day, length, code):
    value = state['momentum'][length].at[day, code]
    return float(value) if pd.notna(value) and np.isfinite(value) else None


def _chip_price(state, day):
    slow, fast = _score(state, day, 126, CHIP), _score(state, day, 20, CHIP)
    return slow is not None and slow > 0 and fast is not None and fast > 0


def _chip_relay(state, day):
    if not _chip_price(state, day):
        return False
    pos = state['prices'].index.get_loc(day)
    if pos < 20:
        return False
    earlier = state['prices'].index[pos - 20]
    nasdaq, china = _score(state, earlier, 63, GROWTH), _score(state, earlier, 63, CSI300)
    return nasdaq is not None and china is not None and nasdaq > 0 and nasdaq > china


def _breadth(state, day):
    pos = state['prices'].index.get_loc(day)
    if pos < 20:
        return {}, {}, False
    earlier = state['prices'].index[pos - 20]
    rows = {}
    for key, group in state['groups'].items():
        members = tuple(code for code in group
                        if _score(state, day, 126, code) is not None
                        and _score(state, earlier, 20, code) is not None)
        if not members:
            continue
        rows[key] = {'members': members,
                     'current': float(state['momentum'][20].loc[day, list(members)].mean()),
                     'previous': float(state['momentum'][20].loc[earlier, list(members)].mean()),
                     'slow': float(state['momentum'][126].loc[day, list(members)].mean())}
    now = sum(row['current'] > 0 for row in rows.values())
    before = sum(row['previous'] > 0 for row in rows.values())
    joiners = {key: row for key, row in rows.items()
               if row['previous'] <= 0 and row['current'] > 0 and row['slow'] > 0}
    return rows, joiners, now > before and bool(joiners)


def _early(state, day):
    parent = _parent(state, day)
    winning_class = parent[1]['winning_class']
    if not winning_class or winning_class == GROUPS[0]:
        return parent, {}, False
    rows = {}
    for key, group in state['groups'].items():
        members = tuple(code for code in group if _score(state, day, 126, code) is not None)
        if not members:
            continue
        slow = float(state['momentum'][126].loc[day, list(members)].mean())
        fast = float(state['momentum'][20].loc[day, list(members)].mean())
        if slow > 0 and fast > 0:
            rows[key] = {'members': members, 'fast': fast}
    return parent, rows, bool(rows)


def _directional(state, day):
    pos = state['prices'].index.get_loc(day)
    if pos < 126:
        return {}
    rows = {}
    for key, group in state['groups'].items():
        members = []
        flows = []
        unweighted = []
        for code in group:
            slow = _score(state, day, 126, code)
            if slow is None:
                continue
            amounts = state['amount'][code].iloc[pos - 62:pos + 1]
            daily = state['returns'][code].iloc[pos - 62:pos + 1]
            if (len(amounts) != 63 or not (amounts.gt(0) & np.isfinite(amounts)).all()
                    or not np.isfinite(daily).all()):
                continue
            signs = np.sign(daily.to_numpy())
            members.append(code)
            flows.append(float(np.dot(amounts.to_numpy(), signs) / amounts.sum()))
            unweighted.append(float(signs.mean()))
        if members:
            rows[key] = {'members': tuple(members),
                         'slow': float(state['momentum'][126].loc[day, members].mean()),
                         'flow': float(np.mean(flows)),
                         'unweighted': float(np.mean(unweighted))}
    return rows


def _segments(state, day):
    pos = state['prices'].index.get_loc(day)
    if pos < 126:
        return {}
    rows = {}
    for key, group in state['groups'].items():
        members = tuple(code for code in group if _score(state, day, 126, code) is not None)
        if not members:
            continue
        slow = float(state['momentum'][126].loc[day, list(members)].mean())
        recent = float(state['momentum'][20].loc[day, list(members)].mean())
        if slow <= 0 or recent <= 0:
            continue
        prices = state['prices'].loc[:, list(members)].iloc[pos - 120:pos + 1].to_numpy()
        segments = np.array([
            float(np.log(prices[120 - 20 * j] / prices[120 - 20 * (j + 1)]).mean())
            for j in range(6)
        ])
        positive = np.maximum(segments, 0.)
        total = float(positive.sum())
        if total > 0 and np.isfinite(total):
            rows[key] = {'members': members, 'slow': slow,
                         'concentration': float(positive.max() / total)}
    return rows


def _run(values, policy, *, role, policy_config_sha256, source_gate_sha256):
    return calculate_prepared_trend_targets(
        values, _prepare, lambda view, state, day: policy(state, day),
        symbols=SYMBOLS, role=role, policy_config_sha256=policy_config_sha256,
        source_gate_sha256=source_gate_sha256)


def trend_mature_chip_relay(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        triggered = _chip_relay(state, day)
        return _finish(state, day, _single(CHIP) if triggered else None,
                       facts={'trigger': triggered, 'selected': CHIP if triggered else None})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_mature_relay_nasdaq(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        triggered = _chip_relay(state, day)
        return _finish(state, day, _single(GROWTH) if triggered else None,
                       facts={'trigger': triggered, 'selected': GROWTH if triggered else None})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_mature_chip_price(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        triggered = _chip_price(state, day)
        return _finish(state, day, _single(CHIP) if triggered else None,
                       facts={'trigger': triggered, 'selected': CHIP if triggered else None})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_mature_breadth_joiners(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        rows, joiners, triggered = _breadth(state, day)
        chosen = tuple(sorted(joiners))
        target = _group_target({key: row['members'] for key, row in rows.items()}, chosen) if triggered else None
        return _finish(state, day, target, facts={'trigger': triggered, 'joined_groups': chosen})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_mature_diffusion_leader(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        rows, _, triggered = _breadth(state, day)
        eligible = {key: row['slow'] for key, row in rows.items()
                    if row['current'] > 0 and row['slow'] > 0}
        chosen = highest_score(eligible) if triggered else None
        target = _group_target({key: row['members'] for key, row in rows.items()}, (chosen,)) if chosen else None
        return _finish(state, day, target, facts={'trigger': triggered, 'selected_group': chosen})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_mature_sector_before_equity(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        parent, rows, triggered = _early(state, day)
        chosen = highest_score({key: row['fast'] for key, row in rows.items()}) if triggered else None
        target = _group_target({key: row['members'] for key, row in rows.items()}, (chosen,)) if chosen else None
        return _finish(state, day, target, parent=parent,
                       facts={'trigger': triggered, 'selected_group': chosen})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_mature_early_csi300(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        parent, _, triggered = _early(state, day)
        return _finish(state, day, _single(CSI300) if triggered else None, parent=parent,
                       facts={'trigger': triggered, 'selected': CSI300 if triggered else None})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_mature_early_basket(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        parent, rows, triggered = _early(state, day)
        chosen = tuple(sorted(rows))
        target = _group_target({key: row['members'] for key, row in rows.items()}, chosen) if triggered else None
        return _finish(state, day, target, parent=parent,
                       facts={'trigger': triggered, 'selected_groups': chosen if triggered else ()})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_mature_directional_turnover(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        rows = _directional(state, day)
        chosen = highest_score({key: row['flow'] for key, row in rows.items()
                          if row['slow'] > 0 and row['flow'] > 0})
        target = _group_target({key: row['members'] for key, row in rows.items()}, (chosen,)) if chosen else None
        return _finish(state, day, target, facts={'trigger': chosen is not None,
                                                  'selected_group': chosen})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_mature_flow_price(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        rows = _directional(state, day)
        trigger = any(row['slow'] > 0 and row['flow'] > 0 for row in rows.values())
        chosen = highest_score({key: row['slow'] for key, row in rows.items()
                          if row['slow'] > 0}) if trigger else None
        target = _group_target({key: row['members'] for key, row in rows.items()}, (chosen,)) if chosen else None
        return _finish(state, day, target, facts={'trigger': trigger, 'selected_group': chosen})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_mature_unweighted_direction(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        rows = _directional(state, day)
        chosen = highest_score({key: row['unweighted'] for key, row in rows.items()
                          if row['slow'] > 0 and row['unweighted'] > 0})
        target = _group_target({key: row['members'] for key, row in rows.items()}, (chosen,)) if chosen else None
        return _finish(state, day, target, facts={'trigger': chosen is not None,
                                                  'selected_group': chosen})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_mature_stable_segments(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        rows = _segments(state, day)
        chosen = _lowest({key: row['concentration'] for key, row in rows.items()})
        target = _group_target({key: row['members'] for key, row in rows.items()}, (chosen,)) if chosen else None
        return _finish(state, day, target, facts={'trigger': chosen is not None,
                                                  'selected_group': chosen})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_mature_seg_price(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        rows = _segments(state, day)
        chosen = highest_score({key: row['slow'] for key, row in rows.items()})
        target = _group_target({key: row['members'] for key, row in rows.items()}, (chosen,)) if chosen else None
        return _finish(state, day, target, facts={'trigger': chosen is not None,
                                                  'selected_group': chosen})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_mature_seg_lump(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        rows = _segments(state, day)
        chosen = highest_score({key: row['concentration'] for key, row in rows.items()})
        target = _group_target({key: row['members'] for key, row in rows.items()}, (chosen,)) if chosen else None
        return _finish(state, day, target, facts={'trigger': chosen is not None,
                                                  'selected_group': chosen})
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_mature_passive25(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        visible = state['valid'].loc[day]
        return visible.astype(float) / len(SYMBOLS), {'visible_slots': int(visible.sum())}
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


def trend_mature_industry10(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(state, day):
        visible = state['valid'].loc[day]
        target = _zeros()
        for group in state['groups'].values():
            members = [code for code in group if visible[code]]
            if members:
                target.loc[members] = 1. / (len(state['groups']) * len(members))
        return target, {'visible_groups': sum(any(visible[code] for code in group)
                                              for group in state['groups'].values())}
    return _run(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                source_gate_sha256=source_gate_sha256)


MATURE_RULES = (
    trend_mature_chip_relay, trend_mature_relay_nasdaq, trend_mature_chip_price,
    trend_mature_breadth_joiners, trend_mature_diffusion_leader,
    trend_mature_sector_before_equity, trend_mature_early_csi300, trend_mature_early_basket,
    trend_mature_directional_turnover, trend_mature_flow_price,
    trend_mature_unweighted_direction, trend_mature_stable_segments,
    trend_mature_seg_price, trend_mature_seg_lump,
    trend_mature_passive25, trend_mature_industry10,
)
