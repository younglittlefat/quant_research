"""Main-Board-only R102 selectors, evaluated at formation close."""
from .dynamic_stock_r97 import _core, _priority, strict_breadth
from .dynamic_stock_r98 import recent_pullback
from .dynamic_stock_r101 import _change, _lower, breadth_seats, turnover_contraction
from .dynamic_stock_regime import _median, _positive


def _nested(value, buyable, outer, inner, slots):
    first = buyable & outer
    seats = _priority(value, first, inner, slots)
    remaining = slots - int(first.sum())
    if remaining > 0:
        ranks = value.where(buyable & ~outer).rank(method="max")
        seats.extend(value.index[ranks.le(remaining)])
    return seats


def _preferences(price, circ_mv, turnover_rate, eligible, contraction_q, pullback_q):
    value, turnover, _, _, entry = _core(price, circ_mv, turnover_rate, eligible)
    ratio = _positive(_median(_positive(turnover_rate.tail(5))) / turnover)
    return value, entry, _lower(ratio, entry, contraction_q), _lower(_change(price, 10), entry, pullback_q)


def r102_01_turnover_contraction(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=5, contraction_q=.25):
    return turnover_contraction(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots, contraction_q)


def r102_01c_ts97_02c(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=5):
    return strict_breadth(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, True, slots)


def r102_02_pullback_then_contraction(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=5, contraction_q=.50):
    value, entry, cv, pb = _preferences(price, circ_mv, turnover_rate, eligible, contraction_q, .25)
    return _nested(value, entry & ~buy_blocked_limit_up, pb, cv, slots)


def r102_02c_ts99_01(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=5):
    return recent_pullback(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots, .25)


def r102_03_contraction_then_pullback(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=5, pullback_q=.50):
    value, entry, cv, pb = _preferences(price, circ_mv, turnover_rate, eligible, .25, pullback_q)
    return _nested(value, entry & ~buy_blocked_limit_up, cv, pb, slots)


def r102_03c_ts102_01_alias(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=5):
    return r102_01_turnover_contraction(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots, .25)


def r102_04_tail_breadth(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=5, breadth_saturation=.35):
    return breadth_seats(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots, breadth_saturation)


def r102_04c_ts99_01(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=5):
    return recent_pullback(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots, .25)


def r102_05_short_pullback(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=5, pullback_q=.25):
    value, _, _, _, entry = _core(price, circ_mv, turnover_rate, eligible)
    return _priority(value, entry & ~buy_blocked_limit_up, _lower(_change(price, 5), entry, pullback_q), slots)


def r102_05c_ts97_02c(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=5):
    return strict_breadth(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, True, slots)
