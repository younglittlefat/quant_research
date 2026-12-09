"""Strict quiet-small selectors for the Main-Board R97 protocol."""

import numpy as np

from .dynamic_stock_regime import _below, _features, _positive, _seats


def _core(price, circ_mv, turnover_rate, eligible):
    value, turnover, drift, valid = _features(price, circ_mv, turnover_rate, eligible)
    small = _below(value, valid, .40) & drift.gt(0)
    entry = _below(turnover, small, .50)
    return value, turnover, drift, small, entry


def _on(drift, eligible, cutoff):
    n = eligible.sum()
    finite = eligible & np.isfinite(drift)
    return n > 0 and finite.sum() >= .90 * n and (finite & drift.gt(0)).sum() >= cutoff * n


def _priority(value, buyable, preferred, slots):
    first = buyable & preferred
    ranks = value.where(first).rank(method="max")
    selected = list(value.index[ranks.le(slots)])
    remaining = slots - int(first.sum())
    if remaining > 0:
        ranks = value.where(buyable & ~preferred).rank(method="max")
        selected.extend(value.index[ranks.le(remaining)])
    return selected


def cap_retention(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, prior,
                  control, slots=8, buffer_rank=16):
    value, turnover, _, small, entry = _core(price, circ_mv, turnover_rate, eligible)
    hold = value.where(_below(turnover, small, .60)).rank(method="max").le(buffer_rank) & (not control)
    return _seats((-value).where(entry), buy_blocked_limit_up, prior, slots, hold)


def strict_breadth(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, control,
                   slots=5, breadth_cutoff=.43):
    value, _, drift, _, entry = _core(price, circ_mv, turnover_rate, eligible)
    if not control and not _on(drift, eligible, breadth_cutoff):
        return []
    return _priority(value, entry & ~buy_blocked_limit_up, entry, slots)


def path_priority(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, control,
                  slots=6, path_cutoff=.20):
    value, _, _, _, entry = _core(price, circ_mv, turnover_rate, eligible)
    preferred = entry
    if not control:
        history = _positive(price.tail(21))
        moves = np.log(history / history.shift()).iloc[1:].abs()
        share = moves.max(skipna=False) / _positive(moves.sum(skipna=False))
        preferred = share.le(path_cutoff)
    return _priority(value, entry & ~buy_blocked_limit_up, preferred, slots)


def candle_priority(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, open, close,
                    amount, control, slots=6, down_share_quantile=.50):
    value, _, _, _, entry = _core(price, circ_mv, turnover_rate, eligible)
    preferred = entry
    if not control:
        op, cl, amt = open.tail(20), close.tail(20), amount.tail(20)
        valid = (_positive(op).notna() & _positive(cl).notna() & np.isfinite(amt) & amt.ge(0)).all()
        share = (amt * cl.lt(op)).sum(skipna=False) / _positive(amt.sum(skipna=False))
        preferred = _below(share, entry & valid & np.isfinite(share), down_share_quantile)
    return _priority(value, entry & ~buy_blocked_limit_up, preferred, slots)


def activity_priority(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, amount,
                      control, slots=5, min_moderate_days=5):
    value, _, drift, _, entry = _core(price, circ_mv, turnover_rate, eligible)
    if not _on(drift, eligible, .43):
        return []
    preferred = entry
    if not control:
        history = amount.tail(15).to_numpy()
        prior_five = np.lib.stride_tricks.sliding_window_view(history[:-1], 5, axis=0)
        means = prior_five.mean(axis=2)
        with np.errstate(divide="ignore", invalid="ignore"):
            ratios = history[5:] / means
        valid = (np.isfinite(history) & (history >= 0)).all(axis=0)
        moderate = ((ratios >= 1.) & (ratios <= 1.75)).sum(axis=0)
        preferred = entry & valid & (means > 0).all(axis=0) & np.isfinite(ratios).all(axis=0) & (moderate >= min_moderate_days)
    return _priority(value, entry & ~buy_blocked_limit_up, preferred, slots)
