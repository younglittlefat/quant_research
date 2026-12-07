"""Source-side cash-account inputs. Freeze each quote history before replay."""
from pathlib import Path
import re
from concurrent.futures import ThreadPoolExecutor
import argparse
import json

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.markets.book import CashMarket
from .dividend_sources import fetch, persist, sql_frame


def capture_tail(root, cutoff, query):
    dates = pd.read_parquet(root / "calendar.parquet").cal_date
    for d in dates[dates > "20260908"]:
        path = root / "limits_tail" / (d + ".parquet")
        if path.exists():
            continue
        frame = fetch(query, "stk_limit", trade_date=d, fields="ts_code,trade_date,up_limit,down_limit")
        if frame.empty or len(frame) >= 5800 or not frame.trade_date.eq(d).all():
            raise ValueError("incomplete stock limit page " + d)
        persist(path, frame)
    if dates.iloc[-1] != cutoff:
        raise ValueError("cutoff mismatch")


def capture_shares(root, events, con):
    wanted = events.loc[events.base_share.isna() & events.cash_div_tax.gt(0), ["ts_code", "record_date"]]
    pairs = sorted(set(wanted.dropna().itertuples(index=False, name=None)))
    pieces = []
    for i in range(0, len(pairs), 250):
        part = pairs[i:i+250]
        placeholders = ",".join(["(%s,%s)"] * len(part))
        frame = sql_frame(con, "SELECT ts_code,trade_date AS record_date,total_share AS record_shares_10k "
                          "FROM stock_daily_basic WHERE (ts_code,trade_date) IN ("+placeholders+")",
                          [v for pair in part for v in pair])
        pieces.append(frame)
    if pieces:
        return pd.concat(pieces, ignore_index=True)
    return pd.DataFrame(columns=["ts_code", "record_date", "record_shares_10k"])


def capture_quotes(root, codes, stocks, con):
    cutoff = (root / "cutoff.txt").read_text().strip()
    for code in sorted(codes):
        path = root / "quotes" / (code + ".parquet")
        if path.exists():
            continue
        is_stock = code in stocks
        frame = sql_frame(con, "SELECT ts_code,trade_date,open_price AS open,close_price AS close,"
                          "volume,amount,pre_close,adj_factor FROM instrument_daily WHERE ts_code=%s "
                          "AND data_type=%s AND trade_date BETWEEN '20191101' AND %s ORDER BY trade_date",
                          (code, "stock" if is_stock else "etf", cutoff))
        if is_stock:
            limits = sql_frame(con, "SELECT trade_date,up_limit,down_limit FROM stk_limit WHERE "
                               "ts_code=%s AND trade_date BETWEEN '20191101' AND %s", (code, cutoff))
            frame = frame.merge(limits, how="left", on="trade_date", validate="one_to_one")
        else:
            frame["up_limit"] = frame["down_limit"] = np.nan
        persist(path, frame)
    days = root / "suspensions.parquet"
    if not days.exists():
        persist(days, sql_frame(con, "SELECT ts_code,trade_date,suspend_type,suspend_timing "
                               "FROM suspend_d WHERE trade_date BETWEEN '20191101' AND %s", (cutoff,)))


def capture_verified_quotes(root, codes, stocks, query):
    cutoff = (root/"cutoff.txt").read_text().strip()
    def history(code):
        path = root / "quotes_verified" / (code + ".parquet")
        if path.exists():
            return
        params = dict(ts_code=code, start_date="20191101", end_date=cutoff)
        ep = "daily" if code in stocks else "fund_daily"
        f = fetch(query, ep, **params, fields="ts_code,trade_date,open,close,pre_close,vol,amount")
        if len(f) >= 2000 or (len(f) and (not f.ts_code.eq(code).all() or f.trade_date.duplicated().any())):
            raise ValueError("unusable quote history "+code)
        f = f.rename(columns={"vol":"volume"})
        if code in stocks:
            limits = fetch(query, "stk_limit", **params, fields="ts_code,trade_date,up_limit,down_limit")
            if len(limits) >= 2000 or (len(limits) and not limits.ts_code.eq(code).all()):
                raise ValueError("unusable limit history "+code)
            f = f.merge(limits, how="left", on=["ts_code","trade_date"], validate="one_to_one")
        else:
            f["up_limit"] = f["down_limit"] = np.nan
        persist(path, f.sort_values("trade_date"))
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(history, sorted(codes)))


