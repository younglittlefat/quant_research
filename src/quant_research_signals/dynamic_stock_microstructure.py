"""Anonymous close-time signals for the five paired R95 interventions."""

import numpy as np


def _positive(values):
    return values.where(np.isfinite(values) & values.gt(0))


def _median(panel):
    return _positive(panel).median(skipna=False)


def _drift(price):
    return np.log(_positive(price.iloc[-1]) / _positive(price.iloc[-41]))


def _ohlc(open, high, low, close):
    valid = np.isfinite(high) & low.gt(0) & low.le(open) & low.le(close) & high.ge(open) & high.ge(close)
    amplitude = ((high - low) / close).where(valid)
    recovery = (np.log(_positive(close) / _positive(open)) + (np.minimum(open, close) - low) / close).where(valid)
    return amplitude, recovery


def _below(values, pool, q):
    return pool & values.le(values[pool].quantile(q, interpolation="linear"))


def _seats(score, blocked, prior, slots, hold=None):
    score = score.where(np.isfinite(score))
    if hold is None:
        hold = score.rank(ascending=False, method="max").le(3 * slots)
    kept = score.index[hold & score.index.isin(prior)]
    available = score.where(~blocked & ~score.index.isin(kept))
    rank = available.rank(ascending=False, method="max")
    return [*kept, *score.index[rank.le(slots - len(kept))]]


def quiet_supply(price, circ_mv, turnover_rate, eligible, buy_blocked_limit_up, prior, control, slots=8, quantile=0.50):
    value = _positive(circ_mv.iloc[-1])
    turnover = _median(turnover_rate.tail(20))
    drift = _drift(price)
    valid = eligible & value.notna() & turnover.notna() & np.isfinite(drift)
    pool = _below(value, valid, 0.4) & drift.gt(0)
    if not control:
        pool = _below(turnover, pool, quantile)
    return _seats((-value).where(pool), buy_blocked_limit_up, prior, slots)


def pullback(price, amount, eligible, buy_blocked_limit_up, prior, control, slots=6, contraction=1.0):
    earlier = _positive(price.iloc[-6])
    trend = np.log(earlier / _positive(price.iloc[-66]))
    recent = np.log(_positive(price.iloc[-1]) / earlier)
    ratio = _median(amount.iloc[-5:]) / _median(amount.iloc[-25:-5])
    pool = eligible & np.isfinite(trend) & trend.gt(0) & np.isfinite(recent) & np.isfinite(ratio)
    score = trend / (1 + trend)
    if not control:
        score = score + 2 * (recent.lt(0) & ratio.lt(contraction))
    return _seats(score.where(pool), buy_blocked_limit_up, prior, slots)


def cooling(price, open, high, low, close, turnover_rate, eligible, buy_blocked_limit_up, prior, control,
            slots=8, quantile=0.40):
    drift = _drift(price)
    amp, _ = _ohlc(open.tail(20), high.tail(20), low.tail(20), close.tail(20))
    amplitude = amp.median(skipna=False)
    relative = _median(turnover_rate.iloc[-5:]) / _median(turnover_rate.iloc[-40:-5])
    valid = eligible & np.isfinite(drift) & drift.gt(0) & np.isfinite(amplitude) & np.isfinite(relative)
    pool = _below(amplitude, valid, 0.5)
    if not control:
        pool = _below(relative, pool, quantile)
    return _seats(drift.where(pool), buy_blocked_limit_up, prior, slots)


def candle_recovery(price, open, high, low, close, circ_mv, turnover_rate, eligible, buy_blocked_limit_up,
                    prior, control, slots=6, window=20):
    drift = _drift(price)
    value = _positive(circ_mv.iloc[-1])
    turnover = _median(turnover_rate.tail(20))
    _, daily = _ohlc(open.tail(window), high.tail(window), low.tail(window), close.tail(window))
    shape = daily.mean(skipna=False)
    valid = eligible & np.isfinite(shape) & np.isfinite(drift) & value.notna() & turnover.notna()
    pool = _below(value, valid, 0.60) & value.ge(value[valid].quantile(0.10))
    pool = _below(turnover, pool, 0.60)
    return _seats((drift if control else shape).where(pool), buy_blocked_limit_up, prior, slots)


def support_hold(price, open, high, low, close, circ_mv, turnover_rate, eligible, buy_blocked_limit_up,
                 prior, control, slots=5, delta=0.10):
    value = _positive(circ_mv.iloc[-1])
    turnover = _median(turnover_rate.tail(20))
    amp, _ = _ohlc(open.iloc[-41:-1], high.iloc[-41:-1], low.iloc[-41:-1], close.iloc[-41:-1])
    before = amp.iloc[:-10].median(skipna=False)
    compression = amp.tail(10).median(skipna=False) / before.where(before.gt(0))
    last = _positive(price.iloc[-1])
    resistance = _positive(price.iloc[-21:-1]).max(skipna=False)
    breakout = last / resistance
    valid = eligible & value.notna() & turnover.notna() & np.isfinite(compression) & np.isfinite(breakout)
    pool = _below(value, valid, 0.50)
    pool = _below(turnover, pool, 0.60)
    pool = _below(compression, pool, 0.50)
    hold = _below(value, valid, 0.65) & last.ge((1 - delta) * _median(price.tail(40))) & (not control)
    score = -(np.log(breakout) - np.log(1.01)).abs()
    return _seats(score.where(pool), buy_blocked_limit_up, prior, slots, hold)

