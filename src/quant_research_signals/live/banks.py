"""Equal-weight targets from a ranked, point-in-time bank roster."""
from math import isfinite
import pandas as pd

from . import signal_payload


def select(roster, asof, *, size=2):
    day = pd.Timestamp(asof)
    visible = [row for row in roster if pd.Timestamp(row["available_date"]) <= day]
    if not visible:
        raise ValueError("no visible bank roster")
    vintage = max(pd.Timestamp(row["available_date"]) for row in visible)
    rows = sorted((row for row in visible if pd.Timestamp(row["available_date"]) == vintage),
                  key=lambda row: (row["rank"], row["symbol"]))
    if len({row["symbol"] for row in rows}) != len(rows) or len(rows) < size:
        raise ValueError("incomplete or duplicate bank roster")
    return rows[:size]


def targets(selected, quotes, asof, equity, *, exposure=.95, lot=100):
    weight = exposure / len(selected)
    result = {}
    for row in selected:
        symbol = row["symbol"]
        quote = quotes[symbol]
        price = float(quote["price"])
        if pd.Timestamp(quote["trade_date"]) != pd.Timestamp(asof) or not isfinite(price) or price <= 0:
            raise ValueError(f"invalid formation close for {symbol}")
        result[symbol] = {"weight": weight, "shares": int(equity * weight / price // lot) * lot}
    return result


def generate(asof, *, identity, **inputs):
    selected = select(inputs["roster"], asof, size=inputs["size"])
    positions = targets(selected, inputs["quotes"], asof, inputs["equity"], exposure=inputs["exposure"], lot=inputs["lot"])
    weights = {symbol: row["weight"] for symbol, row in positions.items()}
    facts = {"target_shares": {symbol: row["shares"] for symbol, row in positions.items()}}
    return signal_payload("bank_income_v2_equal_weight", weights, facts, identity)


def monthly_last(as_of_date: str, open_dates: tuple[str, ...]) -> bool | None:
    signal_date = pd.Timestamp(as_of_date).strftime("%Y%m%d")
    if not signal_date or signal_date not in set(open_dates):
        return None
    signal_month = signal_date[:6]
    later_same_month = [
        item for item in open_dates if item > signal_date and item.startswith(signal_month)
    ]
    return not later_same_month


def _sorted_open_dates(open_dates: tuple[str, ...]) -> list[str]:
    return sorted({item for item in open_dates if item})


def _previous_monthly_last_from_open_dates(
    signal_date: str,
    open_dates: tuple[str, ...],
) -> str | None:
    ordered = _sorted_open_dates(open_dates)
    for candidate in reversed([item for item in ordered if item < signal_date]):
        candidate_month = candidate[:6]
        later_same_month = [
            item for item in ordered if item > candidate and item.startswith(candidate_month)
        ]
        if not later_same_month:
            return candidate
    return None


def catch_up(
    as_of_date: str,
    open_dates: tuple[str, ...],
    *,
    max_open_days: int,
) -> dict | None:
    signal_date = pd.Timestamp(as_of_date).strftime("%Y%m%d")
    ordered = _sorted_open_dates(open_dates)
    if not signal_date or signal_date not in set(ordered):
        return None
    due_date = _previous_monthly_last_from_open_dates(signal_date, tuple(ordered))
    if not due_date:
        return None
    catch_up_open_dates = [item for item in ordered if due_date < item <= signal_date]
    open_day_index = len(catch_up_open_dates)
    if open_day_index < 1 or open_day_index > max_open_days:
        return None
    return {
        "catch_up_due_date": pd.Timestamp(due_date).date().isoformat(),
        "catch_up_open_day_index": open_day_index,
        "catch_up_max_open_days": max_open_days,
        "catch_up_open_dates": [pd.Timestamp(item).date().isoformat() for item in catch_up_open_dates],
    }
