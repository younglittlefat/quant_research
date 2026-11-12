from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json

import numpy as np
import pandas as pd

from quant_research.markets.book import CashMarket
from .storage import Snapshot, read_json
from .storage import content_cache
from quant_research.core.experiment import EvidenceError


def load_fire_market(snapshot: Snapshot) -> CashMarket:
    cache = content_cache('market')
    if cache is None:
        obj = read_json(snapshot.root/'market.json')
        with np.load(snapshot.root/'quotes.npz', allow_pickle=False) as loaded:
            arrays = {name: loaded[name] for name in loaded.files}
    else:
        raw_market = (snapshot.root/'market.json').read_bytes()
        raw_quotes = (snapshot.root/'quotes.npz').read_bytes()
        key = (sha256(raw_market).hexdigest(), sha256(raw_quotes).hexdigest(), snapshot.identity)
        found = cache.get(key) if cache else None
        if found is None:
            obj = json.loads(raw_market.decode('utf-8'))
            with np.load(BytesIO(raw_quotes), allow_pickle=False) as loaded:
                arrays = {}
                for name in loaded.files:
                    values = loaded[name]
                    # Decode one matrix at a time: never retain a second full
                    # market while freezing its non-writeable bytes backing.
                    order = 'F' if values.flags.f_contiguous and not values.flags.c_contiguous else 'C'
                    arrays[name] = np.frombuffer(values.tobytes(order=order), dtype=values.dtype).reshape(
                        values.shape, order=order)
                    del values
            cache.put(key, (obj, arrays), sum(a.nbytes for a in arrays.values()) + len(raw_market)*4)
        else:
            obj, arrays = found
        obj = deepcopy(obj)
        arrays = dict(arrays)
    actions = obj["actions"]
    for event in actions:
        for name in ("record_date", "ex_date", "pay_date", "pay_session", "share_available_date"):
            event[name] = pd.Timestamp(event[name])
    return CashMarket(pd.DatetimeIndex(obj["calendar"]), obj["codes"], set(obj["stocks"]), arrays, actions,
                      obj["action_issues"], {(pd.Timestamp(d), c) for d, c in obj["suspensions"]},
                      {k: pd.Timestamp(v) for k, v in obj["delisted"].items()}, {k: pd.Timestamp(v) for k, v in obj["pauses"].items()})


