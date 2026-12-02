"""Observe R3's V and T sleeves without borrowing any account's holdings."""
from quant_research_signals.dividend_core_risk_budget import income_core_allocations, risk_budget_sleeves
from quant_research_signals.dividend_frontier_y import ROLES, frontier_y_weights
from quant_research_signals.dividend_leader_confirmation import leader_confirmation_weights
from quant_research_signals.dividend_profit_leaders import profit_leader_weights
from quant_research_signals.dividend_trend_diversification import income_trend_allocations
from .dividend_sleeve_leadership_features import LaggedDividendSleeveFormations


class DividendFrontierYFormations(LaggedDividendSleeveFormations):
    roles = ROLES

    def __init__(self, raw, stock, fund):
        super().__init__(raw, stock, fund)
        self._previous_c = {}

    def weight_model(self, ordinary, seasonal, capital_core, banks, leaders, daily):
        profit = profit_leader_weights(ordinary, seasonal, capital_core, banks, leaders, daily)
        earnings = leader_confirmation_weights(ordinary, seasonal, capital_core, banks, leaders, daily)["DSN02"]
        past = list(self._recent)
        sleeves = risk_budget_sleeves(capital_core, profit["DSM02"], earnings, past)
        sleeves["G"] = profit["DSM04"]
        core, _ = income_core_allocations(sleeves)
        _, risk, _ = income_trend_allocations(sleeves, past)
        floor = {row["code"]: min(row["yield_ttm"], row["stable_yield"]) for row in leaders}
        targets = frontier_y_weights(sleeves, core, risk, self._previous_c, daily, floor, past)
        self._previous_c = sleeves["C"]
        self.record_sleeves(sleeves, observed=("K", "V", "B", "G", "X", "C"))
        return targets
