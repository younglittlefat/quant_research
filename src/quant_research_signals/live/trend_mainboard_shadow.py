"""Frozen Main Board selectors and next-open shadow cash settlement."""
from math import floor, fsum, isfinite

import pandas as pd

from ..dynamic_stock_r98 import recent_pullback
from ..dynamic_stock_r99 import path_pullback
from ..dynamic_stock_r102 import r102_01_turnover_contraction
from . import signal_payload


SELECTORS = {
    "ts99_01": (recent_pullback, {"pullback_q": .25}),
    "ts102_01": (r102_01_turnover_contraction, {"contraction_q": .25}),
    "ts99_04": (path_pullback, {"path_cutoff": .20}),
}


def formation(signal_date, sessions, anchor_date="2026-12-10", step=20):
    dates = pd.DatetimeIndex(pd.to_datetime(sessions))
    day, anchor = pd.Timestamp(signal_date), pd.Timestamp(anchor_date)
    if day not in dates or not dates.is_unique or not dates.is_monotonic_increasing:
        raise ValueError("shadow_calendar_missing")
    if day < anchor:
        return {"rebalance_due": False, "formation_session_index": None}
    ordinal = dates.get_loc(day) - dates.get_loc(anchor)
    return {"rebalance_due": ordinal % step == 0, "formation_session_index": ordinal}


def target_weights(panel, selector_id):
    fn, params = SELECTORS[selector_id]
    seats = fn(**panel, slots=5, **params)
    return dict.fromkeys(sorted(seats), .2)


def decision(signal_date, sessions, panel, selector_id, anchor_date="2026-12-10", step=20):
    facts = formation(signal_date, sessions, anchor_date, step)
    if facts["rebalance_due"]:
        dates = pd.DatetimeIndex(pd.to_datetime(sessions))
        expected = dates[dates <= pd.Timestamp(signal_date)][-61:]
        if len(expected) != 61 or not all(pd.DatetimeIndex(pd.to_datetime(panel[field].index)).equals(expected)
                                          for field in ("price", "circ_mv", "turnover_rate")):
            raise ValueError("shadow_panel_dates_missing")
        return target_weights(panel, selector_id), facts
    return {}, facts


def generate(asof, *, selector_id, identity, **inputs):
    weights, facts = decision(asof, selector_id=selector_id, **inputs)
    return signal_payload(f"trend_mainboard_{selector_id}_shadow", weights, facts, identity)


def settle_shadow_day(snapshot, pending_orders, open_quotes, close_quotes, dividends, as_of_date):
    day = pd.Timestamp(as_of_date).date().isoformat()
    if snapshot["as_of_date"] == day:
        return snapshot
    if snapshot["as_of_date"] > day:
        raise ValueError("shadow_snapshot_after_settlement")
    cash = float(snapshot["cash"])
    holdings = {s: dict(h) for s, h in snapshot["holdings"].items()}
    for symbol, event in dividends.items():
        if symbol in holdings:
            h = holdings[symbol]
            shares = h["shares"]
            cash += shares * event["cash_div"]
            h["shares"] += floor(shares * event["stk_div"] + 1e-9)
            h["cost_basis"] *= shares / h["shares"]
    buys, fills = [], []
    for order in sorted(pending_orders, key=lambda o: (o["action"], o["symbol"])):
        s, action = order["symbol"], order["action"].upper()
        q = open_quotes[s]
        if q["halted"]:
            continue
        price = q["open"]
        if action == "SELL":
            if price <= q["down_limit"] + 1e-4:
                continue
            h = holdings[s]
            shares = min(h["shares"], order["shares"])
            gross = shares * price * .9975
            if gross < 500:
                continue
            fee = max(5., gross * .001) + gross * .00051
            cash += gross - fee
            h["shares"] -= shares
            if not h["shares"]:
                del holdings[s]
            fills.append(dict(symbol=s, action=action, shares=shares, gross=gross, fee=fee))
        elif action == "BUY":
            if price < q["up_limit"] - 1e-4:
                buys.append((s, order["shares"] // 100, price * 1.0025))
        else:
            raise ValueError("shadow_invalid_order_side")

    def purchases(scale):
        for symbol, lots, price in buys:
            shares = floor(lots * scale) * 100
            gross = shares * price
            if gross >= 500:
                yield symbol, shares, gross, max(5., gross * .001) + gross * .00001

    def cost(scale):
        return fsum(gross + fee for _, _, gross, fee in purchases(scale))

    scale = 1.
    if cost(scale) > cash:
        lo, hi = 0., 1.
        for _ in range(56):
            mid = (lo + hi) / 2
            if cost(mid) <= cash:
                lo = mid
            else:
                hi = mid
        scale = lo
    for s, shares, gross, fee in purchases(scale):
        h = holdings.setdefault(s, dict(shares=0, cost_basis=0., entry_date=day))
        h["cost_basis"] = (h["shares"] * h["cost_basis"] + gross + fee) / (h["shares"] + shares)
        h["shares"] += shares
        cash -= gross + fee
        fills.append(dict(symbol=s, action="BUY", shares=shares, gross=gross, fee=fee))
    for s, h in holdings.items():
        price = close_quotes.get(s)
        if price is None and open_quotes.get(s, {}).get("halted") and isfinite(h.get("value", 0.)) and h.get("value", 0.) > 0:
            continue
        if price is None or not isfinite(price) or price <= 0:
            raise ValueError(f"shadow_close_missing {s}")
        h["value"] = h["shares"] * price
    meta = snapshot["metadata"]
    return dict(as_of_date=day, cash=cash, holdings=holdings, total_value=cash + fsum(
        h["value"] for h in holdings.values()), metadata={**meta, "source": "research_shadow_ledger",
        "ledger_trade_count": meta["ledger_trade_count"] + len(fills), "fills": fills})
