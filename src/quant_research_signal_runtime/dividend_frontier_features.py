"""Rebuild the R3 V and U inputs on one point-in-time formation clock."""
from quant_research_signals.dividend_broader import _finite
from quant_research_signals.dividend_core_risk_budget import income_core_allocations, risk_budget_sleeves
from quant_research_signals.dividend_frontier import ROLES, frontier_weights
from quant_research_signals.dividend_leader_confirmation import leader_confirmation_weights
from quant_research_signals.dividend_profit_leaders import profit_leader_weights
from quant_research_signals.dividend_trend_diversification import income_trend_allocations
from quant_research_signals.dividend_sectors import NAMED_BANKS
from .dividend_cash_coverage_features import DividendCashCoverageFormations, fiscal_paid_bounds


class DividendFrontierFormations(DividendCashCoverageFormations):
    roles = ROLES

    def _coverage_margin(self, day, rows):
        codes = {row.code for row in rows if row.continuous_cover}
        if not codes:
            return {}
        panel = self._panel.loc[sorted(codes)]
        events = self.stock_distributions.loc[self.stock_distributions.ts_code.isin(codes)]
        payouts = fiscal_paid_bounds(events, day, panel.price)
        margin = {}
        for row in rows:
            if row.code not in codes or row.fiscal_year_end is None:
                continue
            current = row.fiscal_year_end
            previous = f"{int(current[:4]) - 1}1231"
            ratios = []
            for year in (current, previous):
                key = row.code, year
                paid = payouts.get(key)
                profit = self.income_statements.profit.visible.get(key, [None])[0]
                cash = self.income_statements.cash.visible.get(key, [None])[0]
                if not all(_finite(value) for value in (paid, profit, cash)) or paid <= 0:
                    break
                ratios.append(min(profit, cash) / paid)
            if len(ratios) == 2:
                margin[row.code] = min(ratios)
        return margin

    def weight_model(self, ordinary, seasonal, capital_core, banks, leaders, daily):
        profit = profit_leader_weights(ordinary, seasonal, capital_core, banks, leaders, daily)
        earnings = leader_confirmation_weights(ordinary, seasonal, capital_core, banks, leaders, daily)["DSN02"]
        past = list(self._recent)
        sleeves = risk_budget_sleeves(capital_core, profit["DSM02"], earnings, past)
        sleeves["G"] = profit["DSM04"]
        sleeves["D"], sleeves["E"] = income_core_allocations(sleeves)
        sleeves["H"], sleeves["L"], _ = income_trend_allocations(sleeves, past)
        self.record_sleeves(sleeves, observed=("K", "V", "B", "G", "X", "D"))
        day = self._anchors[-1][0]
        rows, _ = self._covered_income(day)
        margin = self._coverage_margin(day, rows)
        panel = self._panel
        bank_floor = {code: min(panel.loc[code, "stable_yield"], panel.loc[code, "yield_ttm"])
                      for code in NAMED_BANKS if code in panel.index}
        return frontier_weights(sleeves, rows, margin, bank_floor, daily, past)
