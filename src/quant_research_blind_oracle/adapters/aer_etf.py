"""AER's deployed investable carriers, with its time-series strategy schema."""
from quant_research_signals.aer_deployed_components import UNIVERSE_CODES
from ..schema import require
from .trend_etf import TrendETF


class AERETF(TrendETF):
    lane = "adaptive_etf_rotation"
    name = "aer_etf"
    tags = dict(asset_class="etf", market="cn_etf", universe_type="time_series")

    def symbols(self, vault):
        require(set(UNIVERSE_CODES) <= set(super().symbols(vault)), "AER_CARRIER_MISSING")
        return tuple(sorted(UNIVERSE_CODES))
