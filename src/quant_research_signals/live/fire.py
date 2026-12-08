"""I9A3 monthly anchor using implemented dividends and visible margin rows."""
import pandas as pd

from . import signal_payload

from ..fire_deployed import i9a3_targets


def decision(asof, *, formation_quotes=(), **inputs):
    day = pd.Timestamp(asof)
    calendar = pd.DatetimeIndex(inputs["calendar"])
    inputs["calendar"] = calendar[calendar <= day]
    if inputs["calendar"].empty:
        raise ValueError("FIRE source does not reach formation date")
    events = inputs["dividend_events"].copy()
    events["ann_date_dt"] = pd.to_datetime(events["imp_ann_date"].astype("string"), format="%Y%m%d", errors="coerce")
    inputs["dividend_events"] = events.loc[events.ann_date_dt <= day]
    targets, decisions = i9a3_targets(**inputs)
    model_day = inputs["calendar"][-1]
    latest = targets.loc[targets.formation_date == model_day]
    # The deployed model carries its last complete cross-asset observation on
    # sessions when an unallocated ETF is suspended. Orders still need fresh closes.
    if model_day < day and not set(latest.ts_code).issubset(formation_quotes):
        raise ValueError("FIRE carry lacks formation-day quotes for its target holdings")
    action = decisions.iloc[-1]
    return {"target_weights": dict(zip(latest.ts_code, latest.target_weight)),
            "metadata": {"target_model_date": model_day.date().isoformat(),
                         "latest_rebalance_date": action.formation_date.date().isoformat(),
                         "margin_veto": bool(action.margin_veto), "margin_pressure": float(action.margin_pressure)}}


def generate(asof, *, identity, **inputs):
    result = decision(asof, **inputs)
    weights, facts = result["target_weights"], result["metadata"]
    return signal_payload("bank_fire_i9a3_exdiv_reentry_margin_veto", weights, facts, identity)
