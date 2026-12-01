"""Point-in-time formation features for the dividend lane's expanding-universe batch."""
from collections import deque
from math import isfinite

import numpy as np
import pandas as pd

from quant_research_signals.dividend_broader import POOL_ROLES, broader_weights
from .dividend_paid_history import PaidStockHistory, _quote_history
from .dividend_search_features import _TARGET_COLUMNS


class _Statements:
    """Consume disclosed versions in time order, including ambiguous later versions."""
    def __init__(self, table, fields):
        table = table.copy()
        table["available"] = np.maximum(table.ann_date.fillna(""), table.f_ann_date.fillna(""))
        keys = ["available", "ts_code", "end_date"]
        table = table.loc[table.available.ne("") & table.end_date.str.endswith("1231")]
        versions = table.groupby(keys, sort=True)[fields]
        values = versions.first()
        values.loc[versions.nunique(dropna=False).gt(1).any(axis=1)] = None
        self.rows = values.reset_index().itertuples(index=False, name=None)
        self.next = next(self.rows, None)
        self.visible = {}

    def advance(self, day):
        while self.next is not None and self.next[0] < day:
            _, code, end, *values = self.next
            self.visible[(code, end)] = values
            self.next = next(self.rows, None)


def equity_ratios(code, end, day, company, balance):
    if not isinstance(end, str) or not end.endswith("1231") or end >= day:
        return None
    if pd.Timestamp(end) < pd.Timestamp(day) - pd.DateOffset(months=18):
        return None
    previous = str(int(end[:4]) - 1) + "1231"
    result = []
    for period in (end, previous):
        if company.get((code, period)) != ["1"]:
            return None
        amounts = balance.get((code, period))
        if amounts is None or not all(pd.notna(x) and isfinite(x) and x > 0 for x in amounts):
            return None
        equity, assets = amounts
        result.append(equity / assets)
    return tuple(result)


class PaidStockFormations:
    """The frozen four-role, 24-formation pool with same-day source checks."""
    def __init__(self, raw, stock):
        self.raw = raw
        calendar = pd.read_parquet(raw / "calendar.parquet", columns=["cal_date"]).cal_date
        self.calendar = pd.Index(calendar[calendar.ge("20191101")], name="trade_date")
        if self.calendar.has_duplicates or not self.calendar.is_monotonic_increasing:
            raise ValueError("invalid dividend-search calendar")
        self.events = stock.assign(publication=stock.imp_ann_date, cash_per_share=stock.cash_div_tax,
                                   share_ratio=stock.stk_div).groupby("ts_code", sort=False)
        self.history = {}
        self.pool = deque(maxlen=24)
        self.records = []

    def stock(self, code):
        if code not in self.history:
            events = self.events.get_group(code) if code in self.events.groups else None
            self.history[code] = PaidStockHistory(*_quote_history(self.raw, code, self.calendar), events)
        return self.history[code]

    def eligible(self, day, sp, targets, named=()):
        if sp.index.has_duplicates:
            raise ValueError("duplicate dividend-search panel rows")
        names = {code for role in POOL_ROLES for code, weight in targets[role].items() if weight > 0}
        self.pool.append(names)
        pool = set.union(*self.pool).union(named).intersection(sp.index)
        index = self.calendar.get_loc(day)
        for r in sp.loc[sorted(pool)].itertuples():
            if not (pd.notna(r.yield_ttm) and r.yield_ttm > 0 and r.price > 0
                    and pd.notna(r.sector) and r.sector not in ("", "未知")):
                continue
            code = r.Index
            history = self.stock(code)
            close, adv = history.close.iat[index], history.adv.iat[index]
            if pd.notna(close) and close != r.price:
                raise ValueError(f"inconsistent dividend-search close for {code} on {day}")
            if not np.isfinite(adv) or adv < 5_000_000:
                continue
            if pd.isna(close):
                raise ValueError(f"eligible monthly price lacks a daily close for {code} on {day}")
            history.advance(day)
            yield r, history, adv

    def collect(self, day, weights):
        for role, selections in weights.items():
            for priority, (code, value) in enumerate(selections.items()):
                self.records.append((day, role, code, value, priority))

    def targets(self):
        return pd.DataFrame.from_records(self.records, columns=_TARGET_COLUMNS)


class BroaderFormations(PaidStockFormations):
    def __init__(self, raw, stock, fund):
        super().__init__(raw, stock)
        dates = ["ts_code", "end_date", "ann_date", "f_ann_date"]
        self.company = _Statements(pd.read_parquet(raw / "income.parquet", columns=[*dates, "comp_type"]), ["comp_type"])
        amounts = ["total_hldr_eqy_exc_min_int", "total_assets"]
        self.balance = _Statements(pd.read_parquet(raw / "balance.parquet", columns=[*dates, *amounts]), amounts)
        self.state = None

    def observe(self, day, sp, financial, targets):
        if financial.index.has_duplicates:
            raise ValueError("duplicate dividend-search panel rows")
        self.company.advance(day)
        self.balance.advance(day)
        index = self.calendar.get_loc(day)
        last_year = (pd.Timestamp(day) + pd.Timedelta(days=1)).year - 1
        rows = []
        for r, history, adv in self.eligible(day, sp, targets):
            code = r.Index
            period = financial.at[code, "end_date"] if code in financial.index else None
            rows.append(dict(code=code, sector=r.sector, price=r.price, yield_ttm=r.yield_ttm,
                             stable_yield=r.stable_yield, adv20=adv, trailing_wealth=history.wealth(index),
                             dps_by_year=history.annual_payments(day, last_year),
                             equity_ratios=equity_ratios(code, period, day, self.company.visible, self.balance.visible)))
        def restated_entry_dps(code, entry, amount):
            return self.history[code].restate(entry, day, amount)

        weights, self.state = broader_weights(day, rows, self.state, restated_entry_dps=restated_entry_dps)
        self.collect(day, weights)
