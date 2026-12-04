"""Round 76 close-observed, eight-ETF offensive formation rules."""

from fractions import Fraction

import numpy as np
import pandas as pd

from quant_research_signals.trend_eight_universe import EIGHT_SYMBOLS, calculate_eight
from quant_research_signals.trend_global_rotation import GROUPS, observed_momentum


EQUITIES = GROUPS[0]


def _target(selected=()):
    result = pd.Series(0., index=EIGHT_SYMBOLS)
    if selected:
        result.loc[list(selected)] = 1. / len(selected)
    return result


def _class_scores(view, day):
    history = view['prices'].loc[:day].tail(253)
    if len(history) != 253:
        return []
    scores = []
    for group in GROUPS:
        prices = history.loc[:, list(group)]
        if not (np.isfinite(prices).all().all() and prices.gt(0).all().all()):
            continue
        legs = {}
        for length in (252, 63, 20):
            ratio = prices.iloc[-1] / prices.iloc[-length - 1]
            legs[length] = pd.Series(np.log(ratio), index=group)
        means = {length: sum((Fraction.from_float(float(value)) for value in legs[length]),
                             Fraction()) / len(group) for length in legs}
        if means[252] > 0:
            scores.append((group, means, tuple(code for code in group if legs[252][code] > 0)))
    return scores


