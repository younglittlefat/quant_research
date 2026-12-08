"""Anonymous long-horizon ETF selectors evaluated at the formation close."""
from math import fsum

import numpy as np
import pandas as pd

from .dynamic_etf_continuation import _select, _valid, weakest_trend_block


def anonymous_market(price, eligible):
    """Daily equally weighted log return of the full contemporaneous eligible set."""
    valid_price = price.where(np.isfinite(price) & price.gt(0))
    returns = np.log(valid_price / valid_price.shift()).where(eligible).to_numpy()
    values = []
    for row in returns:
        active = np.sort(row[np.isfinite(row)])
        values.append(fsum(active) / len(active) if len(active) else np.nan)
    return pd.Series(values, index=price.index)


def skip_month_leader(*, price, eligible, skip, control, **kwargs):
    window = price.tail(221)
    long = np.log(window.iloc[-1] / window.iloc[0])
    recent = np.log(window.iloc[-1] / window.iloc[-1-skip])
    return _select(price, eligible & _valid(window) & long.gt(0), long if control else long-recent, 2)


def alpha_scores(price, market_factor, w):
    window = price.tail(w+1)
    x = market_factor.loc[window.index[1:]].to_numpy()
    scores = pd.Series(np.nan, index=price.columns)
    if len(x) != w or not np.isfinite(x).all():
        return scores
    mean = fsum(x) / w
    centered = x - mean
    sxx = fsum(centered * centered)
    if sxx <= 1e-15:
        return scores
    valid = _valid(window)
    returns = np.log(window.loc[:,valid] / window.loc[:,valid].shift()).iloc[1:]
    for symbol, series in returns.items():
        y = series.to_numpy()
        avg = fsum(y) / w
        beta = fsum(centered * (y-avg)) / sxx
        scores[symbol] = w * (avg-beta*mean)
    return scores


def anonymous_alpha_leader(*, price, eligible, market_factor, w, control, **kwargs):
    alpha = alpha_scores(price, market_factor, w)
    momentum = np.log(price.iloc[-1] / price.iloc[-1-w])
    return _select(price, eligible & momentum.gt(0) & np.isfinite(alpha), momentum if control else alpha, 2)


def long_high_nearness(*, price, eligible, w, control, **kwargs):
    window = price.tail(w)
    momentum = np.log(window.iloc[-1] / window.iloc[0])
    valid = eligible & _valid(window)
    if control:
        return _select(price, valid, momentum, 2)
    end = window.iloc[-1,valid.to_numpy()]
    high = window.loc[:,valid].max()
    nearness = (end/high).mask(end.eq(high), 1.)
    keys = dict(zip(end.index, zip(nearness, momentum[valid])))
    ranks = {key:i for i,key in enumerate(sorted(set(keys.values())))}
    score = pd.Series({s:ranks[key] for s,key in keys.items()}, dtype=float).reindex(price.columns)
    return _select(price, valid, score, 2)


def switch_advantage(*, price, eligible, prior, delta, control, **kwargs):
    winner = weakest_trend_block(price=price, eligible=eligible, prior=prior, control=True, h=40, **kwargs)
    if control or not prior or prior == winner:
        return winner
    old, = prior
    if not eligible.get(old, False):
        return winner
    window = price.tail(121)
    marks = window.iloc[::40]
    blocks = np.log(marks / marks.shift()).iloc[1:]
    if not _valid(window[[old]])[old] or not blocks[old].gt(0).all():
        return winner
    if winner:
        challenger, = winner
        if 3*(blocks[challenger].mean()-blocks[old].mean()) > delta:
            return winner
    return prior


def own_trend_line(*, price, eligible, w, control, **kwargs):
    window = price.tail(max(121,w))
    momentum = np.log(price.iloc[-1] / price.iloc[-121])
    winner = _select(price, eligible & _valid(window) & momentum.gt(0), momentum, 1)
    if control or not winner:
        return winner
    symbol, = winner
    return winner if price[symbol].iloc[-1] > fsum(price[symbol].tail(w))/w else frozenset()
