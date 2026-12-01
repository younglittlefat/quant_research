"""Combine separately formed growth, trend and network-income portfolios."""
from fractions import Fraction
from itertools import product
from math import fsum, prod
from statistics import variance

from .dividend_income_risk import _ordered
from .dividend_sectors import BASE, NAMED_BANKS
from .dividend_sleeve_leadership import HALF, QUARTER, THIRD, blend, paired_rows


CANDIDATES = tuple(f"DSR0{i}" for i in range(1, 6))
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))
_ATTACK_AND_NETWORK = ("B", "G", "V")
_BANK_AND_BASE = frozenset((*NAMED_BANKS, BASE))
_SIXTH = Fraction(1, 6)
_FIVE_TWELFTHS = Fraction(5, 12)
_EQUAL_SHARES = (2, 2, 2)
_SHARE_GRID = tuple(shares for shares in product(range(1, 4), repeat=3) if sum(shares) == 6)
_VARIANCE_TOLERANCE = 1e-12


def _confirmed_sleeves(core, growth, trend, network, history):
    def confirm(name, sleeve):
        days = paired_rows(history, (name, "K"), 63, 50)
        if not days:
            return core, core
        own, benchmark = (prod(1. + value for value in values) for values in zip(*days))
        passed = own > 1.
        return sleeve if passed and own > benchmark else core, sleeve if passed else core

    growth_pair = confirm("B", growth)
    trend_pair = confirm("G", trend)
    return tuple(blend(((THIRD, b), (THIRD, g), (THIRD, network)))
                 for b, g in zip(growth_pair, trend_pair))


def _least_variance(scores):
    minimum = min(scores.values())
    tied = (shares for shares, value in scores.items() if value - minimum <= _VARIANCE_TOLERANCE)
    return min(tied, key=lambda shares: (sum((count - 2)**2 for count in shares), shares))


def _risk_budgets(days):
    if not days:
        return _EQUAL_SHARES, _EQUAL_SHARES
    own_variances = tuple(variance(values) for values in zip(*days))
    joint_scores, diagonal_scores = {}, {}
    for shares in _SHARE_GRID:
        weights = tuple(count / 6. for count in shares)
        joint_scores[shares] = variance(fsum(weight * value for weight, value in zip(weights, row))
                                        for row in days)
        diagonal_scores[shares] = fsum(weight**2 * own for weight, own in zip(weights, own_variances))
    return _least_variance(joint_scores), _least_variance(diagonal_scores)


def _combine_budgets(shares, portfolios):
    return blend((count * _SIXTH, portfolio) for count, portfolio in zip(shares, portfolios))


def income_trend_allocations(baskets, history):
    portfolios = tuple(baskets[k] for k in _ATTACK_AND_NETWORK)
    days = paired_rows(history, _ATTACK_AND_NETWORK, 126, 100)
    equal = _combine_budgets(_EQUAL_SHARES, portfolios)
    joint, diagonal = (_combine_budgets(shares, portfolios) for shares in _risk_budgets(days))
    return equal, joint, diagonal


def _conditional_protection(growth, trend, network, days):
    normal = blend(((_FIVE_TWELFTHS, growth), (_FIVE_TWELFTHS, trend), (_SIXTH, network)))
    if not days or prod(1. + (b + g) / 2. for b, g, _ in days) >= 1.:
        return normal, normal
    defensive = blend(((QUARTER, growth), (QUARTER, trend), (HALF, network)))
    down_days = [(b, g, v) for b, g, v in days if b < 0. and g < 0.]
    # The two means share the same dates and denominator.
    protects = len(down_days) >= 10 and fsum(v for _, _, v in down_days) > fsum(
        (b + g) / 2. for b, g, _ in down_days)
    return (defensive if protects else normal), defensive


def trend_diversification_weights(ordinary, baskets, history):
    """Build the five matched pairs from the same month's frozen sleeves."""
    core, growth, trend, network = (baskets[key] for key in ("K", *_ATTACK_AND_NETWORK))
    equal, joint, diagonal = income_trend_allocations(baskets, history)
    trend_exposure = fsum(weight for code, weight in trend.items() if code not in _BANK_AND_BASE)
    use_trend = equal if trend_exposure >= QUARTER else blend(((THIRD, core), (THIRD, growth), (THIRD, network)))
    short_window = paired_rows(history, _ATTACK_AND_NETWORK, 63, 50)
    pairs = (
        (equal, _ordered(ordinary)),
        (use_trend, equal),
        _confirmed_sleeves(core, growth, trend, network, history),
        (joint, diagonal),
        _conditional_protection(growth, trend, network, short_window),
    )
    return {role: weights for role, weights in zip(ROLES, (leg for pair in pairs for leg in pair))}
