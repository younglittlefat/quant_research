"""Assemble the frozen dividend-search inputs as each formation becomes visible."""

from collections import deque
from math import isfinite, prod
from statistics import median

import numpy as np
import pandas as pd

from quant_research_signals.dividend_search import BASE, POOL_ROLES, search_weights


_TARGET_COLUMNS = ("formation_date", "role", "ts_code", "target_weight", "priority")
_STOCK_EVENT_VERSION = ["end_date", "record_date", "ex_date"]
_ANNUAL_FIELDS = {"income": ["n_income_attr_p", "comp_type"],
                  "balance": ["total_assets"], "cashflow": ["n_cashflow_act"]}


def _statement_conflicts(raw):
    timelines = []
    for name, columns in _ANNUAL_FIELDS.items():
        stat = pd.read_parquet(raw / (name + ".parquet"),
                               columns=["ts_code", "end_date", "ann_date", "f_ann_date", *columns])
        stat["available"] = np.maximum(stat.ann_date.fillna(""), stat.f_ann_date.fillna(""))
        stat = stat[stat.available.ne("")]
        conflict = stat.groupby(["ts_code", "end_date", "available"])[columns].nunique(
            dropna=False).gt(1).any(axis=1)
        affected = conflict[conflict].droplevel("available").index
        relevant = conflict.loc[conflict.droplevel("available").index.isin(affected)]
        timelines.append({key: versions.droplevel([0, 1])
                          for key, versions in relevant.groupby(level=[0, 1])})
    return timelines


def _surplus(row, code, day, conflicts):
    if row is None or row.comp_type != "1":
        return np.nan
    key = (code, row.end_date)
    for timeline in conflicts:
        if key in timeline:
            versions = timeline[key]
            visible = versions[versions.index < day]
            if len(visible) and visible.iloc[-1]:
                return np.nan
    payout, income, cash, assets = row.payout, row.n_income_attr_p, row.n_cashflow_act, row.total_assets
    if not (np.isfinite([payout, income, cash, assets]).all() and payout > 0 and assets > 0
            and income >= payout and cash >= payout):
        return np.nan
    return (min(income, cash) - payout) / assets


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


def _history_medians(past, code, terms, unresolved):
    split_factors = {ex: 1 + shares for ex, (_, shares) in terms.items() if shares != 0}
    last_unknown = max(unresolved, default="")
    yields, payouts = [], []
    for day, panel in past:
        if day < last_unknown or code not in panel.index:
            continue
        price, cash_yield = panel.loc[code]
        if np.isfinite(price) and np.isfinite(cash_yield) and price > 0 and cash_yield > 0:
            yields.append(cash_yield)
            payouts.append(price * cash_yield / prod(factor for ex, factor in split_factors.items() if day < ex))
    if len(yields) < 6:
        return np.nan, np.nan
    return median(yields), median(payouts)


def _risk_scores(returns, base):
    recent = returns.iloc[-63:].dropna()
    downside = np.sqrt(recent.clip(upper=0).pow(2).mean()) if len(recent) >= 20 else np.nan
    paired = pd.concat([returns.iloc[-126:-21], base.iloc[-126:-21]], axis=1).dropna()
    strength = np.nan
    if len(paired) >= 40:
        stock_wealth, base_wealth = paired.add(1).prod()
        if base_wealth > 0 and isfinite(base_wealth) and isfinite(stock_wealth):
            strength = stock_wealth / base_wealth - 1
    return downside, strength


class SearchFormations:
    """Collect the candidate and control targets from the original PIT formation stream."""

    def __init__(self, raw, stock, fund):
        calendar = pd.read_parquet(raw / "calendar.parquet", columns=["cal_date"]).cal_date
        self.calendar = pd.Index(calendar[calendar.ge("20191101")], name="trade_date")
        if self.calendar.has_duplicates or not self.calendar.is_monotonic_increasing:
            raise ValueError("nonunique or unsorted frozen dividend-search calendar")
        self.raw = raw
        self.stock = stock.assign(publication=stock.imp_ann_date, cash_per_share=stock.cash_div_tax,
                                  share_ratio=stock.stk_div).groupby("ts_code", sort=False)
        self.fund = fund.loc[fund.ts_code.eq(BASE)]
        self.conflicts = _statement_conflicts(raw)
        self.quotes = {}
        self.past = deque(maxlen=24)
        self.previous_dss05 = ()
        self.records = []

    def _quotes(self, code):
        if code not in self.quotes:
            self.quotes[code] = _quote_history(self.raw, code, self.calendar)
        return self.quotes[code]

    def observe(self, day, sp, financial, targets):
        """Use this day's stock panel and positive prior-role assignments only."""
        if day not in self.calendar or (self.past and day <= self.past[-1][0]):
            raise ValueError("dividend-search formations must follow the unique exchange calendar in order")
        if sp.index.has_duplicates or financial.index.has_duplicates:
            raise ValueError("duplicate stock or latest annual statement in dividend formation")
        pool = sorted({code for role in POOL_ROLES for code, weight in targets[role].items() if weight > 0})
        if not sp.index.isin(pool).sum() == len(pool):
            raise ValueError("a contemporaneous dividend-search stock is absent from the input panel")

        base_close, base_reference, _ = self._quotes(BASE)
        base_returns, _, _ = _economic_history(base_close, base_reference, self.fund, day, False)
        rows = []
        for code, data in sp.loc[pool].iterrows():
            close, reference, adv = self._quotes(code)
            if pd.notna(close.at[day]) and close.at[day] != data.price:
                raise ValueError(f"inconsistent frozen dividend-search formation close {day} {code}")
            source = self.stock.get_group(code) if code in self.stock.groups else None
            returns, terms, unresolved = _economic_history(close, reference, source, day, True)
            past_yield, past_dps = _history_medians(self.past, code, terms, unresolved)
            annual = financial.loc[code] if code in financial.index else None
            downside, strength = _risk_scores(returns, base_returns)
            rows.append(dict(code=code, sector=data.sector, price=data.price, yield_ttm=data.yield_ttm,
                             stable_yield=data.stable_yield, adv20=adv.at[day], downside_rms=downside,
                             prior_yield_median=past_yield, prior_paid_dps_median=past_dps,
                             surplus_on_assets=_surplus(annual, code, day, self.conflicts),
                             relative_strength=strength))

        picks = search_weights(rows, self.previous_dss05)
        self.previous_dss05 = tuple(code for code in picks["DSS05"] if code != BASE)
        self.past.append((day, sp[["price", "yield_ttm"]].copy()))
        for role, weights in picks.items():
            self.records.extend((day, role, code, weight, priority)
                                for priority, (code, weight) in enumerate(weights.items()))

    def targets(self):
        return pd.DataFrame.from_records(self.records, columns=_TARGET_COLUMNS)
