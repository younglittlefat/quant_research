"""Resolve U's point-in-time fiscal payout coverage and lagged rotation anchors."""
from math import isfinite

import numpy as np
import pandas as pd

from quant_research_signals.dividend_calendar_income import _is_date
from quant_research_signals.dividend_cash_coverage import ROLES, IncomeSecurity, cash_coverage_weights, coverage
from quant_research_signals.dividend_leader_confirmation import leader_confirmation_weights
from quant_research_signals.dividend_profit_leaders import profit_leader_weights
from quant_research_signals.dividend_sleeve_leadership import _network_protection, paired_windows
from .dividend_broader_features import _Statements
from .dividend_features import paid_panel
from .dividend_sleeve_leadership_features import LaggedDividendSleeveFormations


_EVENT = ["ts_code", "end_date", "record_date", "ex_date"]
_EXCLUDED_SECTORS = ("", "未知", "银行", "非银金融")


def fiscal_paid_bounds(events, day, prices):
    """Reuse the original paid amounts, with U's additional open-entitlement check."""
    visible = events.loc[events.publication.lt(day)].sort_values("publication").drop_duplicates(_EVENT, keep="last")
    possible_cash = visible.cash_per_share.gt(0) | visible.conflict | ~np.isfinite(visible.cash_per_share)
    uncertain = visible.loc[possible_cash & (
        ~visible.record_date.map(_is_date) | ~visible.ex_date.map(_is_date) | ~visible.pay_date.map(_is_date) |
        visible.ex_date.gt(day) | visible.pay_date.gt(day) | visible.conflict
    )]
    has_fiscal_id = visible.end_date.map(_is_date)
    unknown_fiscal_code = set(visible.loc[possible_cash & ~has_fiscal_id, "ts_code"])
    uncertain_years = pd.MultiIndex.from_arrays([uncertain.ts_code, uncertain.end_date.str[:4] + "1231"])

    # A positive cash installment without trustworthy shares cannot be compensated by another installment.
    positive_bound = np.isfinite(visible.payout_bound) & visible.payout_bound.gt(0)
    visible = visible.loc[has_fiscal_id].assign(payout_bound=visible.payout_bound.where(positive_bound))
    _, bounds = paid_panel(visible, day, prices)
    return bounds.loc[~bounds.index.isin(uncertain_years) &
                      ~bounds.index.get_level_values("ts_code").isin(unknown_fiscal_code)]


class IncomeCoverageStatements:
    def __init__(self, raw):
        dates = ["ts_code", "end_date", "ann_date", "f_ann_date"]
        income = pd.read_parquet(raw / "income.parquet", columns=[*dates, "comp_type", "n_income_attr_p"])
        cashflow = pd.read_parquet(raw / "cashflow.parquet", columns=[*dates, "n_cashflow_act"])
        self.profit = _Statements(income, ["n_income_attr_p"])
        self.company = _Statements(income, ["comp_type"])
        self.cash = _Statements(cashflow, ["n_cashflow_act"])

    def latest_periods(self, day, codes):
        for source in (self.profit, self.company, self.cash):
            source.advance(day)
        earliest = (pd.Timestamp(day) - pd.DateOffset(months=18)).strftime("%Y%m%d")
        latest = {}
        for code, period in self.profit.visible:
            if code in codes and earliest <= period < day and period > latest.get(code, ""):
                latest[code] = period
        return latest

    def fiscal_coverage(self, code, period, payouts):
        key = code, period
        if self.company.visible.get(key) != ["1"]:
            return None
        profit, = self.profit.visible.get(key, [None])
        cash, = self.cash.visible.get(key, [None])
        return coverage(profit, cash, payouts.get(key))


class DividendCashCoverageFormations(LaggedDividendSleeveFormations):
    roles = ROLES

    def __init__(self, raw, stock, fund):
        super().__init__(raw, stock, fund)
        self.income_statements = IncomeCoverageStatements(raw)
        self.stock_distributions = stock.assign(
            publication=stock.imp_ann_date, cash_per_share=stock.cash_div_tax, share_ratio=stock.stk_div,
        )
        self._economic_days = {}
        self._quarterly = None
        self._income_features = []
        self._panel = None

    def observe(self, day, sp, financial, targets):
        self._panel = sp
        try:
            super().observe(day, sp, financial, targets)
        finally:
            self._panel = None

    def _liquid_income_pool(self, day, index):
        # The bank-anchor observer has already appended this month's four source roles exactly once.
        panel = self._panel.loc[sorted(set.union(*self.pool).intersection(self._panel.index))]
        sectors = panel.sector.notna() & ~panel.sector.isin(_EXCLUDED_SECTORS)
        eligible = panel.loc[sectors & panel.price.gt(0) & panel.yield_ttm.gt(0) & panel.stable_yield.gt(0)]
        liquid = []
        for data in eligible.itertuples():
            series = self.stock(data.Index)
            close, adv = series.close.iat[index], series.adv.iat[index]
            if pd.notna(close) and close != data.price:
                raise ValueError(f"inconsistent dividend income close: {data.Index} {day} {close} {data.price}")
            if pd.notna(close) and isfinite(adv) and adv >= 5_000_000:
                liquid.append(data.Index)
        return eligible.loc[liquid]

    def _income_window(self, code, index):
        if code not in self._economic_days:
            self._economic_days[code] = (np.full(len(self.calendar), np.nan), np.zeros(len(self.calendar), dtype=bool))
        values, seen = self._economic_days[code]
        history = self.stock(code)
        start = max(0, index - 125)
        for i in np.flatnonzero(~seen[start:index + 1]) + start:
            history.advance(self.calendar[i])
            values[i] = history.gross[i] - 1.
            seen[i] = True
        return values[start:index + 1]

    def _covered_income(self, day):
        index = self.calendar.get_loc(day)
        panel = self._liquid_income_pool(day, index)
        events = self.stock_distributions.loc[self.stock_distributions.ts_code.isin(panel.index)]
        payouts = fiscal_paid_bounds(events, day, panel.price)
        periods = self.income_statements.latest_periods(day, set(panel.index))
        rows, daily = [], {}
        for data in panel.itertuples():
            code = data.Index
            period = periods.get(code)
            latest = previous = None
            if period is not None:
                prior = f"{int(period[:4]) - 1}1231"
                latest = self.income_statements.fiscal_coverage(code, period, payouts)
                previous = self.income_statements.fiscal_coverage(code, prior, payouts)
            row = IncomeSecurity(code, data.sector, min(data.stable_yield, data.yield_ttm), latest, previous, period)
            rows.append(row)
            if row.continuous_cover:
                daily[code] = self._income_window(code, index)
        self._income_features.append((day, tuple(rows)))
        return rows, daily

    def weight_model(self, ordinary, seasonal, capital_core, banks, leaders, daily):
        profit = profit_leader_weights(ordinary, seasonal, capital_core, banks, leaders, daily)
        earnings = leader_confirmation_weights(ordinary, seasonal, capital_core, banks, leaders, daily)["DSN02"]
        network = profit["DSM02"]
        past = paired_windows(list(self._recent), ("K", "V"), 63, 50)
        _, rotating = _network_protection(past, capital_core, network)
        self.record_sleeves({"K": capital_core, "V": network, "B": earnings, "X": rotating}, observed=("K", "V"))
        day = self._anchors[-1][0]
        rows, history = self._covered_income(day)
        weights, self._quarterly = cash_coverage_weights(day, ordinary, rotating, earnings, rows, history, self._quarterly)
        return weights

    def monthly_income_features(self):
        return tuple(self._income_features)
