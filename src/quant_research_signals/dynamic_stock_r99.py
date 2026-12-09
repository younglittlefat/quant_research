"""Close-time preferences within the strict quiet-small Main Board pool."""

import numpy as np

from .dynamic_stock_r97 import _core, _priority
from .dynamic_stock_regime import _below, _positive


def short_pullback(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up,
                   slots=5, pullback_q=.50):
    value, _, _, _, entry = _core(price, circ_mv, turnover_rate, eligible)
    change = np.log(_positive(price.iloc[-1]) / _positive(price.iloc[-6]))
    preferred = _below(change, entry & np.isfinite(change), pullback_q)
    return _priority(value, entry & ~buy_blocked_limit_up, preferred, slots)


def peak_pullback(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up,
                  slots=5, dd_q=.50):
    value, _, _, _, entry = _core(price, circ_mv, turnover_rate, eligible)
    history = _positive(price.tail(20))
    relative = history.iloc[-1] / history.max(skipna=False)
    preferred = _below(relative, entry & np.isfinite(relative), dd_q)
    return _priority(value, entry & ~buy_blocked_limit_up, preferred, slots)


def path_pullback(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up,
                  slots=5, path_cutoff=.20):
    value, _, _, _, entry = _core(price, circ_mv, turnover_rate, eligible)
    change = np.log(_positive(price.iloc[-1]) / _positive(price.iloc[-11]))
    pullback = _below(change, entry & np.isfinite(change), .50)
    history = _positive(price.tail(21))
    moves = np.log(history / history.shift()).iloc[1:].abs()
    share = moves.max(skipna=False) / _positive(moves.sum(skipna=False))
    buyable = entry & ~buy_blocked_limit_up
    inside = buyable & pullback
    selected = _priority(value, inside, share.le(path_cutoff), slots)
    remaining = slots - int(inside.sum())
    if remaining > 0:
        fallback = value.where(buyable & ~pullback).rank(method="max")
        selected.extend(value.index[fallback.le(remaining)])
    return selected
