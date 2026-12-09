"""Close-time Main Board selections for the R98 frozen hypotheses."""

from fractions import Fraction

import numpy as np

from .dynamic_stock_r97 import _core, _priority
from .dynamic_stock_regime import _below, _features, _positive, _seats


def capped_hold(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, prior,
                slots=5, hold_turnover_q=.80):
    value, turnover, drift, valid = _features(price, circ_mv, turnover_rate, eligible)
    small = _below(value, valid, .40)
    entry = _below(turnover, small & drift.gt(0), .50)
    hold = small & _below(turnover, valid, hold_turnover_q)
    return _seats((-value).where(entry), buy_blocked_limit_up, prior, slots, hold)


def quiet_quartile(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up,
                   slots=4, entry_q=.25):
    value, turnover, _, small, _ = _core(price, circ_mv, turnover_rate, eligible)
    entry = _below(turnover, small, entry_q) & ~buy_blocked_limit_up
    return list(value.index[value.where(entry).rank(method="max").le(slots)])


def composite_seats(value, share, entry, blocked, slots, size_weight):
    valid = entry & np.isfinite(share)
    size_rank = value.where(valid).rank(method="average", pct=True)
    path_rank = share.where(valid).rank(method="average", pct=True)
    # Both percentile ranks have the same denominator. Recover the integral
    # half-rank numerators so a one-ulp difference cannot split an exact tie.
    denominator = 2 * int(valid.sum())
    weight = Fraction(str(size_weight))
    size_units = (size_rank * denominator).round()
    path_units = (path_rank * denominator).round()
    score = weight.numerator * size_units + (weight.denominator - weight.numerator) * path_units
    ranked = valid & ~blocked
    selected = list(value.index[score.where(ranked).rank(method="max").le(slots)])
    remaining = slots - int(ranked.sum())
    if remaining > 0:
        fallback = value.where(entry & ~valid & ~blocked).rank(method="max")
        selected.extend(value.index[fallback.le(remaining)])
    return selected


def path_composite(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up,
                   slots=5, size_weight=.50):
    value, _, _, _, entry = _core(price, circ_mv, turnover_rate, eligible)
    history = _positive(price.tail(21))
    moves = np.log(history / history.shift()).iloc[1:].abs()
    share = moves.max(skipna=False) / _positive(moves.sum(skipna=False))
    return composite_seats(value, share, entry, buy_blocked_limit_up, slots, size_weight)


def recent_pullback(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up,
                    slots=5, pullback_q=.50):
    value, _, _, _, entry = _core(price, circ_mv, turnover_rate, eligible)
    change = np.log(_positive(price.iloc[-1]) / _positive(price.iloc[-11]))
    preferred = _below(change, entry & np.isfinite(change), pullback_q)
    return _priority(value, entry & ~buy_blocked_limit_up, preferred, slots)

