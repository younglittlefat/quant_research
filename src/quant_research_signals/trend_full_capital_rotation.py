"""R74 full-cash economic-class rotation and incumbent trend following.

The seven-ETF source, 20-session formation, and next-open execution belong to
the caller. These pure rules never inspect orders or actual account holdings.
"""

from fractions import Fraction

import numpy as np
import pandas as pd

from quant_research_signals.trend_horizon_allocation import (
    AGRICULTURE, EQUITY, GOLD, INDUSTRIAL,
)
from quant_research_signals.trend_spiral import SYMBOLS, calculate_trend_targets


GROUPS = (
    ('EQUITY', EQUITY),
    ('GOLD', GOLD),
    ('INDUSTRIAL', INDUSTRIAL),
    ('AGRICULTURE', AGRICULTURE),
)


def _trend_signals(view, day):
    """Class-level maturity: 253 continuous finite positive closes only."""
    history = view['prices'].loc[:day].tail(253)
    ready = pd.Series(False, index=SYMBOLS)
    scores = pd.Series(np.nan, index=SYMBOLS, dtype=float)
    if len(history) != 253:
        return ready, scores
    latest = history.iloc[-1]
    first = history.iloc[0]
    ready = np.isfinite(history).all() & history.gt(0).all()
    for symbol in ready.index[ready]:
        ratio = float(latest[symbol] / first[symbol])
        score = (float(np.log(ratio)) if np.isfinite(ratio) and ratio > 0
                 else float(np.log(latest[symbol]) - np.log(first[symbol])))
        if np.isfinite(score):
            scores[symbol] = score
        else:
            ready[symbol] = False
    return ready.astype(bool), scores


def _winner_signals(view, day):
    """Winner maturity adds the frozen current 63-return and positive-risk gate."""
    ready, scores = _trend_signals(view, day)
    risk = view['returns'].loc[:day].tail(63)
    if len(risk) != 63:
        ready[:] = False
    else:
        sigma = view['sigma'].loc[day]
        ready &= np.isfinite(risk).all() & np.isfinite(sigma) & sigma.gt(0)
    return ready.astype(bool), scores.where(ready)


def _equal_target(symbols):
    target = pd.Series(0., index=SYMBOLS)
    if symbols:
        target.loc[list(symbols)] = 1. / len(symbols)
    return target


def _positive_groups(ready, scores):
    groups = []
    for name, members in GROUPS:
        if not bool(ready.loc[list(members)].all()):
            continue
        # The archived per-leg float is the evidence unit. Compare exact means
        # of those floats so a class with three identical legs ties one leg.
        mean = sum((Fraction.from_float(float(scores[symbol])) for symbol in members),
                   Fraction()) / len(members)
        if mean > 0.:
            positive_members = tuple(symbol for symbol in members if scores[symbol] > 0.)
            groups.append((name, tuple(members), positive_members, mean))
    return groups


def _winning_group(groups):
    return max(groups, key=lambda group: group[3]) if groups else None


def _category_target(view, day, allocate):
    ready, scores = _trend_signals(view, day)
    groups = _positive_groups(ready, scores)
    winner = _winning_group(groups)
    target = allocate(groups, winner)
    return target, {
        'ready_count': int(ready.sum()),
        'positive_group_count': len(groups),
        'positive_groups': [group[0] for group in groups],
        'winner_group': winner[0] if winner else None,
        'selected_symbols': list(target.index[target.gt(0)]),
        'target_gross': float(target.sum()),
    }


def _winner_positive_members(groups, winner):
    return _equal_target(winner[2] if winner else ())


def _winner_all_members(groups, winner):
    return _equal_target(winner[1] if winner else ())


def _all_positive_groups(groups, winner):
    target = _equal_target(())
    for _, _, positives, _ in groups:
        target.loc[list(positives)] = 1. / len(groups) / len(positives)
    return target


def _category_policy(values, allocation, *, role, policy_config_sha256, source_gate_sha256):
    def rule(view, day):
        return _category_target(view, day, allocation)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256, max_leg_weight=1.0)


def trend_winning_economic_class(values, *, role='candidate',
                                 policy_config_sha256='', source_gate_sha256=''):
    """Full cash in positive-trend members of the strongest positive class."""
    return _category_policy(values, _winner_positive_members, role=role,
                            policy_config_sha256=policy_config_sha256,
                            source_gate_sha256=source_gate_sha256)


