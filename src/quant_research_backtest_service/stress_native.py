"""Deterministic execution omissions against independent, empty-start native accounts."""
from collections import Counter
from datetime import date
from math import isfinite

import numpy as np
import pandas as pd

from quant_research.core.evaluation import metrics


def risk(daily):
    if not len(daily) or not daily.trade_date.is_monotonic_increasing or daily.trade_date.duplicated().any():
        raise ValueError("invalid stress calendar")
    values = metrics(daily.daily_return)
    result = {k: values[k] for k in ("annual_return", "annual_volatility", "max_drawdown", "total_return", "sessions")}
    if not all(isfinite(v) for v in result.values()):
        raise ValueError("non-finite stress metrics")
    return result


def adverse_window(daily, length=20):
    """A realized contiguous loss window; it requires no execution model."""
    if len(daily) < length:
        return {"status": "unavailable", "reason": "fewer than 20 account sessions"}
    logs = np.log1p(daily.daily_return.to_numpy())
    sums = np.convolve(logs, np.ones(length), mode="valid")
    first = int(np.argmin(sums))
    return {"status": "available", "sessions": length,
            "start": str(_day(daily.trade_date.iloc[first])),
            "end": str(_day(daily.trade_date.iloc[first + length - 1])),
            "total_return": float(np.expm1(sums[first]))}


def gaps(stressed, normal):
    return {k: stressed[k] - normal[k] for k in ("annual_return", "annual_volatility", "max_drawdown")}


def concentration(daily, pnl):
    """Accept attribution only when every session reconciles, including funded withdrawals."""
    dates = pd.DatetimeIndex(daily.trade_date)
    values = pnl.loc[:, ["trade_date", "ts_code", "pnl_contribution_cny"]].copy()
    values["trade_date"] = pd.to_datetime(values.trade_date)
    amount = values.pnl_contribution_cny
    if (not values.trade_date.isin(dates).all() or values.ts_code.isna().any()
            or not np.isfinite(amount.to_numpy(dtype=float)).all()):
        raise ValueError("invalid instrument attribution")
    total = values.groupby("trade_date").pnl_contribution_cny.sum().reindex(dates, fill_value=0.)
    r = daily.daily_return.to_numpy()
    expected = (daily.nav_cny.to_numpy() + daily.get("withdrawal_cny", 0.)) / (1 + r) * r
    if not np.allclose(total, expected, rtol=0, atol=1e-5):
        raise ValueError("instrument attribution does not reconcile to account PnL")
    annual = {}
    for year in dates.year.unique():
        amounts = values.loc[values.trade_date.dt.year == year].groupby("ts_code").pnl_contribution_cny.sum()
        positive = amounts[amounts > 0].sort_values(ascending=False, kind="stable")
        absolute = float(amounts.abs().sum())
        annual[str(year)] = dict(top_profitable_instrument=str(positive.index[0]) if len(positive) else None,
                                 share_of_positive_pnl=float(positive.iloc[0] / positive.sum()) if len(positive) else None,
                                 positive_pnl=float(positive.sum()), net_pnl=float(amounts.sum()),
                                 largest_absolute_share=float(amounts.abs().max() / absolute) if absolute else None)
    result = {"status": "available", "years": annual}
    if dates[0] == pd.Timestamp("2020-01-02"):
        from quant_research.core.lookahead_diagnostics import c2_concentration
        result["C2"] = c2_concentration(pnl_table=values)
    return result


def sector_concentration(daily, positions, membership, stocks):
    """Match frozen day-effective membership, retaining ambiguous and unknown exposures."""
    pnl = positions[["trade_date", "ts_code", "pnl_contribution_cny"]].copy().reset_index(drop=True)
    dates = pd.to_datetime(pnl.trade_date).dt.strftime("%Y%m%d")
    sector = pd.Series("unclassified", index=pnl.index)
    sector.loc[~pnl.ts_code.isin(stocks)] = "fund_no_lookthrough"
    intervals = membership.loc[membership.ts_code.isin(set(pnl.ts_code) & stocks)]
    for code, rows in intervals.groupby("ts_code"):
        held = pnl.index[pnl.ts_code.eq(code)]
        stamp = dates.loc[held]
        for r in rows.itertuples():
            valid = stamp.ge(r.in_date)
            if pd.notna(r.out_date):
                valid &= stamp.lt(r.out_date)
            idx = valid.index[valid]
            prior = sector.loc[idx]
            sector.loc[idx] = np.where(prior.isin(["unclassified", r.l1_name]), r.l1_name, "ambiguous")
    result = concentration(daily, pnl.assign(ts_code=sector))
    if "C2" in result:
        sector_stats = result.pop("C2")
        result.update(top_sector_share=sector_stats["top_asset_share"], sector_hhi=sector_stats["hhi"])
    for year in result["years"].values():
        year["top_profitable_group"] = year.pop("top_profitable_instrument")
    result["unclassified_or_ambiguous_rows"] = int(sector.isin(["unclassified", "ambiguous"]).sum())
    return result


