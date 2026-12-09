"""Anonymous close-time candidate/control pairs for trend round 96."""

from math import fsum

import numpy as np
import pandas as pd


def _positive(x):
    return x.where(np.isfinite(x) & (x > 0))


def _median(panel):
    return pd.Series(np.median(panel.to_numpy(), axis=0), index=panel.columns)


def _below(x, pool, quantile):
    return pool & x.le(x[pool].quantile(quantile, interpolation="linear"))


def _seats(score, blocked, prior, slots, hold):
    kept = score.index[hold & score.index.isin(prior)]
    available = score.where(~blocked & ~score.index.isin(kept))
    ranks = available.rank(ascending=False, method="max")
    return [*kept, *score.index[ranks.le(slots - len(kept))]]


def _features(price, circ_mv, turnover_rate, eligible):
    value = _positive(circ_mv.iloc[-1])
    turnover = _median(_positive(turnover_rate.tail(20)))
    drift = np.log(_positive(price.iloc[-1]) / _positive(price.iloc[-41]))
    return value, turnover, drift, eligible & value.notna() & turnover.notna() & np.isfinite(drift)


def _quiet(price, circ_mv, turnover_rate, eligible, blocked, prior, slots, support):
    value, turnover, drift, valid = _features(price, circ_mv, turnover_rate, eligible)
    pool = _below(value, valid, .40) & drift.gt(0)
    pool = _below(turnover, pool, .50)
    hold = _below(value, valid, .65) & support
    return _seats((-value).where(pool), blocked, prior, slots, hold)


def _peak(price, distance):
    return _positive(price.iloc[-1]).ge((1 - distance) * _positive(price.tail(60)).max(skipna=False))


def _median_support(price):
    return _positive(price.iloc[-1]).ge(.90 * _median(_positive(price.tail(40))))


def quiet_expansion(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, prior,
                    control, slots=8, distance=.20):
    support = False if control else _peak(price, distance)
    return _quiet(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, prior, slots, support)


def factor_switch(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, prior,
                  control, market_factor, slots=5, cutoff=-.020):
    if not control:
        latest = market_factor.tail(60)
        finite = latest[np.isfinite(latest)]
        if len(finite) < 48 or fsum(finite) <= cutoff:
            return []
    return _quiet(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, prior, slots, _median_support(price))


def _amplitude(open, high, low, close):
    valid = low.gt(0) & low.le(open) & low.le(close) & high.ge(open) & high.ge(close) & np.isfinite(high)
    return ((high - low) / close).where(valid)


def breakout_support(price, open, high, low, close, circ_mv, turnover_rate, eligible,
                     buy_blocked_limit_up, prior, control, slots=5, distance=.15):
    value = _positive(circ_mv.iloc[-1])
    turnover = _median(_positive(turnover_rate.tail(20)))
    amp = _amplitude(open, high, low, close)
    compression = _median(amp.iloc[-11:-1]) / _positive(_median(amp.iloc[-41:-11]))
    last = _positive(price.iloc[-1])
    breakout = last / _positive(price.iloc[-21:-1]).max(skipna=False)
    valid = eligible & value.notna() & turnover.notna() & np.isfinite(compression) & np.isfinite(breakout) & breakout.gt(0)
    pool = _below(value, valid, .50)
    pool = _below(turnover, pool, .60)
    pool = _below(compression, pool, .50)
    support = _median_support(price) if control else _peak(price, distance) & last.ge(_positive(price.iloc[-41]))
    score = -(np.log(breakout) - np.log(1.01)).abs()
    return _seats(score.where(pool), buy_blocked_limit_up, prior, slots, _below(value, valid, .65) & support)


def distributed_advance(price, open, high, low, close, circ_mv, turnover_rate, eligible,
                        buy_blocked_limit_up, prior, control, slots=6, cutoff=.20):
    value, turnover, drift, valid = _features(price, circ_mv, turnover_rate, eligible)
    amplitude = _median(_amplitude(open.tail(20), high.tail(20), low.tail(20), close.tail(20)))
    history = _positive(price.tail(21))
    moves = np.log(history / history.shift()).iloc[1:].abs()
    share = moves.max(skipna=False) / _positive(moves.sum(skipna=False))
    small = _below(value, valid & np.isfinite(amplitude) & np.isfinite(share), .20) & drift.gt(0)
    pool = _below(turnover, small, .50) & _below(amplitude, small, .50)
    score = (drift / (1 + drift)).where(pool)
    if not control:
        score = score + 2 * share.le(cutoff)
    hold = score.rank(ascending=False, method="max").le(3 * slots)
    return _seats(score, buy_blocked_limit_up, prior, slots, hold)


def breadth_switch(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, prior,
                   control, slots=5, cutoff=.43):
    if not control:
        drift = np.log(_positive(price.iloc[-1]) / _positive(price.iloc[-41]))
        finite = eligible & np.isfinite(drift)
        n = int(eligible.sum())
        if n == 0 or finite.sum() < .90 * n or (finite & drift.gt(0)).sum() < cutoff * n:
            return []
    return _quiet(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, prior, slots, _median_support(price))