def stock_actions(raw: pd.DataFrame, calendar, codes: set[str]):
    """Normalize exact fiscal-event versions; missing amounts never become zero."""
    f = raw[raw.ts_code.isin(codes) & raw.div_proc.eq("实施")].copy()
    for name in ("record_date", "ex_date", "pay_date", "div_listdate", "ann_date", "imp_ann_date"):
        f[name] = pd.to_datetime(f[name], errors="coerce")
    f = f[f.ex_date.between(calendar.min(), calendar.max())]
    numeric = ["cash_div_tax", "stk_div", "stk_bo_rate", "stk_co_rate"]
    for name in numeric:
        f[name] = pd.to_numeric(f[name], errors="coerce")
    events, issues = [], []
    identity = ["ts_code", "end_date", "record_date", "ex_date"]
    fields = numeric+["pay_date", "div_listdate"]
    # Per group and field: the count of distinct non-missing values and the first of them in row
    # order, which is what dropna().unique() gave group by group (EP-3).
    grouped = f.groupby(identity, dropna=False, sort=False)[fields]
    distinct, first = grouped.nunique(), grouped.first()
    if not distinct.index.equals(first.index):
        raise RuntimeError("fiscal-event groups differ between aggregations")
    for key, counts, firsts in zip(distinct.index, distinct.to_numpy().tolist(), first.itertuples(index=False)):
        code, fiscal, record, ex = key
        eid = ":".join(map(str, key))
        try:
            values = {}
            for name, count, value in zip(fields, counts, firsts):
                if count > 1:
                    raise ValueError("conflicting native fiscal-event field "+name)
                values[name] = value if count else np.nan
            cash, ratio, bonus, transfer = (float(values[c]) for c in numeric)
            if not np.isfinite(cash) or not np.isfinite(ratio) or cash < 0 or ratio < 0:
                raise ValueError("missing or invalid native distribution amount")
            if not cash and not ratio:
                continue
            if ratio:
                if not np.isfinite(bonus) and np.isfinite(transfer):
                    bonus = ratio-transfer
                if not np.isfinite(transfer) and np.isfinite(bonus):
                    transfer = ratio-bonus
                if not np.isfinite(bonus+transfer) or min(bonus, transfer) < -1e-8 or abs(bonus+transfer-ratio) > 1e-5:
                    raise ValueError("taxable bonus and capital-transfer split unavailable")
            else:
                bonus = 0.
            pay = pd.Timestamp(values["pay_date"]) if cash else ex
            listing = pd.Timestamp(values["div_listdate"]) if ratio else ex
            if pd.isna(record) or pd.isna(ex) or pd.isna(pay) or not record < ex <= pay or (ratio and (pd.isna(listing) or listing < ex)):
                raise ValueError("unresolved corporate-action chronology")
            at = calendar.searchsorted(pay)
            pay_session = calendar[at] if at < len(calendar) else pay
            events.append({"event_id": eid, "ts_code": code, "record_date": record, "ex_date": ex, "pay_date": pay,
                           "pay_session": pay_session, "cash_per_share": cash, "share_ratio": ratio,
                           "share_available_date": listing, "taxable_bonus_per_share": bonus})
        except (ValueError, TypeError) as exc:
            issues.append({"event_id": eid, "ts_code": code, "record_date": str(record), "ex_date": str(ex), "error": str(exc)})
    if events:
        normalized = pd.DataFrame(events)
        economic_key = ['ts_code', 'record_date', 'ex_date', 'pay_date', 'cash_per_share', 'share_ratio']
        duplicate = normalized.duplicated(economic_key, keep=False)
        if duplicate.any():
            raise EvidenceError('corporate_action', 'same holder entitlement repeated across fiscal identities; adjudicate source first',
                                events=normalized.loc[duplicate, ['event_id', *economic_key]].to_dict('records'))
    return events, issues


def load_stock_market(snapshot: Snapshot) -> CashMarket:
    q = snapshot.table("quotes")
    if "quote_supplement" in snapshot.manifest["entries"]:
        q = pd.concat([q, snapshot.table("quote_supplement")], ignore_index=True)
    q = q.copy()
    q["trade_date"] = pd.to_datetime(q.trade_date)
    if q.duplicated(["trade_date", "ts_code"]).any():
        raise ValueError("Overlapping quote snapshots")
    calendar = pd.DatetimeIndex(sorted(q.trade_date.unique()))
    codes = sorted(q.ts_code.unique())
    # The same session x instrument grids the per-field pivot and reindex gave, filled by position.
    rows, columns = calendar.get_indexer(q.trade_date), pd.Index(codes).get_indexer(q.ts_code)
    arrays = {}
    for field in ("open", "close", "pre_close", "volume", "adv20", "up_limit", "down_limit"):
        values = np.full((len(calendar), len(codes)), np.nan)
        values[rows, columns] = q[field].to_numpy(float)
        arrays[field] = values
    actions, issues = stock_actions(snapshot.table("dividend"), calendar, set(codes))
    suspended = {(r.trade_date, r.ts_code) for r in q[q.is_suspended.astype(bool)].itertuples()}
    return CashMarket(calendar, codes, set(codes), arrays, actions, issues, suspended, {}, {})


def add_government_funds(stocks:CashMarket, fire:CashMarket) -> CashMarket:
    funds=['511010.SH','511260.SH']
    index=fire.calendar.get_indexer(stocks.calendar)
    valid=index>=0
    arrays={}
    for name,values in stocks.arrays.items():
        extra=np.full((len(index),len(funds)),np.nan)
        extra[valid]=fire.arrays[name][np.ix_(index[valid],[fire.code_index[c] for c in funds])]
        arrays[name]=np.column_stack([values,extra])
    return CashMarket(stocks.calendar,stocks.codes+funds,stocks.stocks,arrays,
                      stocks.actions+[r for r in fire.actions if r['ts_code'] in funds],stocks.action_issues,
                      stocks.suspensions|{v for v in fire.suspensions if v[1] in funds},stocks.delisted,stocks.pauses)