def _day(value):
    return value.date() if isinstance(value, pd.Timestamp) else date.fromisoformat(str(value))


def _spread(items):
    """First, middle and last opportunity in chronological order, without duplicates."""
    return [items[i] for i in sorted({0, (len(items)-1)//2, len(items)-1})] if items else []


def execution_samples(daily, fills, replay, on_error):
    normal = risk(daily)
    fills = sorted((_day(day), str(code), bool(buy)) for day, code, buy in fills)
    if not fills:
        return {"status": "no_fills", "normal": normal, "samples": []}
    buy_days = {}
    buys = Counter()
    for day, code, buy in fills:
        if buy:
            buy_days.setdefault(day, (day, code))
            buys[code] += 1
    chosen_buys = set(_spread(list(buy_days.values())))
    days = set(_spread(sorted({day for day, _, _ in fills})))
    cases = [("miss_rebalances", [d.isoformat() for d in sorted(days)], lambda d, c, buy: d in days)]
    if chosen_buys:
        code = min(buys, key=lambda c: (-buys[c], c))
        cases += [("miss_buys", [[d.isoformat(), c] for d, c in sorted(chosen_buys)],
                   lambda d, c, buy: buy and (d, c) in chosen_buys),
                  ("omit_instrument", [code], lambda d, c, buy: buy and c == code)]
    samples = []
    for name, selected, omit in cases:
        intents = set()
        def fault(day, symbol, buy):
            day = _day(day)
            if omit(day, symbol, buy):
                intents.add((day, symbol, buy))
                return True
            return False
        try:
            stressed_daily = replay(fault)
            if not pd.DatetimeIndex(stressed_daily.trade_date).equals(pd.DatetimeIndex(daily.trade_date)):
                raise ValueError("fault replay calendar differs")
            stressed = risk(stressed_daily)
            effective = {(d,c,b) for d,c,b in fills if omit(d,c,b)} & intents
            row = {"status": "available", "metrics": stressed, "delta": gaps(stressed, normal),
                   "suppressed_intents": len(intents), "baseline_fills_with_suppressed_intent": len(effective)}
        except Exception as exc:
            row = on_error(exc)
        samples.append({"case": name, "selection": selected, **row})
    return {"status": "available" if all(x["status"] == "available" for x in samples) else "partial",
            "normal": normal, "samples": samples}


def listed_daily(book, capital):
    nav = np.asarray([float(row["nav"]) for row in book.daily])
    return pd.DataFrame({"trade_date": pd.to_datetime([row["day"] for row in book.daily]),
                         "nav_cny": nav, "daily_return": nav / np.r_[float(capital), nav[:-1]] - 1})


def listed_pnl(book):
    # Currency is that of the account. Settlement and dividend payment transfer balances
    # already recognized at execution/ex-date and do not enter economic PnL twice.
    values = Counter()
    for row in book.positions:
        values[(row["day"], row["instrument_id"])] += row["market_value"]
    economic = {"fill", "trade_fee", "dividend_entitlement", "withholding_liability", "deferred_tax_accrual"}
    events = Counter()
    for row in book.journal:
        if row["type"] in economic:
            events[(row["day"], row["instrument_id"])] += row["amount"]
    previous = {}
    records = []
    by_day = {}
    for (day, code), value in values.items():
        by_day.setdefault(day, {})[code] = value
    event_codes = {}
    for day, code in events:
        event_codes.setdefault(day, set()).add(code)
    for row in book.daily:
        day = row["day"]
        current = by_day.get(day, {})
        for code in current.keys() | previous.keys() | event_codes.get(day, set()):
            change = current.get(code, 0) - previous.get(code, 0) + events[day, code]
            records.append((day, code, float(change)))
        previous = current
    return pd.DataFrame(records, columns=["trade_date", "ts_code", "pnl_contribution_cny"])

