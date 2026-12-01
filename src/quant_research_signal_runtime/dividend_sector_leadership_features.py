"""Use the common dividend income/risk inputs to form the sector leadership batch."""
from quant_research_signals.dividend_sector_leadership import sector_leadership_weights
from .dividend_income_risk_features import IncomeRiskFormations


class DividendSectorLeadershipFormations(IncomeRiskFormations):
    weight_model = staticmethod(sector_leadership_weights)