def trend_offensive_class_handoff(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    incumbent = None

    def rule(view, day):
        nonlocal incumbent
        classes = _class_scores(view, day)
        old = incumbent
        by_group = {group: (scores, positive) for group, scores, positive in classes}
        if not classes:
            incumbent = None
        elif old not in by_group:
            incumbent = max(classes, key=lambda item: item[1][252])[0]
        else:
            challenger = max(classes, key=lambda item: item[1][63])
            candidate_group, candidate_score, _ = challenger
            old_score = by_group[old][0]
            if (candidate_group != old and candidate_score[63] > 0
                    and candidate_score[63] > old_score[63]
                    and candidate_score[20] > old_score[20]):
                incumbent = candidate_group
        selected = by_group[incumbent][1] if incumbent is not None else ()
        return _target(selected), {'eligible_classes': len(classes), 'previous_class': old,
                                   'selected_class': incumbent, 'selected': selected}

    return calculate_eight(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                           source_gate_sha256=source_gate_sha256)


def _pair(view, day):
    momentum = observed_momentum(view['prices'], day, 126)
    downside = np.sqrt(view['returns'].loc[:day].tail(63).clip(upper=0.).pow(2).mean(skipna=False))
    eligible = momentum.gt(0.) & downside.gt(0.) & np.isfinite(downside)
    scores = (momentum / downside.where(eligible)).where(eligible)
    ranked = scores.where(np.isfinite(scores)).dropna().sort_values(ascending=False, kind='stable')
    group_of = {code: number for number, group in enumerate(GROUPS) for code in group}
    selected, used = [], set()
    for code in ranked.index:
        if group_of[code] not in used:
            selected.append(code)
            used.add(group_of[code])
            if len(selected) == 2:
                break
    return selected, scores


def _pair_policy(values, first_always, **identity):
    def rule(view, day):
        selected, scores = _pair(view, day)
        concentrated = len(selected) == 2 and (first_always or
                       scores[selected[0]] >= 1.5 * scores[selected[1]])
        funded = selected[:1] if concentrated else selected
        return _target(funded), {'selected': tuple(selected), 'concentrated': bool(concentrated),
                                 'eligible': int(scores.notna().sum())}
    return calculate_eight(values, rule, **identity)


def trend_offensive_pair_dominance(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _pair_policy(values, False, role=role, policy_config_sha256=policy_config_sha256,
                        source_gate_sha256=source_gate_sha256)


def trend_offensive_pair_first(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _pair_policy(values, True, role=role, policy_config_sha256=policy_config_sha256,
                        source_gate_sha256=source_gate_sha256)


def _breakout_pool(view, day, confirmed):
    prices = view['prices'].loc[:day]
    positive126 = observed_momentum(prices, day, 126).gt(0.)
    recent_returns = view['returns'].loc[:day].tail(63)
    ready = positive126 & recent_returns.notna().all() & np.isfinite(recent_returns).all()
    momentum20 = observed_momentum(prices, day, 20)
    eligible, breakout_dates = [], {}
    for code in EIGHT_SYMBOLS:
        if not (ready[code] and np.isfinite(momentum20[code])):
            continue
        series = prices[code]
        latest = None
        for when in series.index[-20:]:
            prefix = series.loc[:when].tail(64)
            if (len(prefix) == 64 and np.isfinite(prefix).all() and prefix.gt(0).all()
                    and prefix.iloc[-1] > prefix.iloc[:-1].max()):
                latest = when
        if latest is None:
            continue
        breakout = float(series.loc[latest])
        after = series.loc[latest:day].iloc[1:]
        if not (np.isfinite(series.loc[day]) and series.loc[day] >= breakout):
            continue
        if confirmed and not (len(after) >= 3 and np.isfinite(after.iloc[:3]).all()
                              and after.iloc[:3].ge(breakout).all()):
            continue
        eligible.append(code)
        breakout_dates[code] = latest
    return eligible, momentum20, breakout_dates


def _breakout_policy(values, confirmed, **identity):
    def rule(view, day):
        eligible, score, dates = _breakout_pool(view, day, confirmed)
        selected = max(eligible, key=lambda code: score[code]) if eligible else None
        return _target((selected,) if selected else ()), {
            'eligible': len(eligible), 'selected': selected,
            'breakout_date': str(dates[selected].date()) if selected else None}
    return calculate_eight(values, rule, **identity)


def trend_offensive_confirmed_breakout(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _breakout_policy(values, True, role=role, policy_config_sha256=policy_config_sha256,
                            source_gate_sha256=source_gate_sha256)


def trend_offensive_immediate_breakout(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _breakout_policy(values, False, role=role, policy_config_sha256=policy_config_sha256,
                            source_gate_sha256=source_gate_sha256)


def _session_scores(view, day):
    prices = view['prices'].loc[:day].tail(127)
    shown = view['observed_close'].loc[:day].tail(63)
    opened = view['observed_open'].loc[:day].tail(63)
    raw = view['raw_close'].loc[:day].tail(63)
    factor = view['observed_adj_factor'].loc[:day].tail(63)
    empty = pd.Series(np.nan, index=EIGHT_SYMBOLS)
    if len(prices) != 127 or len(opened) != 63:
        return empty, empty.copy(), empty.copy()
    mature = np.isfinite(prices).all() & prices.gt(0).all()
    mature &= prices.iloc[-1].div(prices.iloc[0]).gt(1.)
    valid = (mature & np.isfinite(opened).all() & opened.gt(0).all()
             & np.isfinite(shown).all() & shown.gt(0).all()
             & shown.eq(raw).all())
    valid &= np.isfinite(factor).all() & factor.gt(0).all()
    valid &= (shown * factor).eq(prices.iloc[-63:]).all()
    previous_close = view['observed_close'].shift(1).loc[opened.index]
    previous_factor = view['observed_adj_factor'].shift(1).loc[opened.index]
    valid &= (np.isfinite(previous_close).all() & previous_close.gt(0).all()
              & np.isfinite(previous_factor).all() & previous_factor.gt(0).all())
    previous = previous_close * previous_factor
    valid &= previous.eq(view['prices'].shift(1).loc[opened.index]).all()
    with np.errstate(divide='ignore', invalid='ignore'):
        intraday = np.log(shown / opened).sum(skipna=False)
        total = np.log(prices.iloc[-63:].to_numpy() / previous.to_numpy()).sum(axis=0)
        overnight = np.log(opened * factor / previous).sum(skipna=False)
    return (intraday.where(valid & np.isfinite(intraday)),
            pd.Series(total, index=EIGHT_SYMBOLS).where(valid & np.isfinite(total)),
            overnight.where(valid & np.isfinite(overnight)))


def _session_policy(values, component, **identity):
    def rule(view, day):
        scores = _session_scores(view, day)
        available = scores[component].dropna()
        selected = available.idxmax() if len(available) else None
        return _target((selected,) if selected else ()), {'eligible': len(available), 'selected': selected}
    return calculate_eight(values, rule, **identity)


def trend_offensive_intraday_persistence(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _session_policy(values, 0, role=role, policy_config_sha256=policy_config_sha256,
                           source_gate_sha256=source_gate_sha256)


def trend_offensive_total_momentum(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _session_policy(values, 1, role=role, policy_config_sha256=policy_config_sha256,
                           source_gate_sha256=source_gate_sha256)


def trend_offensive_overnight_momentum(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _session_policy(values, 2, role=role, policy_config_sha256=policy_config_sha256,
                           source_gate_sha256=source_gate_sha256)


def _equity_options(view, day):
    prices = view['prices'].loc[:day, list(EQUITIES)].tail(127)
    if len(prices) != 127:
        return None, ()
    valid = np.isfinite(prices).all() & prices.gt(0).all()
    m126 = prices.iloc[-1] / prices.iloc[0] - 1.
    m20 = prices.iloc[-1] / prices.iloc[-21] - 1.
    prior20 = prices.iloc[-21] / prices.iloc[-41] - 1.
    breadth = [code for code in EQUITIES if valid[code] and m20[code] > 0]
    leaders = [code for code in EQUITIES if valid[code] and m126[code] > 0]
    if len(breadth) < 2 or not leaders:
        return None, ()
    leader = max(leaders, key=lambda code: m126[code])
    laggards = tuple(code for code in EQUITIES if valid[code] and m20[code] > 0
                     and prior20[code] <= 0 and m126[code] > 0 and m126[code] < m126[leader])
    return leader if laggards else None, laggards


def _equity_policy(values, selection, **identity):
    def rule(view, day):
        leader, laggards = _equity_options(view, day)
        if selection == 'laggard':
            history = view['prices'].loc[:day, list(EQUITIES)].tail(127)
            m126 = history.iloc[-1] / history.iloc[0] - 1. if len(history) == 127 else None
            selected = (min(laggards, key=lambda code: m126[code]),) if laggards else ()
        elif selection == 'leader':
            selected = (leader,) if leader else ()
        else:
            selected = laggards
        return _target(selected), {'leader': leader, 'laggards': laggards, 'selected': selected}
    return calculate_eight(values, rule, **identity)


def trend_offensive_equity_diffusion(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _equity_policy(values, 'laggard', role=role, policy_config_sha256=policy_config_sha256,
                          source_gate_sha256=source_gate_sha256)


def trend_offensive_equity_leader(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _equity_policy(values, 'leader', role=role, policy_config_sha256=policy_config_sha256,
                          source_gate_sha256=source_gate_sha256)


def trend_offensive_equity_equal(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _equity_policy(values, 'equal', role=role, policy_config_sha256=policy_config_sha256,
                          source_gate_sha256=source_gate_sha256)


OFFENSIVE_RULES = (
    trend_offensive_class_handoff, trend_offensive_pair_dominance, trend_offensive_pair_first,
    trend_offensive_confirmed_breakout, trend_offensive_immediate_breakout,
    trend_offensive_intraday_persistence, trend_offensive_total_momentum,
    trend_offensive_overnight_momentum, trend_offensive_equity_diffusion,
    trend_offensive_equity_leader, trend_offensive_equity_equal,
)
