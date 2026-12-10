"""Quantize verified session-level evaluator observations before crossing the MCP boundary."""
import json
from hashlib import sha256
import re

import numpy as np
import pandas as pd

from .schema import FeedbackReport, HORIZONS, PREDICTIONS, REGIMES, require

FRICTION = ("commission_tax", "slippage", "limit_rejection", "halt_fraction", "t1_retention")
STYLE = ("size_rank", "volatility_rank", "momentum_rank", "value_rank", "cluster_hhi")
IC = tuple(f"rank_ic_{h}" for h in HORIZONS)
DIAGNOSTICS = FRICTION + STYLE + IC + ("turnover", "holding_hhi", "top5_weight", "monotonicity", "neighbor_delta")
RETURNS = ("net", "gross", "base", "double_cost", "delayed")
BUCKETS = tuple(f"{r}_{b}" for r in REGIMES for b in ("low", "mid", "high"))
METRICS = set(DIAGNOSTICS + BUCKETS) | {
    "excess_sharpe", "excess_gross_sharpe", "excess_cagr_band", "excess_max_dd", "excess_dd_duration_frac", "underwater_1_5",
    "underwater_6_20", "underwater_21_plus", "holding_p25", "holding_p50", "holding_p75",
    "double_cost_delta", "delay_delta"}
LEAK = re.compile(r"\b(?:19|20)\d{2}[-/]\d{1,2}[-/]\d{1,2}\b|\b\d{6,8}\b|\b[A-Z]{1,6}\.(?:SH|SZ|HK|US)\b|N\s*\(\s*t\s*\)", re.I)


def future_ranks(daily):
    require(not (daily < -1).any().any(), "INVALID_DIAGNOSTIC")
    wipeout = daily.eq(-1)
    logs = np.log1p(daily.mask(wipeout, 0))
    out = {}
    for h in HORIZONS:
        growth = logs.rolling(h).sum()
        future = growth.mask(growth.notna() & wipeout.rolling(h).max().eq(1), -np.inf).shift(-h)
        values = future.rank(axis=1).to_numpy()
        values.flags.writeable = False
        out[h] = values
    return out


def rank_ic(scores, asset_returns, entities, *, cache=None):
    """Spearman IC pairs scores at t with compounded verified returns over (t,t+h]."""
    require(set(asset_returns) == set(entities), "INVALID_DIAGNOSTIC")
    if isinstance(asset_returns, pd.DataFrame) and tuple(asset_returns) == tuple(entities):
        daily = asset_returns
    else:
        daily = pd.DataFrame({e: asset_returns[e] for e in entities})
    require(daily.shape == scores.shape, "INVALID_DIAGNOSTIC")
    identity = (tuple(entities), daily.shape, sha256(np.ascontiguousarray(daily, dtype=float)).digest()) if cache is not None else None
    if cache is not None and cache.get("ic_key") == identity:
        forward = cache["future_ranks"]
    else:
        forward = future_ranks(daily)
        if cache is not None:
            cache["ic_key"], cache["future_ranks"] = identity, forward
    if not np.isfinite(scores).all():
        # A partially observed score can discard an asset after the return
        # ranks have been assigned. Keep pandas' paired reduction order.
        x = pd.DataFrame(np.asarray(scores))
        return {f"rank_ic_{h}": x.where(~np.isnan(y)).rank(axis=1).corrwith(
                pd.DataFrame(y), axis=1).to_numpy() for h, y in forward.items()}
    order = np.argsort(scores, axis=1, kind="stable")
    sorted_scores = np.take_along_axis(scores, order, axis=1)
    ties = sorted_scores[:, 1:] == sorted_scores[:, :-1]
    cols = np.arange(scores.shape[1], dtype=np.int32)
    first = np.maximum.accumulate(np.where(np.pad(ties, ((0,0),(1,0))), 0, cols), axis=1)
    last = np.minimum.accumulate(np.where(np.pad(ties, ((0,0),(0,1))), cols[-1], cols)[:, ::-1], axis=1)[:, ::-1]
    out = {}
    for h, raw in forward.items():
        require(raw.shape == scores.shape, "INVALID_DIAGNOSTIC")
        y = np.take_along_axis(raw, order, axis=1)
        valid = ~np.isnan(y)
        cumulative = np.cumsum(valid, axis=1, dtype=np.int32)
        # Average rank of the observable members of each tied score group.
        left = np.take_along_axis(cumulative - valid, first, axis=1)
        right = np.take_along_axis(cumulative, last, axis=1)
        count = cumulative[:, -1:]
        center = (count + 1) * .5
        x = np.where(valid, (left + right + 1)*.5 - center, 0.)
        y = np.where(valid, y - center, 0.)
        divisor = count[:, 0] - 1
        with np.errstate(invalid="ignore", divide="ignore"):
            sx = np.sqrt((x*x).sum(axis=1) / divisor)
            sy = np.sqrt((y*y).sum(axis=1) / divisor)
            out[f"rank_ic_{h}"] = (x*y).sum(axis=1) / (divisor * sx * sy)
    return out


