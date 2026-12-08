"""Frozen AER228 gold/bond covariance overlay."""
from typing import Any

import numpy as np
import pandas as pd

from . import signal_payload

GOLD = "518880.SH"
BOND = "511260.SH"
SOURCE_CODES = frozenset((
    "159980.SZ", "512400.SH", BOND, "512800.SH", "512880.SH",
    "159919.SZ", "515210.SH", "511010.SH", GOLD,
))
RISK_CODES = tuple(sorted((
    "159828.SZ", "159915.SZ", "159919.SZ", "159920.SZ", "159922.SZ",
    "159928.SZ", "159929.SZ", "159980.SZ", "159981.SZ", "159985.SZ",
    "510050.SH", "510180.SH", "510300.SH", "510500.SH", "510880.SH",
    "510900.SH", "511010.SH", "511260.SH", "512000.SH", "512010.SH",
    "512100.SH", "512170.SH", "512200.SH", "512400.SH", "512480.SH",
    "512660.SH", "512690.SH", "512700.SH", "512800.SH", "512810.SH",
    "512880.SH", "513000.SH", "513100.SH", "513500.SH", "513520.SH",
    "513600.SH", "515000.SH", "515060.SH", "515210.SH", "515220.SH",
    "518800.SH", "518880.SH", "588000.SH", "159930.SZ",
)))
RISK_WINDOW = 63


def _panel(value, name):
    frame = value.copy()
    if "trade_date" in frame.columns:
        frame = frame.set_index("trade_date")
    frame.index = pd.to_datetime(frame.index)
    if frame.index.has_duplicates or not frame.index.is_monotonic_increasing:
        raise ValueError(f"{name} has duplicate or unordered dates")
    if set(frame.columns) != set(RISK_CODES):
        raise ValueError(f"{name} must contain the frozen 44 carriers exactly")
    return frame


def target_from_panels(
    signal_date: str,
    base_weights: dict[str, float],
    risk_returns: pd.DataFrame,
    observed: pd.DataFrame,
) -> tuple[dict[str, float], dict[str, Any]]:
    """Return the original information-role target and formation facts."""
    day = pd.Timestamp(signal_date)
    if day.time() != pd.Timestamp(day.date()).time():
        raise ValueError("signal_date must be a date")
    if not isinstance(base_weights, dict) or not set(base_weights) <= set(RISK_CODES):
        raise ValueError("actual Top1 Base is invalid or outside the frozen 44 carriers")
    b = np.array([float(base_weights.get(code, 0.0)) for code in RISK_CODES])
    gross = float(b.sum())
    if not np.isfinite(b).all() or (b < 0).any() or gross > 1 + 1e-9:
        raise ValueError("invalid actual Top1 Base weights")
    base = {code: float(weight) for code, weight in zip(RISK_CODES, b) if weight > 0}
    returns = _panel(risk_returns, "risk_returns")
    seen_panel = _panel(observed, "observed")
    if not returns.index.equals(seen_panel.index):
        raise ValueError("risk return and observation dates differ")
    if not all(pd.api.types.is_bool_dtype(dtype) for dtype in seen_panel.dtypes):
        raise ValueError("observed panel must contain boolean mask columns")
    if day not in returns.index or day not in seen_panel.index:
        raise ValueError("T-close risk panels are absent; cannot make a daily decision")
    risk = returns.loc[:day].tail(RISK_WINDOW).reindex(columns=RISK_CODES)
    needed = SOURCE_CODES | set(base)
    seen = seen_panel.reindex(index=risk.index, columns=sorted(needed)).fillna(False)
    ready = (len(risk) == RISK_WINDOW and np.isfinite(risk.to_numpy(dtype=float)).all()
             and bool(seen.all().all()))
    meta: dict[str, Any] = {
        "candidate_id": "AER228-05", "formation_date": day.date().isoformat(),
        "rebalance_due": True,
        "risk_ready": bool(ready), "base_fallback": not ready, "base_gross": gross,
        "risk_window": RISK_WINDOW, "risk_carriers": len(RISK_CODES),
        "return_basis": "corporate_action_total_return_index_pct_change",
        "required_observed_codes": sorted(needed),
    }
    if not ready:
        return base, meta

    cov_gold_bond = float(risk.loc[:, [GOLD, BOND]].cov().loc[GOLD, BOND])
    diversifying = cov_gold_bond < 0
    raw = {GOLD: 0.5, BOND: 0.5} if diversifying else {BOND: 1.0}
    cov = risk.cov().to_numpy()
    ceiling = max(0.0, float(b @ cov @ b))
    w = np.zeros(len(b))
    for code, weight in raw.items():
        w[RISK_CODES.index(code)] = gross * weight
    variance = max(0.0, float(w @ cov @ w))
    factor = min(1.0, np.sqrt(ceiling / variance)) if variance > 1e-28 else 0.0
    target = w * factor
    if (not np.isfinite(target).all() or target.min() < 0
            or target.sum() > gross + 1e-10
            or float(target @ cov @ target) > ceiling + 1e-12):
        raise ValueError("AER228-05 allocation violates the Base covariance cap")
    meta.update({
        "gold_bond_covariance63": cov_gold_bond,
        "diversifying": bool(diversifying),
        "selected": "gold_bond_half" if diversifying else BOND,
        "base_variance": ceiling,
        "information_scale": float(factor),
        "information_variance": float(target @ cov @ target),
        "information_gross": float(target.sum()),
    })
    return {code: float(weight) for code, weight in zip(RISK_CODES, target) if weight > 0}, meta


def generate(asof, *, identity, **inputs):
    weights, facts = target_from_panels(asof, **inputs)
    return signal_payload("aer228_05_gold_bond", weights, facts, identity)