def load_market(root, codes, stock_codes, events, issues, *, opening_clock="legacy_v1"):
    dates = pd.to_datetime(pd.read_parquet(root / "calendar.parquet").cal_date)
    calendar = pd.DatetimeIndex(dates[dates >= pd.Timestamp("2019-11-01")])
    codes = sorted(codes)
    fields = ("open", "close", "pre_close", "volume", "adv20", "up_limit", "down_limit")
    arrays = {f: np.full((len(calendar), len(codes)), np.nan) for f in fields}
    susp = pd.read_parquet(root / "suspensions.parquet").query("suspend_type == 'S'").copy()
    susp["trade_date"] = pd.to_datetime(susp.trade_date)
    suspended = set()
    valuation_halts = set()
    def open_halted(timing):
        if not isinstance(timing, str) or not timing.strip():
            return True
        for hour, minute, end_hour, end_minute in re.findall(r"(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})", timing):
            if (int(hour), int(minute)) <= (9, 30) < (int(end_hour), int(end_minute)):
                return True
        return False
    open_suspensions = susp.loc[susp.suspend_timing.map(open_halted)]
    suspended.update((d,c) for d,c in open_suspensions[["trade_date","ts_code"]].itertuples(index=False,name=None)
                     if c in codes)
    tail_files = sorted((root / "limits_tail").glob("*.parquet"))
    tail = pd.concat([pd.read_parquet(p) for p in tail_files]) if tail_files else pd.DataFrame()
    tail = {c: q.set_index("trade_date") for c, q in tail[tail.ts_code.isin(codes)].groupby("ts_code")} if len(tail) else {}
    for j, code in enumerate(codes):
        f = pd.read_parquet(root / "quotes_verified" / (code + ".parquet")).set_index("trade_date")
        if code in tail:
            f.update(tail[code][["up_limit", "down_limit"]])
        f.index = pd.to_datetime(f.index)
        # Tushare stock and fund daily amount are both thousand CNY.
        f["adv20"] = (pd.to_numeric(f.amount) * 1000).rolling(20, min_periods=20).mean().shift()
        f = f.reindex(calendar)
        for name in fields:
            arrays[name][:, j] = f[name].astype(float)
        gaps = set(f.index[f.close.isna() | f.volume.fillna(0).eq(0)])
        valuation_halts.update((d, code) for d in susp.loc[susp.ts_code.eq(code), "trade_date"] if d in gaps)
    master = pd.concat([pd.read_parquet(root / (key + ".parquet"))[["ts_code", "delist_date"]]
                        for key in ("stock_master", "etf_master")]).dropna()
    delisted = {r.ts_code: pd.Timestamp(r.delist_date) for r in master.itertuples()
                if r.ts_code in codes and r.delist_date}
    for code, d in delisted.items():
        if d in calendar:
            issues.append(dict(ts_code=code, event_id=f"delisting:{code}", ex_date=str(d.date()),
                               exposure_basis="ownership_at_delisting",
                               error="terminal security disposition requires source"))
    return CashMarket(calendar, codes, set(codes) & stock_codes, arrays, events, issues,
                      suspended if opening_clock == "pre_open_v2" else suspended | valuation_halts,
                      delisted, {}, opening_clock, suspended, valuation_halts)


if __name__ == "__main__":
    from quant_research_observatory.refresh_evidence import _provider_query
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--token-file", required=True)
    a = p.parse_args()
    capture_tail(a.root, (a.root / "cutoff.txt").read_text().strip(), _provider_query(a.token_file))
