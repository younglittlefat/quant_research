"""Rank the frozen monthly whole-market panel by the latest visible annual profit."""
from math import isfinite

import pandas as pd

from quant_research_signals.dividend_calendar_income import historical_record_months, seasonal_bank_anchors
from quant_research_signals.dividend_capital_quality import book_growth_target
from quant_research_signals.dividend_income_risk import named_bank_rows, stable_stock_rows
from quant_research_signals.dividend_profit_leaders import (
    LEADER_SECTORS, NETWORK_SECTORS, ROLES, monthly_profit_leaders, profit_leader_weights,
)
from quant_research_signals.dividend_sectors import BASE, NAMED_BANKS
from .dividend_broader_features import _Statements
from .dividend_calendar_income_features import DividendCalendarIncomeFormations, stock_record_score
from .dividend_capital_quality_features import CapitalStatements
from .dividend_paid_history import _economic_history


class ProfitLeaderStatements:
    """PIT source for the rank before any executable quote file is considered."""

    def __init__(self, raw):
        income = pd.read_parquet(raw / "income.parquet", columns=[
            "ts_code", "end_date", "ann_date", "f_ann_date", "n_income_attr_p", "comp_type",
        ])
        self.profit = _Statements(income, ["n_income_attr_p"])
        self.company = _Statements(income, ["comp_type"])
        self.last_day = None

    def monthly_leaders(self, day, stock_panel):
        """Return ordered ProfitLeader entries for one YYYYMMDD formation panel."""
        if (self.last_day is not None and day <= self.last_day) or stock_panel.index.has_duplicates:
            raise ValueError("profit leader panels require increasing days and unique stock codes")
        self.profit.advance(day)
        self.company.advance(day)
        start = (pd.Timestamp(day) - pd.DateOffset(months=18)).strftime("%Y%m%d")
        latest = {}
        for code, period in self.profit.visible:
            if start <= period < day and period > latest.get(code, ""):
                latest[code] = period
        rows = []
        for row in stock_panel.loc[stock_panel.sector.isin(LEADER_SECTORS)].itertuples():
            code = row.Index
            period = latest.get(code)
            if period is None:
                continue
            key = code, period
            previous = code, str(int(period[:4]) - 1) + "1231"
            company, = self.company.visible.get(key, (None,))
            previous_type, = self.company.visible.get(previous, (None,))
            profit, = self.profit.visible[key]
            prior_profit = None
            if isinstance(company, str) and company and company == previous_type:
                prior_profit, = self.profit.visible.get(previous, (None,))
            rows.append(dict(code=code, sector=row.sector, price=row.price, yield_ttm=row.yield_ttm,
                             stable_yield=row.stable_yield, profit=profit, prior_profit=prior_profit))
        self.last_day = day
        return monthly_profit_leaders(rows)


class DividendProfitLeaderFormations(DividendCalendarIncomeFormations):
    """Keep whole-market ranking and post-ranking executable checks separate."""

    weight_model = staticmethod(profit_leader_weights)
    roles = ROLES

    def __init__(self, raw, stock, fund):
        super().__init__(raw, stock, fund)
        self.leaders = ProfitLeaderStatements(raw)
        self.capital = CapitalStatements(raw)
        self._ranked = []
        self._gates = []
        self._quote_conflicts = []
        self._anchors = []

    def _conflict_roles(self, leader):
        if leader.code in NAMED_BANKS:
            return self.roles
        affected = ["DSM01", "DSM03", "control_DSM03", "DSM04"]
        if leader.sector in NETWORK_SECTORS:
            affected.extend(("DSM02", "control_DSM02"))
        if leader.sector != "银行":
            affected.extend(("DSM05", "control_DSM05"))
        return tuple(affected)

    def _leader_row(self, day, index, leader, panel):
        code = leader.code
        history = self.stock(code)
        data = panel.loc[code]
        close, adv = history.close.iat[index], history.adv.iat[index]
        if pd.notna(close) and close != data.price:
            self._quote_conflicts.append(dict(day=day, code=code, monthly_close=float(data.price),
                                              daily_close=float(close), affected_roles=self._conflict_roles(leader)))
            return None, "conflicting_daily_monthly_close"
        if pd.isna(close):
            return None, "no_valid_daily_trade"
        if not isfinite(adv):
            return None, "adv20_unavailable"
        if adv < 5_000_000:
            return None, "adv20_below_minimum"
        history.advance(day)
        return dict(code=code, sector=leader.sector, price=data.price, yield_ttm=data.yield_ttm,
                    stable_yield=data.stable_yield, profit=leader.profit, prior_profit=leader.prior_profit), "eligible"

    def observe(self, day, sp, financial, targets):
        index = self.calendar.get_loc(day)
        if self.last_day is not None and day <= self.last_day:
            raise ValueError("dividend profit leader formations must follow the exchange calendar")
        if financial.index.has_duplicates:
            raise ValueError("duplicate latest annual report in dividend profit leaders")
        outline = self.leaders.monthly_leaders(day, sp)
        self._ranked.append((day, outline))
        leader_rows = []
        daily_returns = {}
        disputed = set()
        window = slice(max(0, index - 125), index + 1)
        for leader in outline:
            row, gate = self._leader_row(day, index, leader, sp)
            self._gates.append((day, leader.code, gate))
            if gate == "conflicting_daily_monthly_close":
                disputed.add(leader.code)
            if row is not None:
                leader_rows.append(row)
                daily_returns[leader.code] = self.history[leader.code].gross[window] - 1.

        self.capital.advance(day)
        months = historical_record_months(day)
        start = (pd.Timestamp(day) - pd.DateOffset(months=18)).strftime("%Y%m%d")
        named = sp.loc[sp.index.isin(NAMED_BANKS)]
        # A price conflict on a selected named bank also stops the finished
        # packet. Skip that bank internally only to finish the conflict inventory.
        named = named.loc[~named.index.isin(disputed)]
        bank_rows = []
        for data, history, adv in self.eligible(day, named, targets, NAMED_BANKS):
            code = data.Index
            period = financial.at[code, "end_date"] if code in financial.index else None
            bank_rows.append(dict(code=code, sector=data.sector, price=data.price, yield_ttm=data.yield_ttm,
                                  stable_yield=data.stable_yield, adv20=adv,
                                  record_income_score=stock_record_score(history, day, months, data.price),
                                  capital=self.capital.features(code, data.sector, day, period, start, history)))
            daily_returns[code] = history.gross[window] - 1.
        banks = stable_stock_rows(bank_rows)
        named_banks = named_bank_rows(banks)
        ordinary, seasonal, _ = seasonal_bank_anchors(banks, self.issuer.score(day, months))
        capital_core = book_growth_target(ordinary, seasonal, named_banks.values())
        self._anchors.append((day, ordinary, seasonal, capital_core))
        base, _, _ = _economic_history(self.base_close, self.base_reference, self.fund, day, False)
        daily_returns[BASE] = base.iloc[-126:].to_numpy()
        weights = self.weight_model(ordinary, seasonal, capital_core, named_banks.values(), leader_rows, daily_returns)
        self.last_day = day
        self.collect(day, weights)

    def preselected_leaders(self):
        return tuple(self._ranked)

    def leader_quote_gates(self):
        return tuple(self._gates)

    def monthly_anchors(self):
        return tuple((day, r.copy(), m.copy(), k.copy()) for day, r, m, k in self._anchors)

    def targets(self):
        if self._quote_conflicts:
            raise ValueError(f"unresolved monthly/daily profit leader prices; no targets released: {self._quote_conflicts!r}")
        return super().targets()
