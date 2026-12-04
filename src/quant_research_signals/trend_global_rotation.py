"""Global leadership, category diversification and risk-adjusted momentum rules."""

from fractions import Fraction

import numpy as np
import pandas as pd

from quant_research_signals.trend_eight_universe import EIGHT_SYMBOLS, calculate_eight
from quant_research_signals.trend_spiral import SYMBOLS, calculate_trend_targets

US = '513500.SH'
GROUPS = (('510300.SH', '159920.SZ', '513520.SH', US), ('518880.SH',),
          ('159980.SZ', '159981.SZ'), ('159985.SZ',))


def _momentum(prices, day, length, *, logarithmic=False):
    history = prices.loc[:day].tail(length + 1)
    if len(history) != length + 1:
        return pd.Series(np.nan, index=prices.columns)
    valid = history.gt(0).all() & np.isfinite(history).all()
    ratio = history.iloc[-1].where(valid) / history.iloc[0].where(valid)
    scores = np.log(ratio) if logarithmic else ratio - 1.
    return scores.where(np.isfinite(scores))


def observed_momentum(prices, day, length, *, logarithmic=False):
    """Public close-observed momentum score for the eight-ETF rules."""
    return _momentum(prices, day, length, logarithmic=logarithmic)


def _equal(symbols, selected):
    target = pd.Series(0., index=symbols)
    if selected:
        target.loc[list(selected)] = 1. / len(selected)
    return target


def _class_policy(values, allocate, *, seven=False, **identity):
    symbols = SYMBOLS if seven else EIGHT_SYMBOLS
    groups = tuple(tuple(s for s in group if s in symbols) for group in GROUPS)

    def rule(view, day):
        scores = observed_momentum(view['prices'], day, 252, logarithmic=True)
        positive = []
        for group in groups:
            values_ = scores.loc[list(group)]
            if values_.isna().any():
                continue
            mean = sum((Fraction.from_float(float(x)) for x in values_), Fraction()) / len(group)
            if mean > 0:
                positive.append((mean, tuple(s for s in group if scores[s] > 0)))
        target = pd.Series(0., index=symbols)
        if positive:
            for weight, (_, members) in zip(allocate(positive), positive):
                target.loc[list(members)] = float(weight / len(members))
        return target, {'positive_classes': len(positive), 'gross': float(target.sum())}

    entry = calculate_trend_targets if seven else calculate_eight
    return entry(values, rule, max_leg_weight=1., **identity)


def _strength(groups):
    total = sum(score for score, _ in groups)
    return [score / total for score, _ in groups]


def _equal_classes(groups):
    return [Fraction(1, len(groups))] * len(groups)


def _winner_class(groups):
    winner = max(range(len(groups)), key=lambda i: groups[i][0])
    return [int(i == winner) for i in range(len(groups))]


def trend_global_class_strength(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _class_policy(values, _strength, role=role, policy_config_sha256=policy_config_sha256,
                         source_gate_sha256=source_gate_sha256)


def trend_global_class_equal(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _class_policy(values, _equal_classes, role=role, policy_config_sha256=policy_config_sha256,
                         source_gate_sha256=source_gate_sha256)


def trend_global_class_winner(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _class_policy(values, _winner_class, role=role, policy_config_sha256=policy_config_sha256,
                         source_gate_sha256=source_gate_sha256)


def trend_global_seven_class_strength(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _class_policy(values, _strength, seven=True, role=role, policy_config_sha256=policy_config_sha256,
                         source_gate_sha256=source_gate_sha256)


def _pair_policy(values, *, adjusted, distinct_groups, **identity):
    group_by = {s: i for i, group in enumerate(GROUPS) for s in group}

    def rule(view, day):
        momentum = observed_momentum(view['prices'], day, 126)
        recent = view['returns'].loc[:day].tail(63)
        downside = np.sqrt(recent.clip(upper=0.).pow(2).mean(skipna=False))
        valid = momentum.gt(0.) & downside.gt(0.) & np.isfinite(downside)
        scores = momentum / downside.where(valid) if adjusted else momentum.where(valid)
        ranked = scores.where(np.isfinite(scores)).dropna().sort_values(ascending=False, kind='stable')
        selected = []
        used_groups = set()
        for symbol in ranked.index:
            if distinct_groups and group_by[symbol] in used_groups:
                continue
            selected.append(symbol)
            used_groups.add(group_by[symbol])
            if len(selected) == 2:
                break
        return _equal(EIGHT_SYMBOLS, selected), {'eligible': len(ranked), 'selected': tuple(selected)}

    return calculate_eight(values, rule, **identity)


def trend_global_downside_pair(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _pair_policy(values, adjusted=True, distinct_groups=True, role=role,
                        policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_global_raw_class_pair(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _pair_policy(values, adjusted=False, distinct_groups=True, role=role,
                        policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def trend_global_downside_two(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _pair_policy(values, adjusted=True, distinct_groups=False, role=role,
                        policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def _challenger(a, b, slow, fast):
    return slow[a] > slow[b] and fast[a] > fast[b]


def _reselect(a, b, slow, fast):
    return True


def _hold(a, b, slow, fast):
    return False


def _winner_policy(values, switch, **identity):
    incumbent = None

    def rule(view, day):
        nonlocal incumbent
        slow = observed_momentum(view['prices'], day, 252, logarithmic=True)
        sigma = view['sigma'].loc[day]
        pool = slow.where(slow.gt(0) & sigma.gt(0) & np.isfinite(sigma)).dropna()
        old = incumbent
        if pool.empty:
            incumbent = None
        else:
            top = pool.idxmax()
            if old not in pool.index:
                incumbent = top
            elif top != old and switch(top, old, pool, observed_momentum(view['prices'], day, 20)):
                incumbent = top
        return _equal(EIGHT_SYMBOLS, [incumbent] if incumbent else []), {
            'previous_intention': old, 'intention': incumbent, 'eligible': len(pool)}

    return calculate_eight(values, rule, **identity)


def trend_global_challenger(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _winner_policy(values, _challenger, role=role, policy_config_sha256=policy_config_sha256,
                          source_gate_sha256=source_gate_sha256)


def trend_global_reselect(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _winner_policy(values, _reselect, role=role, policy_config_sha256=policy_config_sha256,
                          source_gate_sha256=source_gate_sha256)


def trend_global_hold_positive(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _winner_policy(values, _hold, role=role, policy_config_sha256=policy_config_sha256,
                          source_gate_sha256=source_gate_sha256)
