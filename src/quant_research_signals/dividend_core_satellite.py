"""Point-in-time signals for the 510880 / 515180 core and satellite study."""

from collections import defaultdict

import numpy as np
import pandas as pd


CORE = "510880.SH"
ALTERNATE = "515180.SH"
CODES = (CORE, ALTERNATE)
RULES = {
    "relative_total_return_126": "static_dual_etf",
    "downside_rms_63": "static_dual_etf",
    "paid_cash_growth_12_24": "static_dual_etf",
    "total_return_trend_10_months": "static_cash",
    "paid_yield_previous_36_months_q25": "static_cash",
}


def total_return_close(close, distributions, conversions):
    """One initial unit, plus receivables and reinvestment of confirmed payments."""
    rights = defaultdict(list)
    for event in distributions:
        rights[event["record"]].append(event)
    ratios = {event["effective"]: event["ratio"] for event in conversions}
    units = 0.
    cash = 0.
    pending = {}
    wealth = []
    for day, price in close.items():
        units *= ratios.get(day, 1.)
        for key, (ex, pay, amount) in list(pending.items()):
            if pay <= day:
                cash += amount
                del pending[key]
        if pd.notna(price):
            if not units:
                units = 1.
            units += cash / price
            cash = 0.
        amount_due = sum(amount for ex, _, amount in pending.values() if ex <= day)
        wealth.append(units * price + amount_due if pd.notna(price) else np.nan)
        for event in rights[day]:
            pending[event["id"]] = (event["ex"], event["pay"], units * event["amount"])
    return pd.Series(wealth, index=close.index, dtype=float)


def _paid(distributions, conversions, as_of, months):
    since = as_of - pd.DateOffset(months=months)
    return sum(
        event["amount"] / np.prod([split["ratio"] for split in conversions
                                   if event["record"] < split["effective"] <= as_of])
        for event in distributions if since < event["pay"] <= as_of and event["visible"] <= as_of
    )


def _higher(left, right):
    # Keep the Base on a numeric tie, including representational rounding noise.
    return bool(np.isfinite([left, right]).all() and right > left
                and not np.isclose(left, right, atol=1e-12, rtol=1e-12))


def form_signals(history):
    """Return dated choices and the observable statistics that determined them."""
    sessions = pd.DatetimeIndex(history["sessions"])
    close = pd.DataFrame(history["close"], index=sessions, dtype=float)
    coverage = {code: pd.Timestamp(value) for code, value in history["cash_history_start"].items()}
    events = {code: [] for code in CODES}
    conversions = {code: [] for code in CODES}
    for row in history["distributions"]:
        events[row["code"]].append({**row, **{key: pd.Timestamp(row[key])
                                             for key in ("visible", "record", "ex", "pay")}})
    for row in history["conversions"]:
        conversions[row["code"]].append({**row, "effective": pd.Timestamp(row["effective"])})

    total = pd.DataFrame({code: total_return_close(close[code], events[code], conversions[code])
                          for code in CODES})
    rtn = total.pct_change(fill_method=None)
    relative = (total / total.shift(126) - 1).where(rtn.rolling(126).count().eq(126))
    downside = rtn.clip(upper=0).pow(2).rolling(63).mean().pow(.5)
    months = close.groupby(close.index.to_period("M")).tail(1).index
    trend = total.loc[months, CORE].rolling(10).mean()
    paid = {code: {day: _paid(events[code], conversions[code], day, 12)
                   if day - pd.DateOffset(months=12) >= coverage[code] else np.nan
                   for day in months} for code in CODES}
    paid_yield = pd.Series(paid[CORE], dtype=float) / close.loc[months, CORE]
    prior_yield = paid_yield.shift().rolling(36).quantile(.25, interpolation="linear")

    rows = []
    for day in months:
        eligible = bool(pd.notna(close.at[day, ALTERNATE]) and
                        any(event["pay"] <= day and event["visible"] <= day for event in events[ALTERNATE]))
        growth = {}
        for code in CODES:
            recent = paid[code][day]
            earlier = _paid(events[code], conversions[code], day, 24) - recent
            enough = day - pd.DateOffset(months=24) >= coverage[code]
            growth[code] = recent / earlier - 1 if enough and recent > 0 and earlier > 0 else np.nan
        select = lambda predicate: ALTERNATE if eligible and predicate else CORE
        choices = {
            "relative_total_return_126": select(_higher(relative.at[day, CORE], relative.at[day, ALTERNATE])),
            "downside_rms_63": select(_higher(downside.at[day, ALTERNATE], downside.at[day, CORE])),
            "paid_cash_growth_12_24": select(_higher(growth[CORE], growth[ALTERNATE])),
            "total_return_trend_10_months": "cash" if _higher(total.at[day, CORE], trend.at[day]) else CORE,
            "paid_yield_previous_36_months_q25": "cash" if _higher(paid_yield.at[day], prior_yield.at[day]) else CORE,
            "static_dual_etf": select(True),
            "static_cash": "cash",
            "base": CORE,
        }
        scores = {
            "relative_total_return_126": relative.loc[day].to_dict(),
            "downside_rms_63": downside.loc[day].to_dict(),
            "paid_cash_growth_12_24": growth,
            "total_return_trend_10_months": {"close": total.at[day, CORE], "mean": trend.at[day]},
            "paid_yield_previous_36_months_q25": {"yield": paid_yield.at[day], "quartile": prior_yield.at[day]},
        }
        scores = {rule: {key: float(value) if np.isfinite(value) else None for key, value in pair.items()}
                  for rule, pair in scores.items()}
        rows.append({"formation_date": day.date().isoformat(), "alternate_eligible": eligible,
                     "choices": choices, "scores": scores})
    return rows
