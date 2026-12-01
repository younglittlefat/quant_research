"""Reconstruct T and R targets on their shared previous-month observation clock."""
from quant_research_signals.dividend_core_risk_budget import income_core_allocations, risk_budget_sleeves
from quant_research_signals.dividend_defensive_diversification import ROLES, defensive_diversification_weights
from quant_research_signals.dividend_leader_confirmation import leader_confirmation_weights
from quant_research_signals.dividend_profit_leaders import profit_leader_weights
from quant_research_signals.dividend_trend_diversification import income_trend_allocations
from .dividend_sleeve_leadership_features import LaggedDividendSleeveFormations


class DividendDefensiveDiversificationFormations(LaggedDividendSleeveFormations):
    roles = ROLES

    def weight_model(self, ordinary, seasonal, capital_core, banks, leaders, daily):
        profit = profit_leader_weights(ordinary, seasonal, capital_core, banks, leaders, daily)
        earnings = leader_confirmation_weights(ordinary, seasonal, capital_core, banks, leaders, daily)["DSN02"]
        past = list(self._recent)
        sleeves = risk_budget_sleeves(capital_core, profit["DSM02"], earnings, past)
        sleeves["G"] = profit["DSM04"]
        sleeves["D"], sleeves["E"] = income_core_allocations(sleeves)
        sleeves["H"], sleeves["L"], _ = income_trend_allocations(sleeves, past)
        self.record_sleeves(sleeves, observed=("K", "V", "B", "G", "X"))
        return defensive_diversification_weights(ordinary, sleeves, past)