def trend_winning_class_all_members(values, *, role='control',
                                    policy_config_sha256='', source_gate_sha256=''):
    """Same winning class and gross, without individual positive-trend gate."""
    return _category_policy(values, _winner_all_members, role=role,
                            policy_config_sha256=policy_config_sha256,
                            source_gate_sha256=source_gate_sha256)


def trend_positive_classes_equal(values, *, role='control',
                                 policy_config_sha256='', source_gate_sha256=''):
    """Same positive classes and gross, without champion-class concentration."""
    return _category_policy(values, _all_positive_groups, role=role,
                            policy_config_sha256=policy_config_sha256,
                            source_gate_sha256=source_gate_sha256)


def _best_positive(ready, scores):
    positive = [symbol for symbol in SYMBOLS if ready[symbol] and scores[symbol] > 0.]
    return max(positive, key=lambda symbol: scores[symbol]) if positive else None


def _keep_positive(view, day, incumbent, scores):
    return scores[incumbent] > 0.


def _keep_positive_and_fast(view, day, incumbent, scores):
    prices = view['prices'].loc[:day, incumbent].tail(21)
    return (scores[incumbent] > 0. and len(prices) == 21
            and np.isfinite(prices).all() and prices.gt(0).all()
            and float(prices.iloc[-1] / prices.iloc[0] - 1.) > 0.)


def _always_reselect(view, day, incumbent, scores):
    return False


def _incumbent_policy(values, keep, *, role, policy_config_sha256, source_gate_sha256):
    incumbent = None  # A fresh pure signal intention for this cohort's phase.

    def rule(view, day):
        nonlocal incumbent
        ready, scores = _winner_signals(view, day)
        previous = incumbent
        retained = (previous is not None and bool(ready[previous])
                    and keep(view, day, previous, scores))
        incumbent = previous if retained else _best_positive(ready, scores)
        target = _equal_target((incumbent,) if incumbent else ())
        return target, {'ready_count': int(ready.sum()),
                        'positive_count': int((ready & scores.gt(0)).sum()),
                        'previous_intended_winner': previous,
                        'retained_by_gate': bool(retained),
                        'selected_symbol': incumbent,
                        'target_gross': float(target.sum())}

    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256, max_leg_weight=1.0)


def trend_incumbent_winner(values, *, role='candidate',
                           policy_config_sha256='', source_gate_sha256=''):
    """Keep a positive 252-session winner until its own slow trend fails."""
    return _incumbent_policy(values, _keep_positive, role=role,
                             policy_config_sha256=policy_config_sha256,
                             source_gate_sha256=source_gate_sha256)


def trend_reselected_winner(values, *, role='control',
                            policy_config_sha256='', source_gate_sha256=''):
    """Choose the strongest mature positive 252-session leg every formation."""
    return _incumbent_policy(values, _always_reselect, role=role,
                             policy_config_sha256=policy_config_sha256,
                             source_gate_sha256=source_gate_sha256)


def trend_fast_confirmed_incumbent(values, *, role='control',
                                   policy_config_sha256='', source_gate_sha256=''):
    """Keep an incumbent only while its last 20-session return is also positive."""
    return _incumbent_policy(values, _keep_positive_and_fast, role=role,
                             policy_config_sha256=policy_config_sha256,
                             source_gate_sha256=source_gate_sha256)


def trend_equal_positive_winners(values, *, role='control',
                                 policy_config_sha256='', source_gate_sha256=''):
    """Same maturity, positive gate and gross; spread across all positive legs."""
    def rule(view, day):
        ready, scores = _winner_signals(view, day)
        positive = tuple(symbol for symbol in SYMBOLS if ready[symbol] and scores[symbol] > 0.)
        target = _equal_target(positive)
        return target, {'ready_count': int(ready.sum()),
                        'positive_count': len(positive),
                        'selected_symbols': list(positive),
                        'target_gross': float(target.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256, max_leg_weight=1.0)


OFFENSIVE_ROTATION_RULES = (
    trend_winning_economic_class, trend_winning_class_all_members,
    trend_positive_classes_equal, trend_incumbent_winner,
    trend_reselected_winner, trend_fast_confirmed_incumbent,
    trend_equal_positive_winners,
)
