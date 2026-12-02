"""Reconstruct T, V and current-bank features on the R3 PIT clock."""
from quant_research_signals.dividend_core_risk_budget import income_core_allocations, risk_budget_sleeves
from quant_research_signals.dividend_frontier_z import ROLES, frontier_z_weights
from quant_research_signals.dividend_leader_confirmation import leader_confirmation_weights
from quant_research_signals.dividend_profit_leaders import profit_leader_weights
from quant_research_signals.dividend_trend_diversification import income_trend_allocations
from .dividend_sleeve_leadership_features import LaggedDividendSleeveFormations


class DividendFrontierZFormations(LaggedDividendSleeveFormations):
    roles = ROLES

    def weight_model(self, ordinary, seasonal, capital_core, banks, leaders, daily):
        profit = profit_leader_weights(ordinary, seasonal, capital_core, banks, leaders, daily)
        earnings = leader_confirmation_weights(ordinary, seasonal, capital_core, banks, leaders, daily)["DSN02"]
        past = list(self._recent)
        sleeves = risk_budget_sleeves(capital_core, profit["DSM02"], earnings, past)
        sleeves["G"] = profit["DSM04"]
        core, _ = income_core_allocations(sleeves)
        _, risk, _ = income_trend_allocations(sleeves, past)
        bank_floor = {row["code"]: min(row["yield_ttm"], row["stable_yield"]) for row in banks}
        weights = frontier_z_weights(sleeves, core, risk, daily, bank_floor, past)
        self.record_sleeves(sleeves, observed=("K", "V", "B", "G", "X", "C"))
        return weights
