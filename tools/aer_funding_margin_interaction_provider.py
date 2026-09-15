"""AER216 funding-pressure x margin-deleveraging interaction provider."""
from __future__ import annotations

import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require
from quant_research.lanes import aer_actual, aer_correlation, etf


BOND = "511260.SH"
ROLES = ("information", "funding_only")


def trailing_rank(series: pd.Series, observations: int = 63) -> pd.Series:
    """Causal percentile rank of the current value within a fixed trailing window."""
    def rank(values):
        if len(values) != observations or not np.isfinite(values).all():
            return np.nan
        return float((values <= values[-1]).sum() / observations)
    return series.rolling(observations, min_periods=observations).apply(rank, raw=True)


def source_signals(snapshot, calendar: pd.DatetimeIndex) -> pd.DataFrame:
    shibor = etf.align_available(snapshot.table("shibor"), calendar, "rate_on")
    margin = etf.align_available(snapshot.table("margin"), calendar, "rzye")
    require((margin.dropna() > 0).all(), "AER216 margin balance must be positive")
    funding_change = shibor.diff(5)
    margin_contraction = -np.log(margin).diff(20)
    funding_rank = trailing_rank(funding_change)
    contraction_rank = trailing_rank(margin_contraction)
    return pd.DataFrame({
        "funding_change_5": funding_change,
        "margin_contraction_20": margin_contraction,
        "funding_rank_63": funding_rank,
        "margin_contraction_rank_63": contraction_rank,
        "information_overlay": .25 * funding_rank * contraction_rank,
        "funding_only_overlay": .25 * funding_rank * .5,
    }, index=calendar)


def _risk_returns(snapshot) -> pd.DataFrame:
    quotes = snapshot.table("etf_quotes").copy()
    quotes.trade_date = pd.to_datetime(quotes.trade_date)
    total = quotes.pivot(index="trade_date", columns="ts_code", values="total_return_index").sort_index()
    return aer_correlation.complete_base_risk_returns(snapshot, total.pct_change(fill_method=None))


def cap_exposed_risk(base_weights: np.ndarray, raw_by_role: dict[str, np.ndarray],
                     risk: pd.DataFrame, columns: pd.Index):
    """Cap only the union of actually exposed assets; missing exposed risk falls back."""
    weights = [base_weights, *raw_by_role.values()]
    active = np.any(np.vstack(weights) > 1e-14, axis=0)
    sample = risk.loc[:, active]
    ready = len(sample) == 63 and active.any() and np.isfinite(sample.to_numpy()).all()
    if not ready:
        return {role: base_weights.copy() for role in raw_by_role}, {
            "risk_ready": False,
            "risk_active_assets": list(columns[active]),
            "base_exante_vol": None,
        }
    covariance = sample.cov().to_numpy()
    sigma = lambda value: float(np.sqrt(max(0., value[active] @ covariance @ value[active])))
    base_vol = sigma(base_weights)
    capped = {}
    receipt = {"risk_ready": True, "risk_active_assets": list(columns[active]),
               "base_exante_vol": base_vol * np.sqrt(252)}
    for role, raw in raw_by_role.items():
        raw_vol = sigma(raw)
        scale = min(1., base_vol / raw_vol) if raw_vol > 1e-14 else 0.
        value = raw * scale
        require(value.min() >= -1e-12 and value.sum() <= base_weights.sum() + 1e-10,
                "AER216 gross or long-only constraint failed")
        require(sigma(value) <= base_vol + 1e-12,
                "AER216 ex-ante risk exceeds Base")
        capped[role] = value
        receipt[role + "_exante_vol"] = sigma(value) * np.sqrt(252)
        receipt[role + "_risk_scale"] = scale
    return capped, receipt


def generate(base: pd.DataFrame, snapshot):
    require(BOND in base.columns, "AER216 required government-bond carrier absent")
    signal = source_signals(snapshot, pd.DatetimeIndex(sorted(snapshot.table("etf_quotes").trade_date.unique())))
    signal = signal.reindex(base.index)
    returns = _risk_returns(snapshot).reindex(columns=base.columns)
    outputs = {role: base.copy() * 0. for role in ROLES}
    receipts = []
    for date in base.index:
        b = base.loc[date].to_numpy(float)
        risk = returns.loc[:date].tail(63)
        row = {"formation_date": date, **signal.loc[date].to_dict()}
        source_ready = bool(np.isfinite(signal.loc[date]).all())
        row["source_ready"] = source_ready
        if not source_ready:
            row.update(risk_ready=False, risk_active_assets=[], base_fallback=True)
            for role in ROLES:
                outputs[role].loc[date] = b
            receipts.append(row)
            continue
        raw_by_role = {}
        for role in ROLES:
            overlay = float(row[role + "_overlay"])
            raw = (1. - overlay) * b
            raw[base.columns.get_loc(BOND)] += overlay * b.sum()
            raw_by_role[role] = raw
        capped, risk_receipt = cap_exposed_risk(b, raw_by_role, risk, base.columns)
        row.update(risk_receipt)
        row["base_fallback"] = not row["risk_ready"]
        for role, weights in capped.items():
            outputs[role].loc[date] = weights
        receipts.append(row)
    return outputs, pd.DataFrame(receipts)


def prepare(request):
    prepared = aer_actual.prepare(request)
    outputs, receipt = generate(prepared["targets"], prepared["adapter"].snapshot)
    role = request["config"]["role"]
    require(role in outputs, "unknown AER216 interaction role")
    receipt["role"] = role
    receipt["information_clock"] = (
        "Latest admitted SHIBOR and aggregate margin rows available by 23:59 "
        "Asia/Shanghai; trailing 5/20 trading-day changes and causal 63-trading-day ranks; "
        "T+1 first print. Current retained vintage only; no production qualification."
    )
    prepared.update(targets=outputs[role], details={
        "decisions": prepared["sessions"],
        "receipt": receipt,
    })
    return prepared
