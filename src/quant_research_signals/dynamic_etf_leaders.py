"""Formation-close leader selection on anonymous ETF panels."""
import numpy as np

from .dynamic_etf_continuation import _select, _valid, weakest_trend_block


def _momentum(price, periods):
    return np.log(price.iloc[-1] / price.iloc[-periods-1])


def leader_noise_gate(*, price, opens, closes, amount, eligible, prior, control, z):
    window = price.tail(121)
    momentum = _momentum(window, 120)
    sigma = np.log(window / window.shift()).std(ddof=0)
    valid = eligible & _valid(window) & sigma.gt(0)
    seats = _select(price, valid, momentum.where(momentum.gt(0)), 1)
    if control:
        return seats
    return frozenset(s for s in seats if momentum[s] > z * sigma[s] * np.sqrt(120))


def strong_entry_balance_hold(*, price, opens, closes, amount, eligible, prior, control, h):
    volume = amount.tail(h)
    returns = np.log(price / price.shift()).tail(h)
    total = volume.sum()
    valid = eligible & _valid(price.tail(121)) & _valid(volume, allow_zero=True) & total.gt(0)
    balance = (volume * np.sign(returns)).sum() / total.where(total.gt(0))
    momentum = _momentum(price, 120)
    entry = momentum.where(momentum.gt(np.log(1.15)) & _momentum(price, 60).gt(0))
    hold = None if control else balance.where(momentum.gt(0) & balance.gt(0) & balance.index.isin(prior))
    return _select(price, valid, entry, 3, hold)


def persistent_leader_breadth(*, price, opens, closes, amount, eligible, prior, control, b):
    if not control:
        universe = eligible & _valid(price.tail(61))
        breadth = _momentum(price, 60)[universe].gt(0).mean() if universe.any() else 0.
        if breadth < b:
            return frozenset()
    return weakest_trend_block(price=price, opens=opens, closes=closes, amount=amount,
                               eligible=eligible, prior=prior, control=True, h=40)


def interval_sigma_exit(*, price, opens, closes, amount, eligible, prior, control, k):
    if prior and not control:
        symbol, = prior
        if eligible.get(symbol, False):
            window = price[symbol].tail(26)
            if np.isfinite(window).all() and window.gt(0).all():
                pre = window.iloc[:-5]
                sigma = np.log(pre / pre.shift()).std(ddof=0)
                if sigma > 0 and np.log(window.tail(5).max() / window.iloc[-1]) >= k * sigma:
                    return frozenset()
    momentum = _momentum(price, 120)
    return _select(price, eligible & _valid(price.tail(121)), momentum.where(momentum.gt(np.log(1.15))), 1)


def linear_path_leaders(*, price, opens, closes, amount, eligible, prior, control, h):
    window = price.tail(h+1)
    y = np.log(window.where(window.gt(0)))
    centered = y - y.mean()
    x = np.arange(h+1) - h/2
    variance = centered.pow(2).sum()
    valid = eligible & _valid(window) & variance.gt(0)
    momentum = _momentum(price, h)
    score = momentum.where(momentum.gt(np.log(1.15)) & _momentum(price, 60).gt(0))
    if not control:
        score *= centered.mul(x, axis=0).sum().pow(2) / (x @ x * variance.where(variance.gt(0)))
    return _select(price, valid, score, 2)