BOUNDED = {"excess_dd_duration_frac": (.05, .90),
           **{key: (0., .90) for key in ("underwater_1_5", "underwater_6_20", "underwater_21_plus")},
           **{key: (1., 120.) for key in ("holding_p25", "holding_p50", "holding_p75")}}


def quantum(key):
    if key.startswith("holding_p"):
        return 1
    if key in ("excess_cagr_band", "limit_rejection", "halt_fraction", "t1_retention") or key in BOUNDED:
        return .05
    if key.endswith("sharpe"):
        return .1
    return .0001 if key in ("commission_tax", "slippage") else .01


def public_report(body):
    require(isinstance(body, dict), "FEEDBACK_LEAK")
    def number(value):
        return type(value) in (float, int) and np.isfinite(value) and not (value == 0 and np.signbit(value))
    valid = body in ({"status": "valid"}, {"threshold": "pass"}, {"threshold": "fail"})
    if set(body) == {"metrics", "prediction_hit"} and type(body["prediction_hit"]) is bool:
        metrics = body["metrics"]
        valid = isinstance(metrics, dict) and METRICS - {"value_rank", "size_rank"} <= metrics.keys() <= METRICS
        if valid:
            for key, values in metrics.items():
                # [estimate, lower CI, upper CI]; CAGR adds its upper band edge.
                if (not isinstance(values, list) or len(values) != (4 if key == "excess_cagr_band" else 3)
                        or not all(number(v) and round(round(v/quantum(key))*quantum(key), 4) == v
                                   and (key not in BOUNDED or BOUNDED[key][0] <= v <= BOUNDED[key][1])
                                   for v in values)):
                    valid = False
                    break
    require(valid, "FEEDBACK_LEAK")
    encoded = json.dumps(body, allow_nan=False, separators=(",", ":"))
    require(not LEAK.search(encoded), "FEEDBACK_LEAK")
    return FeedbackReport(encoded)


def sharpe(x):
    require(x.ndim == 1 and len(x) >= 2 and np.isfinite(x).all() and np.ptp(x) > 0, "UNDEFINED_SHARPE")
    return float(x.mean() / x.std(ddof=1) * np.sqrt(252))


def active_sharpe(active):
    if np.ptp(active):
        return sharpe(active)
    return 0. if active[0] == 0 else np.nan


def threshold_report(net, threshold, noise_scale, rng, *, cash_gate=False):
    require(np.isfinite(threshold) and np.isfinite(noise_scale) and noise_scale > 0, "INVALID_THRESHOLD")
    net = np.asarray(net, dtype=float)
    if cash_gate and net.ndim == 1 and len(net) >= 2 and (net == 0).all():
        return public_report({"threshold": "fail"})
    passed = sharpe(net) >= threshold + rng.laplace(scale=noise_scale)
    return public_report({"threshold": "pass" if passed else "fail"})


