"""Formation-close selectors for the R93 event and leadership comparisons."""
import numpy as np
import pandas as pd

from .dynamic_etf import ranked_seats
from .dynamic_etf_continuation import _select, _valid


def daily_channel_exit(*, price, eligible, prior, control, w, **kwargs):
    if prior:
        old, = prior
        if eligible.get(old, False):
            if control:
                return prior
            channel = price[old].tail(w + 1).to_numpy()
            if (not np.isfinite(channel).all() or (channel <= 0).any()
                    or channel[-1] >= channel[:-1].min()):
                return prior
    window = price.tail(61)
    momentum = np.log(window.iloc[-1] / window.iloc[0])
    valid = eligible & ~eligible.index.isin(prior) & _valid(window) & momentum.gt(0)
    return _select(price, valid, momentum, 1)


def positive_blocks(*, price, eligible, control, h, **kwargs):
    window = price.tail(3 * h + 1)
    momentum = np.log(window.iloc[-1] / window.iloc[0])
    valid = eligible & _valid(window) & momentum.gt(0)
    if not control:
        valid &= window.iloc[::h].diff().iloc[1:].gt(0).all()
    return _select(price, valid, momentum, 1)


def curvature(window):
    x = np.arange(len(window)) - (len(window) - 1) / 2
    q = x**2 - np.mean(x**2)
    y = np.log(window / window.iloc[0])
    return y.mul(q, axis=0).sum(skipna=False) / np.dot(q, q)


def quadratic_leader(*, price, eligible, control, w, **kwargs):
    window = price.tail(w + 1)
    momentum = np.log(window.iloc[-1] / window.iloc[0])
    valid = eligible & _valid(window) & momentum.gt(0)
    return _select(price, valid, momentum if control else curvature(window), 1)


def gain_share(window):
    returns = np.log(window / window.shift()).iloc[1:]
    gains = returns.clip(lower=0).sum(skipna=False)
    losses = (-returns.clip(upper=0)).sum(skipna=False)
    return gains / (gains + losses)


def gain_share_leader(*, price, eligible, control, w, **kwargs):
    window = price.tail(w + 1)
    momentum = np.log(window.iloc[-1] / window.iloc[0])
    share = gain_share(window)
    valid = eligible & _valid(window) & momentum.gt(0) & np.isfinite(share)
    return _select(price, valid, momentum if control else share, 1)


def compatible_correlations(returns, anchor):
    """Pearson over 20 aligned observations, rejecting constant or incomplete legs."""
    x = returns[anchor].to_numpy()
    scores = pd.Series(np.nan, index=returns.columns)
    if not np.isfinite(x).all() or np.ptp(x) == 0:
        return scores
    for symbol, series in returns.items():
        y = series.to_numpy()
        if symbol != anchor and np.isfinite(y).all() and np.ptp(y) > 0:
            scores[symbol] = np.corrcoef(x, y)[0, 1]
    return scores


def decorrelated_pair(*, price, eligible, control, c, **kwargs):
    window = price.tail(121)
    momentum = np.log(window.iloc[-1] / window.iloc[0])
    valid = eligible & _valid(window) & momentum.gt(0)
    returns = np.log(window.tail(21) / window.tail(21).shift()).iloc[1:]
    anchor = ranked_seats(momentum[valid], returns, 1)
    if not anchor:
        return anchor
    compatible = compatible_correlations(returns.loc[:, valid], next(iter(anchor)))
    second = ranked_seats(momentum[compatible.index[compatible.le(.90 if control else c)]], returns, 1)
    return anchor | second
