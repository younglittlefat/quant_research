"""Reconstruct M/N sleeves and mark only their previously published weights for Q."""
from quant_research_signals.dividend_growth_budget import ROLES, growth_budget_weights
from quant_research_signals.dividend_leader_confirmation import leader_confirmation_weights
from quant_research_signals.dividend_profit_leaders import profit_leader_weights
from .dividend_sleeve_leadership_features import LaggedDividendSleeveFormations


class DividendGrowthBudgetFormations(LaggedDividendSleeveFormations):
    roles = ROLES

    def weight_model(self, ordinary, seasonal, capital_core, banks, leaders, daily):
        leader = profit_leader_weights(ordinary, seasonal, capital_core, banks, leaders, daily)
        confirmation = leader_confirmation_weights(ordinary, seasonal, capital_core, banks, leaders, daily)
        sleeves = {"K": capital_core, "V": leader["DSM02"], "B": confirmation["DSN02"], "T": confirmation["DSN04"]}
        self.record_sleeves(sleeves, observed=("K", "B", "V"))
        return growth_budget_weights(ordinary, sleeves, list(self._recent))