def feedback(data, prediction, seed, *, value_certified=False, cash_gate=False):
    """Daily verified inputs share the session axis. Holding ages may have multiple seats per day."""
    require(prediction in PREDICTIONS, "INVALID_PREDICTION")
    diagnostics = tuple(k for k in DIAGNOSTICS if (k != "value_rank" or value_certified)
                        and (k != "size_rank" or k in data))
    columns = RETURNS + diagnostics + REGIMES + ("holding_age",)
    require(all(k in data for k in columns), "MISSING_DIAGNOSTIC")
    a = {k: np.asarray(data[k], dtype=float) for k in columns}
    n = len(a["net"])
    for k, v in a.items():
        require(v.ndim in ((1, 2) if k == "holding_age" else (1,)) and len(v) == n
                and not np.isinf(v).any(), "INVALID_DIAGNOSTIC")
        if k in RETURNS:
            require(np.isfinite(v).all() and np.all(v > -1), "INVALID_RETURN")
        if k in REGIMES:
            require(np.all((v >= 0) & (v <= 1)), "INVALID_PIT_PERCENTILE")
    if cash_gate:
        # Only score diagnostics can be undefined for constant/one-seat scores.
        # Preserve missing-value reduction otherwise; never mask malformed returns.
        for k in (*IC, "monotonicity"):
            a[k] = np.where(np.isnan(a[k]), 0., a[k])
    buckets = {r: np.minimum((a[r]*3).astype(int), 2) for r in REGIMES}
    excess = a["net"] - a["base"]
    ages = a["holding_age"]
    if ages.ndim == 2:
        held = ~np.isnan(ages)
        rows, cols = np.nonzero(held)
        counts = held.sum(axis=1)
        offsets = counts.cumsum() - counts
        seats = np.full((n, counts.max(initial=1)), np.nan)
        seats[rows, np.arange(len(rows)) - offsets[rows]] = ages[rows, cols]
        a["holding_age"] = seats

    def summarize(ix):
        # Each row is one unchanged chronological resample. Reduce only along its session axis.
        active = excess[ix]
        log_growth = np.log1p(np.maximum(active, -.9999))
        log_nav = log_growth.cumsum(axis=1)
        peak = np.maximum.accumulate(np.maximum(0., log_nav), axis=1)
        dd = -np.expm1(log_nav - peak)
        edges = np.diff(np.pad(dd > 0, ((0, 0), (1, 1))).astype(np.int8), axis=1)
        rows, starts = np.nonzero(edges == 1)
        lengths = np.nonzero(edges == -1)[1] - starts
        duration = np.zeros(len(ix), dtype=int)
        np.maximum.at(duration, rows, lengths)

        def sharpes(values):
            variable = np.ptp(values, axis=1) != 0
            result = np.where(values[:, 0] == 0, 0., np.nan)
            sample = values[variable]
            result[variable] = sample.mean(axis=1) / sample.std(axis=1, ddof=1) * np.sqrt(252)
            return result

        with np.errstate(invalid="ignore"):
            out = {k: np.nanmean(a[k][ix], axis=1) for k in diagnostics}
            for r, bucket in buckets.items():
                labels = bucket[ix]
                for i, label in enumerate(("low", "mid", "high")):
                    # Preserve NumPy's pairwise reduction of each compact selected group.
                    out[f"{r}_{label}"] = np.array([252 * row[mask].mean() if mask.any() else np.nan
                                                    for row, mask in zip(active, labels == i)])
        out["turnover"] *= 252
        net = a["net"][ix]
        out.update(excess_sharpe=sharpes(active), excess_gross_sharpe=sharpes(a["gross"][ix] - a["base"][ix]),
                   excess_cagr_band=np.expm1(252 * log_growth.mean(axis=1)), excess_max_dd=dd.max(axis=1),
                   excess_dd_duration_frac=duration/n, double_cost_delta=252*(a["double_cost"][ix]-net).mean(axis=1),
                   delay_delta=252*(a["delayed"][ix]-net).mean(axis=1))
        for k, valid in zip(("underwater_1_5", "underwater_6_20", "underwater_21_plus"),
                            (lengths <= 5, (lengths > 5) & (lengths <= 20), lengths > 20)):
            out[k] = np.bincount(rows[valid], weights=lengths[valid], minlength=len(ix))/n
        ages = a["holding_age"][ix].reshape(len(ix), -1)
        if cash_gate:
            ages = ages.copy()
            ages[np.isnan(ages).all(axis=1), 0] = 1.
        for q, values in zip((25, 50, 75), np.nanpercentile(ages, [25, 50, 75], axis=1)):
            out[f"holding_p{q}"] = values
        return out

    rng = np.random.default_rng(seed)
    block = min(20, max(1, n//3))
    starts = np.stack([rng.integers(n, size=(n+block-1)//block) for _ in range(128)])
    samples = ((starts[:, :, None] + np.arange(block)) % n).reshape(128, -1)[:, :n]
    indices = np.vstack((np.arange(n), samples))
    # Bound the temporary 3-D seat buffer for larger custom constructions.
    chunk = max(1, min(32, 2**20 // a["holding_age"].size))
    batches = [summarize(indices[i:i+chunk]) for i in range(0, len(indices), chunk)]
    result = {}
    for k in batches[0]:
        values = np.concatenate([batch[k] for batch in batches])
        estimate = values[0]
        require(np.isfinite(estimate), "INSUFFICIENT_DIAGNOSTIC")
        lo, hi = np.nanquantile(values[1:], [.025, .975])
        step = quantum(k)
        if k == "excess_cagr_band":
            band = np.floor(estimate/.05)*.05
            result[k] = [round(float(v), 2) for v in (band, band+.05, np.floor(lo/.05)*.05, np.ceil(hi/.05)*.05)]
        else:
            result[k] = [round(float(np.rint(v/step)*step), 4) for v in (estimate, lo, hi)]
        if k in BOUNDED:
            lower, upper = BOUNDED[k]
            result[k] = [min(upper, max(lower, v)) for v in result[k]]
        result[k] = [0.0 if v == 0 else v for v in result[k]]
    regime, direction = prediction.split(":")
    diff = result[f"{regime}_high"][0] - result[f"{regime}_low"][0]
    return public_report({"metrics": result, "prediction_hit": bool(diff > 0 if direction == "high>low" else diff < 0)})
