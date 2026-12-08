"""Formation calendar and allocation for T43 opening."""
import numpy as np
import pandas as pd

from . import signal_payload

SYMBOLS = ("510300.SH", "159920.SZ", "513520.SH", "518880.SH", "159980.SZ", "159981.SZ", "159985.SZ")

def formation(signal_date, sessions):
    dates = pd.DatetimeIndex(pd.to_datetime(sessions))
    day = pd.Timestamp(signal_date)
    dates = dates[(dates >= "2020-01-02") & (dates <= day)]
    if dates.empty or dates[0] != pd.Timestamp("2020-01-02") or dates[-1] != day or not dates.is_unique or not dates.is_monotonic_increasing:
        raise ValueError("invalid T43 formation calendar")
    ordinal = len(dates) - 1
    return {"contract_id": "T43-CROSSASSET-opening", "rebalance_due": ordinal % 20 == 0,
            "formation_session_index": ordinal, "last_formation_date": dates[ordinal - ordinal % 20].strftime("%Y%m%d")}


def target_weights(prices):
    """Apply the frozen T-close formula to the last 253 actual exchange sessions."""
    prices = prices.loc[:, list(SYMBOLS)].tail(253)
    if len(prices) != 253 or not prices.index.is_unique or not prices.index.is_monotonic_increasing:
        raise ValueError("T43 needs 253 ordered, distinct sessions")
    if not (np.isfinite(prices) & prices.gt(0)).all().all():
        raise ValueError("T43 ETF history incomplete")
    returns = prices.pct_change(fill_method=None).tail(63)
    momentum = prices.iloc[-1] / prices.iloc[0] - 1
    volatility = returns.rolling(63, min_periods=63).std().iloc[-1] * np.sqrt(252)
    eligible = volatility.index[volatility.gt(0) & momentum.gt(0)]
    if eligible.empty:
        return {}
    inverse = 1 / volatility.loc[eligible]
    raw = (inverse / inverse.sum()).clip(upper=.25) * .75
    covariance = returns[eligible].cov().to_numpy() * 252
    risk = np.sqrt(max(0., raw.to_numpy() @ covariance @ raw.to_numpy()))
    weights = raw * min(1., .045 / risk) if risk else raw * 0.
    return {symbol: float(weight) for symbol, weight in weights.items() if weight > 0}



def decision(signal_date, sessions, prices):
    metadata = formation(signal_date, sessions)
    if not metadata["rebalance_due"]:
        return {}, metadata
    dates = pd.DatetimeIndex(pd.to_datetime(sessions))
    dates = dates[dates <= pd.Timestamp(signal_date)][-253:]
    return target_weights(prices.set_axis(pd.to_datetime(prices.index)).reindex(dates)), metadata


def generate(asof, *, identity, **inputs):
    weights, facts = decision(asof, **inputs)
    return signal_payload("t43_crossasset_opening", weights, facts, identity)
