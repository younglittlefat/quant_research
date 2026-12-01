"""Build each T observation from targets determined before the observed close."""
from quant_research_signals.dividend_core_risk_budget import ROLES, core_risk_budget_weights, risk_budget_sleeves
from quant_research_signals.dividend_leader_confirmation import leader_confirmation_weights
from quant_research_signals.dividend_profit_leaders import profit_leader_weights
from .dividend_sleeve_leadership_features import LaggedDividendSleeveFormations


class DividendCoreRiskBudgetFormations(LaggedDividendSleeveFormations):
    roles = ROLES

    def weight_model(self, ordinary, seasonal, capital_core, banks, leaders, daily):
        profit = profit_leader_weights(ordinary, seasonal, capital_core, banks, leaders, daily)
        earnings = leader_confirmation_weights(ordinary, seasonal, capital_core, banks, leaders, daily)
        history = list(self._recent)
        sleeves = risk_budget_sleeves(capital_core, profit["DSM02"], earnings["DSN02"], history)
        self.record_sleeves(sleeves, observed=("K", "V", "B", "X", "C"))
        return core_risk_budget_weights(ordinary, sleeves, history)
