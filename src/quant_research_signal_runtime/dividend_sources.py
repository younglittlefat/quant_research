"""Freeze the published source rows used by the dividend-income research lane."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import hashlib
import json
import time

import pandas as pd

from quant_research.adapters.central import CentralStore


STOCK_FIELDS = ("ts_code,end_date,ann_date,div_proc,cash_div_tax,stk_div,stk_bo_rate,"
                "stk_co_rate,record_date,ex_date,pay_date,div_listdate,imp_ann_date,base_share")
FUND_FIELDS = "ts_code,ann_date,imp_anndate,base_date,div_proc,record_date,ex_date,pay_date,div_cash"
# Positively identified domestic equity benchmarks, including broad and sector funds.
INDEX_CODES = frozenset(("000015.SH", "000922.CSI", "000300.SH", "399300.SZ", "000905.SH",
                         "399905.SZ", "000852.SH", "000016.SH", "000010.SH", "399330.SZ",
                         "399673.SZ", "000688.SH", "399986.SZ", "H30269.CSI", "930955.CSI"))
REFERENCES = {"510880.SH", "511010.SH", "510300.SH", "513100.SH"}


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def persist(path, frame):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".partial.parquet")
    frame.to_parquet(temporary, index=False)
    temporary.replace(path)


def sql_frame(con, query, args=()):
    with con.cursor() as cur:
        cur.execute(query, args)
        return pd.DataFrame.from_records(cur.fetchall(), columns=[col[0] for col in cur.description],
                                         coerce_float=True)


def fetch(query, endpoint, **params):
    for attempt in range(4):
        try:
            frame = query(endpoint, **params)
            if not isinstance(frame, pd.DataFrame):
                raise ValueError("provider did not return a table")
            return frame
        except Exception:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def capture_static(root, cutoff, query, con):
    files = {
        "stock_master": ("SELECT ts_code,name,list_date,delist_date,market FROM instrument_basic "
                         "WHERE data_type='stock' AND market IN ('主板','科创板','创业板')", ()),
        "etf_master": ("SELECT b.ts_code,b.csname,b.index_code,b.index_name,b.mgt_fee,b.list_date,"
                       "i.delist_date,b.list_status,b.etf_type FROM tushare_etf_basic b LEFT JOIN "
                       "instrument_basic i ON b.ts_code=i.ts_code AND i.data_type='etf'", ()),
        "income": ("SELECT ts_code,end_date,ann_date,f_ann_date,n_income_attr_p,comp_type FROM "
                   "stock_income_statement WHERE end_date BETWEEN '20161231' AND %s AND "
                   "RIGHT(end_date,4)='1231' AND report_type='1'", (cutoff,)),
        "balance": ("SELECT ts_code,end_date,ann_date,f_ann_date,total_share,total_assets,"
                    "total_hldr_eqy_exc_min_int FROM stock_balance_sheet WHERE end_date BETWEEN "
                    "'20161231' AND %s AND RIGHT(end_date,4)='1231' AND report_type='1'", (cutoff,)),
        "cashflow": ("SELECT ts_code,end_date,ann_date,f_ann_date,n_cashflow_act FROM stock_cashflow "
                     "WHERE end_date BETWEEN '20161231' AND %s AND RIGHT(end_date,4)='1231' AND "
                     "report_type='1'", (cutoff,)),
    }
    for key, (sql, params) in files.items():
        path = root / (key + ".parquet")
        if not path.exists():
            persist(path, sql_frame(con, sql, params))
    industry = root / "industry.parquet"
    if not industry.exists():
        table = "stock_sw_industry_membership_history"
        columns = set(sql_frame(con, "SHOW COLUMNS FROM " + table)["Field"])
        fields = ["ts_code", "l1_name", "in_date", "out_date"]
        fields.extend(c for c in ("known_at", "published_at", "vintage_id", "source_ref") if c in columns)
        persist(industry, sql_frame(con, "SELECT " + ",".join(fields) + " FROM " + table))
    calendar = root / "calendar.parquet"
    if not calendar.exists():
        chunks = [fetch(query, "trade_cal", exchange="SSE", start_date=f"{year}0101",
                        end_date=min(cutoff, f"{year}1231"), is_open="1", fields="cal_date,is_open")
                  for year in range(2016, int(cutoff[:4]) + 1)]
        dates = pd.concat(chunks).sort_values("cal_date")
        if dates.cal_date.duplicated().any() or dates.cal_date.iloc[-1] != cutoff:
            raise ValueError("incomplete or nonunique exchange calendar")
        persist(calendar, dates)
    return pd.read_parquet(calendar).cal_date.tolist()


def capture_events(root, dates, query, funds):
    # Every exchange date returns an explicit row count, including zero.
    def month(batch):
        month_id, days = batch
        dest = root / "stock_events" / (month_id + ".parquet")
        counts = dest.with_suffix(".json")
        if dest.exists() and counts.exists():
            return
        frames, receipts = [], {}
        for d in days:
            frame = fetch(query, "dividend", ex_date=d, fields=STOCK_FIELDS)
            if len(frame) >= 2000 or (len(frame) and not frame.ex_date.eq(d).all()):
                raise ValueError(f"incomplete ex-date page {d}")
            receipts[d] = len(frame)
            if len(frame):
                frames.append(frame)
        persist(dest, pd.concat(frames) if frames else pd.DataFrame(columns=STOCK_FIELDS.split(",")))
        counts.write_text(json.dumps(receipts), encoding="utf-8")
    groups = pd.Series(dates).groupby(lambda i: dates[i][:6])
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(month, [(key, list(values)) for key, values in groups]))

    def fund(code):
        dest = root / "fund_events" / (code + ".parquet")
        if not dest.exists():
            frame = fetch(query, "fund_div", ts_code=code, fields=FUND_FIELDS)
            if len(frame) >= 2000 or (len(frame) and not frame.ts_code.eq(code).all()):
                raise ValueError("incomplete fund event page " + code)
            persist(dest, frame.reindex(columns=FUND_FIELDS.split(",")))
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(fund, sorted(funds)))


def capture_formations(root, dates, funds, con):
    sessions = pd.Series(dates)
    formation_dates = sessions.groupby(sessions.str[:6]).max()
    for d in formation_dates[formation_dates >= "20191201"]:
        path = root / "monthly" / (d + ".parquet")
        if not path.exists():
            frame = sql_frame(con, "SELECT ts_code,data_type,close_price,volume FROM instrument_daily "
                              "WHERE trade_date=%s AND data_type IN ('stock','etf')", (d,))
            if frame.duplicated(["ts_code", "data_type"]).any() or len(frame) < 1000:
                raise ValueError("missing formation cross-section " + d)
            persist(path, frame)
    for code in sorted(funds):
        path = root / "holdings" / (code + ".parquet")
        if not path.exists():
            frame = sql_frame(con, "SELECT ts_code,ann_date,end_date,symbol,stk_mkv_ratio "
                              "FROM fund_portfolio_holding WHERE ts_code=%s AND ann_date<=%s",
                              (code, dates[-1]))
            persist(path, frame)


def eligible_funds(root):
    meta = pd.read_parquet(root / "etf_master.parquet")
    return set(meta.loc[meta.index_code.isin(INDEX_CODES) & meta.etf_type.eq("纯境内"), "ts_code"])


def capture_verified_formations(root, query):
    for status in ("L","D","P"):
        file = root / "stock_list" / (status+".parquet")
        if not file.exists():
            frame = fetch(query, "stock_basic", list_status=status, fields="ts_code,name,market,list_date,delist_date")
            if len(frame) >= 6000:
                raise ValueError("truncated stock master "+status)
            persist(file, frame)
    def capture(path):
        d = path.stem
        dest = root / "monthly_verified" / path.name
        if dest.exists():
            return
        parts = []
        for endpoint, kind in (("daily","stock"), ("fund_daily","etf")):
            f = fetch(query, endpoint, trade_date=d, fields="ts_code,trade_date,close,vol")
            if len(f) >= 6000 or f.empty or not f.trade_date.eq(d).all() or f.ts_code.duplicated().any():
                raise ValueError("invalid market-wide price page "+endpoint+" "+d)
            f = f.rename(columns={"close":"close_price","vol":"volume"}).assign(data_type=kind)
            parts.append(f)
        persist(dest, pd.concat(parts, ignore_index=True))
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(capture, sorted((root/"monthly").glob("*.parquet"))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--cutoff", required=True)
    parser.add_argument("--token-file", type=Path)
    parser.add_argument("--stage", choices=("static", "events", "formations","verified-formations"), required=True)
    args = parser.parse_args()
    root = args.root
    root.mkdir(parents=True, exist_ok=True)
    identity = root / "cutoff.txt"
    if identity.exists() and identity.read_text().strip() != args.cutoff:
        raise ValueError("snapshot already bound to a different cutoff")
    if not identity.exists():
        identity.write_text(args.cutoff + "\n", encoding="ascii")
    from quant_research_observatory.refresh_evidence import _provider_query
    query = _provider_query(args.token_file)
    with CentralStore().connection() as con:
        dates = capture_static(root, args.cutoff, query, con)
        if args.stage == "formations":
            capture_formations(root, dates, eligible_funds(root), con)
        if args.stage == "events":
            capture_events(root, dates, query, eligible_funds(root) | REFERENCES)
        if args.stage == "verified-formations":
            capture_verified_formations(root, query)


if __name__ == "__main__":
    main()
