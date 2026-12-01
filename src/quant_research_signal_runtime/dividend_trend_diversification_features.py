"""Rebuild frozen M/N sleeves under the shared lagged dividend observation clock."""
from quant_research_signals.dividend_leader_confirmation import leader_confirmation_weights
from quant_research_signals.dividend_profit_leaders import profit_leader_weights
from quant_research_signals.dividend_trend_diversification import ROLES, trend_diversification_weights
from .dividend_sleeve_leadership_features import LaggedDividendSleeveFormations


class DividendTrendDiversificationFormations(LaggedDividendSleeveFormations):
    roles = ROLES

    def weight_model(self, ordinary, seasonal, capital_core, banks, leaders, daily):
        profit = profit_leader_weights(ordinary, seasonal, capital_core, banks, leaders, daily)
        earnings = leader_confirmation_weights(ordinary, seasonal, capital_core, banks, leaders, daily)
        sleeves = {"K": capital_core, "B": earnings["DSN02"], "G": profit["DSM04"], "V": profit["DSM02"]}
        self.record_sleeves(sleeves)
        return trend_diversification_weights(ordinary, sleeves, list(self._recent))
