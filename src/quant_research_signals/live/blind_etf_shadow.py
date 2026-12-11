"""Frozen R105-D/R106-D scores and prospective ETF paper-account settlement."""
from copy import deepcopy
from math import floor, isfinite

import numpy as np
import pandas as pd

from . import signal_payload

DEFINITIONS = {
    "2a089478": dict(sha="2a0894783bfbc052db4ffed7a7b2de1d53faffb9ff320d1aacefcceb6aa4b425", step=10, top_k=2, cap=.5, vol=.95),
    "2c2adbc5": dict(sha="2c2adbc597d3ea139ebfa537d0b292cc462d6fcc798ccf786858b853ab963e67", step=20, top_k=1, cap=1., vol=1.),
}
ANCHOR = "2018-01-02"


def rolling_mean(x, window):
    out = np.full(x.shape, np.nan)
    out[window-1:] = np.lib.stride_tricks.sliding_window_view(x, window, axis=0).mean(axis=-1)
    return out


def scores(features, definition):
    x = features
    s = x["vol_scaled_return"]
    if definition == "2a089478":
        off = x["return_20_rank"] + x["return_60_rank"] - x["volatility_rank"] + x["drawdown_60_rank"] + rolling_mean(s, 10)
        safe = x["drawdown_60_rank"] - x["volatility_rank"] + rolling_mean(s, 20)
        result = np.where(x["volatility_percentile"] > .65, safe, np.where(x["breadth_percentile"] < .35, safe, off))
    elif definition == "2c2adbc5":
        result = np.minimum(s, s - rolling_mean(s, 20))
    else:
        raise ValueError("unknown frozen ETF definition")
    return np.where(np.isnan(result), -999., result)


def generate(asof, *, definition, features, volatility, sessions, identity):
    p = DEFINITIONS[definition]
    dates = list(sessions)
    if dates[0] != ANCHOR or dates[-1] != asof:
        raise ValueError("blind shadow requires original 2018 signal clock")
    due = (len(dates)-1) % p["step"] == 0
    weights = {}
    if due:
        score = pd.Series(scores(features, definition)[-1], index=volatility.columns)
        vol = volatility.iloc[-1]
        valid = features["can_buy"][-1] & vol.gt(0)
        if definition == "2c2adbc5":
            valid &= score.gt(0)
        rank = score.where(valid).rank(ascending=False, method="max")
        risk = (p["vol"] / (vol * np.sqrt(252))).clip(upper=1.)
        target = (risk / p["top_k"]).clip(upper=p["cap"]).where(rank <= p["top_k"], 0.)
        weights = {s: float(w) for s, w in target.items() if w > 0}
    return signal_payload("blind_etf_" + definition + "_shadow", weights, {
        "definition_sha256": p["sha"], "rebalance_due": due, "formation_session_index": len(dates)-1,
        "signal_date": asof, "target_weights": weights, "signal_origin": ANCHOR,
    }, identity)


