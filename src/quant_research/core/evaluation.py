from __future__ import annotations

import numpy as np
import pandas as pd

from .experiment import EvidenceError


def metrics(returns: pd.Series) -> dict:
    values = np.asarray(returns, dtype=float)
    if len(values) < 2 or not np.isfinite(values).all() or (values <= -1).any():
        raise EvidenceError("evaluation", "invalid return series", observations=len(values))
    nav = np.cumprod(1+values)
    peaks = np.maximum.accumulate(np.r_[1., nav])[1:]
    vol = values.std(ddof=1)*np.sqrt(252)
    return {"annual_return": float(nav[-1]**(252/len(values))-1), "annual_volatility": float(vol),
            "max_drawdown": float(np.min(nav/peaks-1)),
            "sharpe": float(values.mean()*252/vol) if vol > 1e-14 else None,
            "total_return": float(nav[-1]-1), "sessions": int(len(values))}


def paired_metrics(candidate: pd.DataFrame | pd.Series, control: pd.DataFrame | pd.Series) -> dict:
    a = candidate if isinstance(candidate,pd.Series) else candidate.set_index('trade_date').daily_return
    b = control if isinstance(control,pd.Series) else control.set_index('trade_date').daily_return
    if not a.index.equals(b.index):
        raise EvidenceError("comparison", "unmatched account calendars")
    cm, bm = metrics(a), metrics(b)
    return {"candidate": cm, "control": bm,
            "annual_return_gap": cm["annual_return"]-bm["annual_return"],
            "volatility_increment": cm["annual_volatility"]-bm["annual_volatility"],
            "drawdown_increment": abs(cm["max_drawdown"])-abs(bm["max_drawdown"])}


def block_evidence(excess: np.ndarray, *, block=20, draws=2000, seed=1964053) -> dict:
    """Circular moving-block bootstrap; centered null, explicit temporal dependence."""
    x = np.asarray(excess, float)
    if x.ndim != 1 or len(x) < block*3 or not np.isfinite(x).all():
        raise EvidenceError("statistics", "insufficient valid dependent sample", observations=len(x))
    rng = np.random.default_rng(seed)
    means = np.empty(draws)
    for first in range(0, draws, 100):
        size = min(100, draws-first)
        starts = rng.integers(0, len(x), size=(size, int(np.ceil(len(x)/block))))
        index = (starts[..., None]+np.arange(block)) % len(x)
        sample = x[index.reshape(size, -1)[:, :len(x)]]
        means[first:first+size] = sample.mean(axis=1)
    observed = x.mean()
    return {"mean_excess_annualized": float(observed*252),
            "mean_excess_ci_low": float(np.quantile(means, .025)*252),
            "mean_excess_ci_high": float(np.quantile(means, .975)*252),
            "one_sided_p": float((1+np.sum(means-observed >= observed))/(draws+1)),
            "block_sessions": block, "bootstrap_draws": draws, "seed": seed,
            "sample_status": "historically viewed exploratory data; not independent prospective OOS"}


def holm(pvalues: list[float]) -> np.ndarray:
    p = np.asarray(pvalues, float)
    if not np.isfinite(p).all() or ((p < 0) | (p > 1)).any():
        raise EvidenceError("statistics", "invalid p values")
    order = np.argsort(p)
    out = np.empty(len(p))
    out[order] = np.minimum(1, np.maximum.accumulate(p[order]*(len(p)-np.arange(len(p)))))
    return out
