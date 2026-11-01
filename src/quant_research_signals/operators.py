"""Numerically named operators; ordering and pandas/NumPy conventions are contractual."""
import numpy as np
import pandas as pd


def covariance_sigma(weights, covariance):
    """Historical A208/A211 sqrt(max(0, w @ cov @ w)); no annualisation."""
    return float(np.sqrt(max(0., weights @ covariance @ weights)))


def cap_at_base(raw, base, covariance):
    """Independent Base cap, not the distinct common-all-roles minimum cap."""
    sigma = covariance_sigma(raw, covariance)
    base_sigma = covariance_sigma(base, covariance)
    weights = raw * (min(1., base_sigma / sigma) if sigma > 1e-14 else 0.)
    if weights.min() < -1e-12 or weights.sum() > base.sum() + 1e-10:
        raise ValueError("long-only/gross violation")
    if covariance_sigma(weights, covariance) > base_sigma + 1e-12:
        raise ValueError("exante risk exceeds Base")
    return weights


def base_overlay(base, columns, covariance, allocations):
    """80% Base + 20% Base gross allocation, then independent Base risk caps.

    Used by claims and announced-cash mechanisms. Allocation order is supplied,
    because vectorising accumulation would change historical floating arithmetic.
    """
    targets, facts = {}, {"base_exante_vol": covariance_sigma(base, covariance)*np.sqrt(252)}
    for role, allocation in allocations.items():
        raw = .8*base
        for code, fraction in allocation:
            raw[columns.get_loc(code)] += .2*base.sum()*fraction
        weights = cap_at_base(raw, base, covariance)
        targets[role] = weights
        facts[role+"_exante_vol"] = covariance_sigma(weights, covariance)*np.sqrt(252)
    return targets, facts


def risk_windows(base, returns, observed, window=63):
    """Share positional slicing across mechanisms, retaining DataFrame.cov ddof=1.

    Each window ends at its decision, never at the last evaluation date. Covariance
    is lazy: source eligibility remains the mechanism's responsibility.
    """
    aligned = returns.reindex(columns=base.columns)
    seen = observed.reindex(columns=base.columns)
    if not aligned.index.is_unique or not aligned.index.is_monotonic_increasing:
        raise ValueError("risk index must be ordered and unique")
    if not seen.index.is_unique or not seen.index.is_monotonic_increasing:
        raise ValueError("observation index must be ordered and unique")
    for date in base.index:
        right = aligned.index.searchsorted(date, side="right")
        mark_right = seen.index.searchsorted(date, side="right")
        history = aligned.iloc[max(0, right-window):right]
        marks = seen.iloc[max(0, mark_right-window):mark_right]
        yield date, history, marks


def ranked_residual(pool, value):
    """Rank, industry demean, standardise, demean X, then the original lstsq."""
    y = value.rank(pct=True) - .5
    y = y - y.groupby(pool.industry).transform("mean")
    x = pd.DataFrame({"size": np.log(pool.circ_mv), "liquidity": np.log(pool.adv20),
                      "beta": pool.beta120, "vol": pool.vol120})
    x = x.apply(lambda c: (c-c.mean())/max(c.std(), 1e-9))
    x = x-x.groupby(pool.industry).transform("mean")
    coefficients = np.linalg.lstsq(x.to_numpy(), y.to_numpy(), rcond=None)[0]
    return y-pd.Series(x.to_numpy() @ coefficients, index=pool.index)


def capped_selection(ranked, groups, count, group_cap):
    """Stable input order; no resort or reallocation of unused slots."""
    selected, counts = [], {}
    for code in ranked:
        group = groups[code]
        if counts.get(group, 0) >= group_cap:
            continue
        selected.append(code)
        counts[group] = counts.get(group, 0)+1
        if len(selected) == count:
            break
    return selected
