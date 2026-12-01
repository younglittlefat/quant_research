"""Frozen dividend event versions, daily quotes and their formation-time share basis."""
from bisect import bisect_right
from math import prod

import numpy as np
import pandas as pd


_STOCK_EVENT_VERSION = ["end_date", "record_date", "ex_date"]


def _effective_terms(events, day, is_stock):
    """Read only versions visible at this formation, in their record-share units."""
    if events is None:
        return {}, set()
    visible = events.loc[events.publication.lt(day) & events.ex_date.le(day)]
    if is_stock:
        visible = visible.sort_values("publication").drop_duplicates(_STOCK_EVENT_VERSION, keep="last")

    terms, unresolved = {}, set()
    for ex, rows in visible.groupby("ex_date"):
        cash = rows.cash_per_share.to_numpy(float)
        shares = rows.share_ratio.to_numpy(float)
        valid = (not rows.conflict.any() and np.isfinite(cash).all() and np.isfinite(shares).all()
                 and (cash >= 0).all() and rows.record_date.nunique() == 1
                 and rows.record_date.lt(ex).all() and len(rows) == 1)
        if valid and is_stock:
            valid = (shares >= 0).all()
        if not valid or (1 + shares[0]) <= 0:
            unresolved.add(ex)
        elif cash[0] or shares[0]:
            terms[ex] = (cash[0], shares[0])
    return terms, unresolved


def _quote_history(raw, code, calendar):
    q = pd.read_parquet(raw / "quotes_verified" / (code + ".parquet"),
                        columns=["ts_code", "trade_date", "close", "pre_close", "volume", "amount"])
    if not q.ts_code.eq(code).all() or q.trade_date.duplicated().any() or not q.trade_date.isin(calendar).all():
        raise ValueError(f"malformed frozen dividend-search quotes {code}")
    q = q.set_index("trade_date").reindex(calendar)
    # Tushare amount is in thousands of CNY. The common filter has a full 20-session window.
    amount = q.amount.where(np.isfinite(q.amount) & q.amount.gt(0)) * 1000
    close = q.close.where(np.isfinite(q.close) & q.close.gt(0) & np.isfinite(q.volume) & q.volume.gt(0))
    return close, q.pre_close, amount.rolling(20, min_periods=20).mean()


def _economic_history(close, reference, events, day, is_stock):
    terms, unresolved = _effective_terms(events, day, is_stock)
    visible_close = close.loc[:day]
    previous = visible_close.ffill().shift()
    reference = reference.loc[:day]
    tolerance = (.01 if is_stock else .001) * 1.01
    breaks = (previous - reference).abs().gt(tolerance)
    for ex in breaks.index[breaks]:
        if ex not in terms:
            unresolved.add(ex)
            continue
        cash, share_ratio = terms[ex]
        implied = (previous.at[ex] - cash) / (1 + share_ratio)
        if abs(implied - reference.at[ex]) > tolerance:
            unresolved.add(ex)

    # Prior close comes from the adjacent exchange session. An omitted session creates no return.
    recent = visible_close.iloc[-127:]
    economic = recent.copy()
    for ex in economic.index.intersection(terms):
        cash, share_ratio = terms[ex]
        economic.at[ex] = recent.at[ex] * (1 + share_ratio) + cash
    returns = economic.div(recent.shift()).sub(1)
    returns.loc[returns.index.intersection(unresolved)] = np.nan
    return returns, terms, unresolved


class PaidStockHistory:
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
