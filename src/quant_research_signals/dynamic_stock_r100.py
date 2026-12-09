"""Main Board pullback preferences for R100."""

import numpy as np

from .dynamic_stock_r97 import _core, _priority
from .dynamic_stock_regime import _below, _median, _positive


def _r10(price):
    return np.log(_positive(price.iloc[-1]) / _positive(price.iloc[-11]))


def _fusion(price, value, entry, blocked, feature, quantile, path_cutoff, slots):
    pullback = _below(feature, entry & np.isfinite(feature), quantile)
    history = _positive(price.tail(21))
    moves = np.log(history / history.shift()).iloc[1:].abs()
    share = moves.max(skipna=False) / _positive(moves.sum(skipna=False))
    buyable = entry & ~blocked
    inside = buyable & pullback
    selected = _priority(value, inside, share.le(path_cutoff), slots)
    remaining = slots - int(inside.sum())
    if remaining > 0:
        ranks = value.where(buyable & ~pullback).rank(method="max")
        selected.extend(value.index[ranks.le(remaining)])
    return selected


def r100_r10_path_fusion(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up,
                         slots=5, pullback_q=.25, path_cutoff=.20):
    value, _, _, _, entry = _core(price, circ_mv, turnover_rate, eligible)
    return _fusion(price, value, entry, buy_blocked_limit_up, _r10(price),
                   pullback_q, path_cutoff, slots)


def r100_dd20_path_fusion(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up,
                          slots=5, dd_q=.25, path_cutoff=.20):
    value, _, _, _, entry = _core(price, circ_mv, turnover_rate, eligible)
    history = _positive(price.tail(20))
    relative = history.iloc[-1] / history.max(skipna=False)
    return _fusion(price, value, entry, buy_blocked_limit_up, relative, dd_q, path_cutoff, slots)


def _d60_core(price, circ_mv, turnover_rate, eligible):
    value = _positive(circ_mv.iloc[-1])
    turnover = _median(_positive(turnover_rate.tail(20)))
    if len(price) < 61:
        return value, eligible & False
    drift = np.log(_positive(price.iloc[-1]) / _positive(price.iloc[-61]))
    valid = eligible & value.notna() & turnover.notna() & np.isfinite(drift)
    small = _below(value, valid, .40) & drift.gt(0)
    return value, _below(turnover, small, .50)


def r100_d60_pullback(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up,
                      slots=5, pullback_q=.25, trend_sessions=60):
    if trend_sessions != 60:
        raise ValueError("The R100 D60 core requires 60 sessions")
    value, entry = _d60_core(price, circ_mv, turnover_rate, eligible)
    if not entry.any():
        return []
    change = _r10(price)
    preferred = _below(change, entry & np.isfinite(change), pullback_q)
    return _priority(value, entry & ~buy_blocked_limit_up, preferred, slots)


def r100_d60_strict_control(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up,
                            slots=5):
    value, entry = _d60_core(price, circ_mv, turnover_rate, eligible)
    return _priority(value, entry & ~buy_blocked_limit_up, entry, slots)
