"""Main Board R101 close-time stock selectors."""

import numpy as np

from .dynamic_stock_regime import _below, _median, _positive
from .dynamic_stock_r97 import _core, _priority, strict_breadth
from .dynamic_stock_r98 import recent_pullback


def _change(price, horizon):
    return np.log(_positive(price.iloc[-1]) / _positive(price.iloc[-1-horizon]))


def _lower(feature, entry, q):
    return _below(feature, entry & np.isfinite(feature), q)


def rebound_pullback(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up,
                     slots=5, rebound_floor=0.):
    value, _, _, _, entry = _core(price, circ_mv, turnover_rate, eligible)
    pullback = _lower(_change(price, 10), entry, .25)
    buy = entry & ~buy_blocked_limit_up
    inside = buy & pullback
    selected = _priority(value, inside, _change(price, 5).ge(rebound_floor), slots)
    remaining = slots - int(inside.sum())
    if remaining > 0:
        ranks = value.where(buy & ~pullback).rank(method="max")
        selected.extend(value.index[ranks.le(remaining)])
    return selected


def rebound_control(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=5):
    return recent_pullback(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots, .25)


def _active_seats(eligible, drift, slots, saturation_breadth):
    count = int(eligible.sum())
    valid = eligible & np.isfinite(drift)
    if not count or valid.sum() < .90 * count:
        return 0
    breadth = (valid & drift.gt(0)).sum() / count
    return int(np.floor(slots * min(1., breadth / saturation_breadth)))


def breadth_seats(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up,
                  slots=5, saturation_breadth=.65):
    value, _, drift, _, entry = _core(price, circ_mv, turnover_rate, eligible)
    active = _active_seats(eligible, drift, slots, saturation_breadth)
    return _priority(value, entry & ~buy_blocked_limit_up, _lower(_change(price, 10), entry, .25), active)


def breadth_control(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=5):
    return recent_pullback(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots, .25)


def _long_core(price, circ_mv, turnover_rate, eligible):
    value = _positive(circ_mv.iloc[-1])
    if len(price) < 81:
        return value, eligible & False
    turnover = _median(_positive(turnover_rate.tail(20)))
    drift = _change(price, 80)
    valid = eligible & np.isfinite(drift) & value.notna() & turnover.notna()
    small = _below(value, valid, .40) & drift.gt(0)
    return value, _below(turnover, small, .50)


def long_pullback(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=5, pullback_q=.30):
    value, entry = _long_core(price, circ_mv, turnover_rate, eligible)
    if not entry.any():
        return []
    return _priority(value, entry & ~buy_blocked_limit_up, _lower(_change(price, 10), entry, pullback_q), slots)


def long_control(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=5):
    value, entry = _long_core(price, circ_mv, turnover_rate, eligible)
    return _priority(value, entry & ~buy_blocked_limit_up, entry, slots)


def turnover_contraction(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up,
                         slots=5, contraction_q=.375):
    value, turnover, _, _, entry = _core(price, circ_mv, turnover_rate, eligible)
    ratio = _positive(_median(_positive(turnover_rate.tail(5))) / turnover)
    return _priority(value, entry & ~buy_blocked_limit_up, _lower(ratio, entry, contraction_q), slots)


def contraction_control(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=5):
    return strict_breadth(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, True, slots)


def downside_share(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=5, downside_q=.35):
    value, _, _, _, entry = _core(price, circ_mv, turnover_rate, eligible)
    history = _positive(price.tail(21))
    changes = np.log(history / history.shift()).iloc[1:]
    fraction = (-changes).clip(lower=0).sum(skipna=False) / _positive(changes.abs().sum(skipna=False))
    return _priority(value, entry & ~buy_blocked_limit_up, _lower(fraction, entry, downside_q), slots)


def downside_control(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, slots=5):
    return strict_breadth(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, True, slots)
