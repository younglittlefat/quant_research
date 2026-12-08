"""Daily formation scores for the five approved dynamic ETF mechanisms.

Columns are anonymous instruments. Inputs end at the formation close and
price is the caller's point-in-time total-return series on the exchange grid.
"""
import numpy as np

from .dynamic_etf import channel_seats, ranked_seats


def compression_breakout(price, returns, control):
    prior = returns.iloc[-21:-1]
    long_vol = prior.std(ddof=0, skipna=False)
    short_vol = prior.tail(5).std(ddof=0, skipna=False)
    high = price.iloc[-21:-1].max(skipna=False)
    score = np.log(price.iloc[-1] / high)
    valid = (score > 0) & (long_vol > 0) & short_vol.notna()
    if not control:
        valid &= short_vol < long_vol
    return score.where(valid)


def intraday_pressure(price, opens, closes, control):
    intraday = np.log(closes.tail(20) / opens.tail(20)).sum(skipna=False)
    momentum = np.log(price.iloc[-1] / price.iloc[-21])
    return (momentum if control else intraday).where((momentum > 0) & (intraday > 0))


def volume_confirmation(price, returns, amount, control):
    base = amount.shift(1).rolling(20).median().tail(20)
    weight = (amount.tail(20) / base.where(base > 0)).clip(upper=3)
    observations = returns.tail(20)
    valid = weight.notna().all() & (weight.sum() > 0)
    score = (observations.mean(skipna=False) if control else
             (observations * weight).sum(skipna=False) / weight.sum())
    return score.where(valid & (price.iloc[-1] > price.iloc[-21]) & (score > 0))


def acceleration(price, control):
    now = price.iloc[-1]
    long = np.log(now / price.iloc[-61])
    accel = np.log(now / price.iloc[-21]) / 20 - long / 60
    valid = (long > 0) & accel.notna() & price.iloc[-11].notna()
    if control:
        return long.where(valid)
    return accel.where(valid & (accel > 0) & (now > price.iloc[-11]))


def pullback_restart(price, returns, control):
    trend = np.log(price.iloc[-1] / price.iloc[-61])
    past = returns.iloc[-11:-1]
    valid = (trend > 0) & past.notna().all() & price.iloc[-3].notna()
    if not control:
        valid &= (past < 0).any() & (price.iloc[-1] > price.iloc[-3])
    return trend.where(valid)


def select_seats(mechanism, price, opens, closes, amount, eligible, *, control=False, prior=()):
    """Select seats from a session-aligned 61-close window, retaining channel state."""
    if len(price) != 61:
        raise ValueError('formation requires 61 exchange-session marks')
    returns = np.log(price / price.shift(1))
    if mechanism == 'compression_breakout':
        scores = compression_breakout(price, returns, control)
        return channel_seats(price.tail(11), returns.tail(20), scores.where(eligible), prior, 2)
    if mechanism == 'intraday_pressure':
        scores = intraday_pressure(price, opens, closes, control)
    elif mechanism == 'volume_confirmation':
        scores = volume_confirmation(price, returns, amount, control)
    elif mechanism == 'acceleration':
        scores = acceleration(price, control)
    elif mechanism == 'pullback_restart':
        scores = pullback_restart(price, returns, control)
    else:
        raise ValueError(f'unknown trend mechanism {mechanism}')
    seats = 3 if mechanism == 'volume_confirmation' else 2
    return ranked_seats(scores.where(eligible), returns.tail(20), seats)
