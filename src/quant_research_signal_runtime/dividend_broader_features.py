"""Point-in-time formation features for the dividend lane's expanding-universe batch."""
from bisect import bisect_right
from collections import deque
from math import isfinite, prod

import numpy as np
import pandas as pd

from quant_research_signals.dividend_broader import POOL_ROLES, broader_weights
from .dividend_search_features import _effective_terms, _quote_history, _STOCK_EVENT_VERSION, _TARGET_COLUMNS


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


class _StockHistory:
    """Recalculate action adjustments only when a new version can affect this stock."""
    def __init__(self, close, reference, adv, events):
        self.close, self.adv = close, adv
        self.previous = close.shift()
        self.unadjusted = close.div(self.previous)
        last_close = close.ffill().shift()
        reset = (last_close - reference).abs().gt(.01 * 1.01)
        self.resets = {ex: (last_close.at[ex], reference.at[ex]) for ex in close.index[reset]}
        self.versions = ()
        self.events = events
        if events is not None:
            announced = pd.to_datetime(events.publication) + pd.Timedelta(days=1)
            effective = pd.to_datetime(events.ex_date)
            available = pd.concat([announced, effective], axis=1).max(axis=1).dt.strftime("%Y%m%d")
            self.events = events.loc[announced.notna() & effective.notna()].assign(
                first_visible=available).sort_values("first_visible")
            self.versions = self.events.first_visible.to_list()
        self.version_count = -1

    def advance(self, day):
        count = bisect_right(self.versions, day)
        if self.version_count == count:
            return
        self.version_count = count
        visible = self.events.iloc[:count] if count else None
        terms, unresolved = _effective_terms(visible, day, True)
        for ex, (previous, reference) in self.resets.items():
            if ex not in terms:
                unresolved.add(ex)
            else:
                cash, shares = terms[ex]
                if abs((previous - cash) / (1 + shares) - reference) > .01 * 1.01:
                    unresolved.add(ex)
        self.unknown = sorted(unresolved)
        self.splits = [(ex, 1 + shares) for ex, (_, shares) in terms.items() if shares != 0]
        gross = self.unadjusted.copy()
        for ex, (cash, shares) in terms.items():
            if ex in gross.index:
                gross.at[ex] = (self.close.at[ex] * (1 + shares) + cash) / self.previous.at[ex]
        gross.loc[gross.index.intersection(self.unknown)] = np.nan
        self.gross = gross.to_numpy()
        self.cash_rows = []
        if visible is not None:
            rows = visible.sort_values("publication").drop_duplicates(_STOCK_EVENT_VERSION, keep="last")
            for r in rows.itertuples(index=False):
                if r.cash_per_share == 0 and not r.conflict:
                    continue
                self.cash_rows.append((r.record_date, r.ex_date, r.pay_date, r.cash_per_share,
                                       r.ex_date in unresolved or r.conflict))

    def wealth(self, index):
        gross = self.gross[max(0, index - 125):index + 1]
        valid = gross[np.isfinite(gross)]
        return float(np.prod(valid)) if len(valid) >= 100 else None

    def restate(self, dated, day, value):
        if not isinstance(dated, str) or bisect_right(self.unknown, dated) < bisect_right(self.unknown, day):
            return None
        return value / prod(factor for ex, factor in self.splits if dated < ex <= day)

    def _paid_amounts(self, day, last_year):
        first_year = last_year - 2
        for record, ex, pay, cash, ambiguous in self.cash_rows:
            if not isinstance(pay, str):
                # A possibly paid entitlement without a date can belong to any subsequent year.
                if int(ex[:4]) <= last_year:
                    yield None, None
                continue
            year = int(pay[:4])
            if first_year <= year <= last_year and pay <= day:
                amount = None if ambiguous or not np.isfinite(cash) else self.restate(record, day, cash)
                yield pay, amount

    def annual_payments(self, day, last_year):
        totals = [0., 0., 0.]
        for pay, amount in self._paid_amounts(day, last_year):
            if amount is None:
                return None
            totals[last_year - int(pay[:4])] += amount
        return tuple(totals)

    def quarterly_payments(self, day, last_year):
        years = [[0.] * 4 for _ in range(3)]
        for pay, amount in self._paid_amounts(day, last_year):
            if amount is None:
                return None
            quarter = (int(pay[4:6]) - 1) // 3
            years[last_year - int(pay[:4])][quarter] += amount
        return tuple(tuple(quarters) for quarters in years)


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
            self.history[code] = _StockHistory(*_quote_history(self.raw, code, self.calendar), events)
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