def settle(snapshot, weights, quotes, events, day):
    """Advance one forward paper day; None targets hold, {} explicitly liquidates.

    Opening proxy: previous-close sizing, raw opening fills, 3bp brokerage
    (CNY5 minimum) plus 2bp slippage, 100-share lots, no cash interest.
    Dividend ownership is captured at record close, receivable at ex open,
    cash at pay close. Unknown share conversions stop this account explicitly.
    """
    if day <= snapshot["as_of_date"]:
        if day == snapshot["as_of_date"]:
            return snapshot
        raise ValueError("shadow settlement date moved backwards")
    result = deepcopy(snapshot)
    holdings, meta = result["holdings"], result["metadata"]
    cash = float(result["cash"])
    entitlements = meta.setdefault("dividend_entitlements", {})
    for event in events:
        key = event["ts_code"] + ":" + event["record_date"]
        if event["record_date"] == snapshot["as_of_date"] and key not in entitlements:
            entitlements[key] = dict(event, shares=holdings.get(event["ts_code"], {}).get("shares", 0), paid=False)
    for e in entitlements.values():
        if e["pay_date"] < day and not e["paid"]:
            cash += e["shares"] * e["div_cash"]
            e["paid"] = True
    receivable = sum(e["shares"] * e["div_cash"] for e in entitlements.values() if e["ex_date"] <= day and not e["paid"])
    for s, h in holdings.items():
        q = quotes[s]
        dividend = sum(e["div_cash"] for e in entitlements.values() if e["ts_code"] == s and e["ex_date"] == day)
        if abs(h["value"] / h["shares"] - dividend - q["pre_close"]) > max(.011, q["pre_close"] * .01):
            raise ValueError("shadow unresolved share conversion or prior mark: " + s)
    nav = cash + receivable + sum(h["shares"] * quotes[s]["pre_close"] for s, h in holdings.items())
    fills, rejected = [], []

    def fee(shares, price):
        gross = abs(shares) * price
        return max(5., gross * .0003) + gross * .0002

    if weights is not None:
        if any(not isfinite(w) or w < 0 for w in weights.values()) or sum(weights.values()) > 1 + 1e-12:
            raise ValueError("invalid shadow target weights")
        desired = {s: floor(nav*w / quotes[s]["pre_close"] / 100)*100
                   if quotes[s]["eligible"] else holdings.get(s, {}).get("shares", 0) for s, w in weights.items()}
        for side, symbols in (("sell", sorted(holdings)), ("buy", sorted(weights, key=lambda s: (-weights[s], s)))):
            for s in symbols:
                old = holdings.get(s, {}).get("shares", 0)
                gap = desired.get(s, 0) - old
                if side == "sell" and gap >= 0 or side == "buy" and gap <= 0:
                    continue
                q = quotes[s]
                price = q["open"]
                if not q["eligible"] or side == "buy" and price/q["pre_close"] >= 1.099 or side == "sell" and price/q["pre_close"] <= .901:
                    rejected.append(dict(symbol=s, action=side, requested=abs(gap), reason="opening_eligibility_or_limit"))
                    continue
                shares = abs(gap)
                if side == "buy":
                    shares = min(shares, floor(cash / price / 100)*100)
                    while shares > 0 and shares*price+fee(shares, price) > cash:
                        shares -= 100
                if shares == 0:
                    rejected.append(dict(symbol=s, action=side, requested=abs(gap), reason="cash_or_lot"))
                    continue
                charge = fee(shares, price)
                cash += shares*price-charge if side == "sell" else -shares*price-charge
                if side == "sell":
                    holdings[s]["shares"] -= shares
                    if not holdings[s]["shares"]:
                        del holdings[s]
                else:
                    h = holdings.setdefault(s, dict(shares=0, cost_basis=0., entry_date=day))
                    h["cost_basis"] = (h["shares"]*h["cost_basis"]+shares*price+charge)/(h["shares"]+shares)
                    h["shares"] += shares
                fills.append(dict(symbol=s, action=side, shares=shares, price=price, fee=charge))
    for event in events:
        key = event["ts_code"] + ":" + event["record_date"]
        if event["record_date"] == day and key not in entitlements:
            entitlements[key] = dict(event, shares=holdings.get(event["ts_code"], {}).get("shares", 0), paid=False)
    for e in entitlements.values():
        if e["pay_date"] <= day and not e["paid"]:
            cash += e["shares"]*e["div_cash"]
            e["paid"] = True
    receivable = sum(e["shares"]*e["div_cash"] for e in entitlements.values() if e["ex_date"] <= day and not e["paid"])
    for s, h in holdings.items():
        close = quotes[s]["close"]
        if not isfinite(close) or close <= 0:
            raise ValueError("missing shadow closing mark: " + s)
        h["value"] = h["shares"] * close
    meta.update(source="research_shadow_ledger", fills=fills, rejected=rejected, receivable_cny=receivable,
                ledger_trade_count=meta.get("ledger_trade_count", 0)+len(fills))
    result.update(as_of_date=day, cash=cash, total_value=cash+receivable+sum(h["value"] for h in holdings.values()))
    return result
