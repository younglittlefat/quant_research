"""Anonymous close-time seat rules for the first broad A-share trend study."""

from math import ceil

import numpy as np
import pandas as pd


def _window(price, amount, width):
    """Use W returns, W+1 prices, and observed trades at both endpoints."""
    p = price.iloc[-width - 1 :].where(lambda v: np.isfinite(v) & v.gt(0))
    if len(p) != width + 1:
        return p, pd.Series(False, index=p.columns)
    amount = amount.loc[p.index, p.columns]
    traded = p.notna() & np.isfinite(amount) & amount.gt(0)
    valid = (
        traded.iloc[0] & traded.iloc[-1] & traded.iloc[1:].sum().ge(ceil(0.9 * width))
    )
    return p, valid


def _available(eligible, buy_blocked_limit_up, prior):
    return eligible & (~buy_blocked_limit_up | eligible.index.isin(prior))


def _groups(score):
    ordered = score.dropna().sort_values(ascending=False)
    for _, group in ordered.groupby(ordered, sort=False):
        yield list(group.index)


def _ranked(score, slots):
    selected = []
    for group in _groups(score):
        if len(group) + len(selected) > slots:
            break
        selected.extend(group)
        if len(selected) == slots:
            break
    return selected


def persistence(
    price, amount, eligible, buy_blocked_limit_up, prior, control, slots=4, segment=20
):
    p, valid = _window(price, amount, 3 * segment)
    if len(p) != 3 * segment + 1:
        return []
    parts = []
    for i in range(3):
        block = p.iloc[i * segment : (i + 1) * segment + 1]
        _, ok = _window(block, amount, segment)
        valid &= ok
        parts.append(np.log(block.iloc[-1] / block.iloc[0]))
    legs = pd.DataFrame(parts)
    total = legs.sum(skipna=False)
    score = total if control else legs.min(skipna=False)
    return _ranked(
        score.where(
            valid & total.gt(0) & _available(eligible, buy_blocked_limit_up, prior)
        ),
        slots,
    )


def _alpha(price, factor):
    r = np.log(price / price.shift()).iloc[1:]
    x = factor.reindex(r.index)
    pairs = np.isfinite(r).mul(np.isfinite(x), axis=0)
    r = r.where(pairs)
    xs = pairs.mul(x, axis=0).where(pairs)
    mx, mr = xs.mean(), r.mean()
    dx = xs - mx
    d = dx.pow(2).sum()
    ok = pairs.sum().ge(ceil(0.9 * len(r))) & d.gt(1e-15)
    beta = (dx * (r - mr)).sum() / d.where(ok)
    return (len(r) * (mr - beta * mx)).where(ok)


def residual(
    price,
    amount,
    market_factor,
    eligible,
    buy_blocked_limit_up,
    prior,
    control,
    slots=4,
    window=120,
):
    p, valid = _window(price, amount, window)
    if not valid.any():
        return []
    alpha = _alpha(p, market_factor)
    momentum = np.log(p.iloc[-1] / p.iloc[0])
    valid &= (
        alpha.notna()
        & momentum.gt(0)
        & _available(eligible, buy_blocked_limit_up, prior)
    )
    return _ranked((momentum if control else alpha).where(valid), slots)


def breakout(
    price,
    amount,
    eligible,
    buy_blocked_limit_up,
    prior,
    control,
    slots=3,
    window=200,
    contraction=0.75,
):
    p, valid = _window(price, amount, window)
    if not valid.any():
        return []
    ratio = p.iloc[-1] / p.iloc[:-1].max(skipna=False)
    trailing = p.iloc[:-1]
    r = np.log(trailing / trailing.shift())
    _, ok20 = _window(trailing, amount, 20)
    _, ok60 = _window(trailing, amount, 60)
    short, long = r.tail(20).std(skipna=False), r.tail(60).std(skipna=False)
    valid &= ok20 & ok60 & ratio.ge(1) & short.notna() & long.gt(0)
    if not control:
        valid &= (short / long).le(contraction)
    return _ranked(
        ratio.where(valid & _available(eligible, buy_blocked_limit_up, prior)), slots
    )


def retention(
    price,
    amount,
    turnover_rate,
    eligible,
    buy_blocked_limit_up,
    prior,
    control,
    slots=5,
    confirmation=1.2,
    buffer=15,
):
    p, valid = _window(price, amount, 60)
    if not valid.any():
        return []
    turnover = turnover_rate.iloc[-60:]
    before = turnover.iloc[:-10].median(skipna=False)
    q = turnover.tail(10).median(skipna=False) / before.where(before.gt(0))
    momentum = np.log(p.iloc[-1] / p.iloc[0])
    known_turnover = (np.isfinite(turnover) & turnover.ge(0)).all()
    score = momentum.where(
        valid & eligible & momentum.gt(0) & known_turnover & q.notna()
    )
    rank = score.rank(method="max", ascending=False)
    renew = rank.le(buffer) & score.index.isin(prior)
    if not control:
        renew &= q.ge(confirmation)
    kept = _ranked(score.where(renew), slots)
    fill = (
        rank.le(slots)
        & _available(eligible, buy_blocked_limit_up, prior)
        & ~score.index.isin(kept)
    )
    return kept + _ranked(score.where(fill), slots - len(kept))


def decorrelation(
    price,
    amount,
    eligible,
    buy_blocked_limit_up,
    prior,
    control,
    slots=5,
    correlation=0.65,
):
    p, valid = _window(price, amount, 120)
    if not valid.any():
        return []
    _, recent = _window(p, amount, 60)
    momentum = np.log(p.iloc[-1] / p.iloc[0])
    returns = np.log(p / p.shift()).tail(60)
    valid &= recent & returns.count().ge(54) & returns.nunique().gt(1) & momentum.gt(0)
    score = momentum.where(valid & _available(eligible, buy_blocked_limit_up, prior))
    if control:
        return _ranked(score, slots)
    chosen = []
    for group in _groups(score):
        if len(group) + len(chosen) > slots:
            continue
        combined = chosen + group
        matrix = returns[combined].corr(min_periods=54)
        pairs = matrix.to_numpy()[np.tril_indices(len(combined), -1)]
        if np.all(pairs <= correlation):
            chosen = combined
            if len(chosen) == slots:
                break
    return chosen
