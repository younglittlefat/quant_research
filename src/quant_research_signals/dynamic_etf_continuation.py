"""Low-turnover dynamic ETF selectors on the formation-close panel."""
import numpy as np

from .dynamic_etf import ranked_seats


def _valid(frame, *, allow_zero=False):
    positive = frame.ge(0) if allow_zero else frame.gt(0)
    return (np.isfinite(frame) & positive).all()


def _select(price, eligible, score, seats, hold=None):
    returns = np.log(price.tail(21).div(price.tail(21).shift())).tail(20)
    eligible = eligible & _valid(price.tail(21))
    retained = () if hold is None else ranked_seats(hold[eligible], returns, seats)
    return ranked_seats(score[eligible], returns, seats, retained)


def pressure_rank_buffer(*, price, opens, closes, amount, eligible, prior, control, b):
    opens, closes = opens.tail(20), closes.tail(20)
    strength = np.log(closes / opens).sum()
    valid = eligible & _valid(price.tail(21)) & _valid(opens) & _valid(closes)
    score = strength.where(valid & (price.iloc[-1] > price.iloc[-21]) & strength.gt(0))
    rank = score.rank(ascending=False, method='min')
    hold = None if control else score.where(rank.le(b) & score.index.isin(prior))
    return _select(price, valid, score, 2, hold)


def volume_balance_hold(*, price, opens, closes, amount, eligible, prior, control, h):
    log_returns = np.log(price / price.shift())
    median = amount.tail(40).rolling(20).median().shift().tail(20)
    weights = (amount.tail(20) / median).clip(upper=3)
    total = weights.sum()
    score = (weights * log_returns.tail(20)).sum() / total.where(total.gt(0))
    volume = amount.tail(h)
    balance = (volume * np.sign(log_returns.tail(h))).sum() / volume.sum().where(volume.sum().gt(0))
    valid = eligible & _valid(price.tail(max(h,20)+1)) & _valid(amount.tail(max(h,40)), allow_zero=True)
    valid &= _valid(median) & np.isfinite(balance)
    entry = score.where((price.iloc[-1] > price.iloc[-21]) & score.gt(0))
    hold = None if control else balance.where(balance.gt(0) & balance.index.isin(prior))
    return _select(price, valid, entry, 3, hold)


def weakest_trend_block(*, price, opens, closes, amount, eligible, prior, control, h):
    marks = price.tail(3*h+1).iloc[::h]
    blocks = np.log(marks / marks.shift()).iloc[1:]
    valid = eligible & _valid(price.tail(3*h+1)) & blocks.gt(0).all()
    return _select(price, valid, blocks.mean() if control else blocks.min(), 1)


def post_decline_response(*, price, opens, closes, amount, eligible, prior, control, h):
    window = price.tail(h+121)
    starts = window.iloc[1:-h]
    shock = np.log(starts / window.shift().loc[starts.index])
    response = np.log(window.tail(120).set_axis(starts.index) / starts)
    negative = shock.lt(0)
    valid = eligible & _valid(window) & (price.iloc[-1] > price.iloc[-121]) & negative.sum().ge(10)
    if not control:
        shock, response = shock.where(negative), response.where(negative)
    return _select(price, valid, response.sum() / shock.abs().sum().where(shock.abs().sum().gt(0)), 2)


def high_breakout_channel(*, price, opens, closes, amount, eligible, prior, control, d):
    past = price.iloc[:-1]
    breakout = np.log(price.iloc[-1] / past.tail(120).max())
    above_floor = price.iloc[-1].ge(past.tail(d).min())
    hold = None if control else breakout.where(above_floor & breakout.index.isin(prior))
    return _select(price, eligible & _valid(price.tail(max(120,d)+1)), breakout.where(breakout.gt(0)), 1, hold)
