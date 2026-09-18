"""Source169 cross-industry capacity-utilization breadth development provider."""
from __future__ import annotations

import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual


EQUITY = "510300.SH"
BOND = "511260.SH"
ROLES = ("information", "fixed_breadth")
YOY_FIELDS = tuple(f"row_{row:02d}_quarter_yoy_pp" for row in range(2, 20))


def generate(base: pd.DataFrame, returns: pd.DataFrame, observed: pd.DataFrame,
             daily_source: pd.DataFrame):
    """Generate the frozen breadth overlay and information-free control targets."""
    require({EQUITY, BOND} <= set(base.columns), "capacity breadth required carrier absent")
    require(set(YOY_FIELDS) <= set(daily_source.columns), "capacity breadth fields absent")
    source = daily_source.copy()
    if "formation_date" in source.columns:
        source["formation_date"] = pd.to_datetime(source["formation_date"])
        source = source.set_index("formation_date")
    else:
        source.index = pd.to_datetime(source.index)
    require(source.index.is_unique and base.index.isin(source.index).all(),
            "capacity breadth daily source does not cover Base dates")
    returns = returns.reindex(columns=base.columns)
    observed = observed.reindex(columns=base.columns)
    outputs = {role: base.copy() * 0.0 for role in ROLES}
    receipts = []
    for date in base.index:
        b = base.loc[date].to_numpy(float)
        row = source.loc[date]
        usable = bool(row["usable"])
        values = row.loc[list(YOY_FIELDS)].to_numpy(float) if usable else np.array([])
        if usable:
            require(len(values) == 18 and np.isfinite(values).all(),
                    "capacity breadth requires all 18 admitted yoy fields")
            information_fraction = float((values > 0.0).mean())
        else:
            information_fraction = None
        risk = returns.loc[:date].tail(63)
        seen = observed.loc[:date].tail(63)
        risk_ready = bool(
            len(risk) == 63
            and np.isfinite(risk.to_numpy()).all()
            and seen.index.equals(risk.index)
            and not seen.isna().any().any()
            and bool(seen[[EQUITY, BOND]].all().all())
        )
        receipt = {
            "formation_date": date,
            "period": row.get("period"),
            "source_usable": usable,
            "publication_age_days": row.get("publication_age_days"),
            "positive_industries": int((values > 0.0).sum()) if usable else None,
            "industry_count": 18 if usable else None,
            "information_fraction": information_fraction,
            "fixed_breadth_fraction": 0.5,
            "risk_ready": risk_ready,
            "base_fallback": not usable or not risk_ready,
        }
        if receipt["base_fallback"]:
            for role in ROLES:
                outputs[role].loc[date] = b
            receipts.append(receipt)
            continue
        covariance = risk.cov().to_numpy()
        variance = lambda weights: float(weights @ covariance @ weights)
        base_variance = max(0.0, variance(b))
        receipt["base_exante_vol"] = float(np.sqrt(base_variance * 252.0))
        fractions = {"information": information_fraction, "fixed_breadth": 0.5}
        for role, fraction in fractions.items():
            raw = 0.8 * b
            gross = float(b.sum())
            raw[base.columns.get_loc(EQUITY)] += 0.2 * gross * fraction
            raw[base.columns.get_loc(BOND)] += 0.2 * gross * (1.0 - fraction)
            raw_variance = max(0.0, variance(raw))
            scale = min(1.0, np.sqrt(base_variance / raw_variance)) if raw_variance > 1e-28 else 0.0
            target = raw * scale
            require(target.min() >= -1e-12 and target.sum() <= gross + 1e-10,
                    "capacity breadth target violates long-only/gross boundary")
            require(variance(target) <= base_variance + 1e-12,
                    "capacity breadth target exceeds Base ex-ante variance")
            outputs[role].loc[date] = target
            receipt[role + "_risk_scale"] = float(scale)
            receipt[role + "_exante_vol"] = float(np.sqrt(max(0.0, variance(target)) * 252.0))
        receipts.append(receipt)
    return outputs, pd.DataFrame(receipts)


def prepare(request):
    config = request["config"]
    prepared = aer_actual.prepare(request)

    def panel(key):
        frame = pd.read_parquet(verify_ref(config[key], request["workspace"]))
        frame["trade_date"] = pd.to_datetime(frame["trade_date"])
        return frame.set_index("trade_date")

    daily = pd.read_parquet(verify_ref(config["capacity_daily_ref"], request["workspace"]))
    outputs, receipt = generate(
        prepared["targets"], panel("risk_returns_ref"), panel("observed_ref"), daily
    )
    role = config["role"]
    require(role in outputs, "unknown capacity breadth role")
    receipt["role"] = role
    receipt["information_clock"] = (
        "Latest retained-page Source169 quarter visible by Shanghai 23:59 with age 0..120 days; "
        "18 original published row_02..row_19 yoy percentage-point fields; T+1 first print. "
        "Captured-version history and immutable first vintage are not certified."
    )
    prepared.update(
        targets=outputs[role],
        details={"decisions": prepared["sessions"], "receipt": receipt},
    )
    return prepared
