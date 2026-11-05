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


def common_risk_cap(raw, base, covariance, *, zero_vol_scale=0., gross_limit=None):
    """All roles share min(Base risk, every raw role risk), in role order."""
    base_sigma = covariance_sigma(base, covariance)
    cap = min([base_sigma]+[covariance_sigma(w, covariance) for w in raw.values()])
    targets = {}
    facts = {'base_exante_vol': base_sigma*np.sqrt(252), 'common_exante_vol': cap*np.sqrt(252)}
    for role, weights in raw.items():
        vol = covariance_sigma(weights, covariance)
        w = weights*(min(1., cap/vol) if vol > 1e-14 else zero_vol_scale)
        limit = base.sum() if gross_limit is None else gross_limit
        if w.min() < -1e-12 or w.sum() > limit+1e-10:
            raise ValueError('long-only/gross violation')
        if covariance_sigma(w, covariance) > base_sigma+1e-12:
            raise ValueError('exante risk exceeds Base')
        targets[role] = w
        facts[role+'_exante_vol'] = covariance_sigma(w, covariance)*np.sqrt(252)
    return targets, facts


def absolute_risk_cap(weights, returns, day):
    """Original 63-observation annualised .045 risk target; no renormalisation."""
    history = returns.loc[:day, weights.index].tail(63)
    if len(history) != 63 or not history.notna().all().all():
        raise ValueError('risk history incomplete')
    covariance = history.cov().to_numpy()*252
    risk = covariance_sigma(weights.to_numpy(), covariance)
    return weights*min(1., .045/risk) if risk else weights*0.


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
    seen = aligned if observed is returns else observed.reindex(columns=base.columns)
    if not aligned.index.is_unique or not aligned.index.is_monotonic_increasing:
        raise ValueError("risk index must be ordered and unique")
    if not seen.index.is_unique or not seen.index.is_monotonic_increasing:
        raise ValueError("observation index must be ordered and unique")
    rights = aligned.index.searchsorted(base.index, side="right")
    mark_rights = rights if seen is aligned else seen.index.searchsorted(base.index, side="right")
    for date, right, mark_right in zip(base.index, rights, mark_rights):
        history = aligned.iloc[max(0, right-window):right]
        marks = history if seen is aligned else seen.iloc[max(0, mark_right-window):mark_right]
        yield date, history, marks


def complete_risk_window(history, observed, required_codes):
    return (len(history) == 63 and np.isfinite(history.to_numpy()).all()
            and observed.index.equals(history.index) and not pd.isna(observed.to_numpy()).any()
            and bool(observed[list(required_codes)].to_numpy().all()))


def shared_daily_result(outputs, receipts, values, scope):
    from quant_research_signals.model import Calculation
    receipt = pd.DataFrame(receipts)
    return Calculation(outputs, values['base'].index, {role: receipt.copy() for role in outputs},
                       values.get('implementation', {}), {'scope': scope})


def ranked_residual(pool, value, *, axes=('size', 'liquidity', 'beta', 'vol')):
    """Rank, industry demean, standardise, demean X, then the original lstsq."""
    y = value.rank(pct=True) - .5
    y = y - y.groupby(pool.industry).transform("mean")
    x = pd.DataFrame({"size": np.log(pool.circ_mv), "liquidity": np.log(pool.adv20),
                      "beta": pool.beta120, "vol": pool.vol120})
    x = x[list(axes)]
    x = x.apply(lambda c: (c-c.mean())/max(c.std(), 1e-9))
    x = x-x.groupby(pool.industry).transform("mean")
    coefficients = np.linalg.lstsq(x.to_numpy(), y.to_numpy(), rcond=None)[0]
    return y-pd.Series(x.to_numpy() @ coefficients, index=pool.index)


def capped_selection(ranked, groups, count, group_cap):
    """Stable input order; no resort or reallocation of unused slots."""
    selected, counts = [], {}
    for code in ranked:
        group = groups[code]
        limit = group_cap[group] if isinstance(group_cap, dict) else group_cap
        if counts.get(group, 0) >= limit:
            continue
        selected.append(code)
        counts[group] = counts.get(group, 0)+1
        if len(selected) == count:
            break
    return selected


def panel_at_rows(panel, rows):
    """Exact label lookup in row order, including missing carriers, without a Python cell loop."""
    dates = panel.index.get_indexer(rows.formation_date)
    codes = panel.columns.get_indexer(rows.ts_code)
    valid = (dates >= 0) & (codes >= 0)
    result = np.full(len(rows), np.nan)
    result[valid] = panel.to_numpy()[dates[valid], codes[valid]]
    return result
