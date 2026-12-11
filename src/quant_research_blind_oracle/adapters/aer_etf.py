"""AER's deployed investable carriers, with its time-series strategy schema."""
from quant_research_signals.aer_deployed_components import UNIVERSE_CODES
from ..schema import require
from .trend_etf import TrendETF


def market_gated_grid(grid, daily_percentile, rule):
    """Apply a broadcast R107 market condition only on existing AER formation dates."""
    require(daily_percentile.index.is_unique and daily_percentile.index.is_monotonic_increasing
            and set(grid).issubset(daily_percentile.index)
            and daily_percentile.dropna().between(0, 1).all(), "FEATURE_CONTRACT")
    if rule == "falling":
        market_open = daily_percentile.lt(daily_percentile.shift(1))
    elif rule == "below_upper_quartile":
        market_open = daily_percentile.lt(0.75)
    else:
        raise ValueError("Unknown AER market gate")
    # Emit a cash *event*: omitting a closed formation would carry prior holdings.
    market_open = market_open.fillna(False)
    return {day: dict(weights) if market_open.at[day] else {} for day, weights in grid.items()}


class AERETF(TrendETF):
    lane = "adaptive_etf_rotation"
    name = "aer_etf"
    tags = dict(asset_class="etf", market="cn_etf", universe_type="time_series")

    def symbols(self, vault):
        require(set(UNIVERSE_CODES) <= set(super().symbols(vault)), "AER_CARRIER_MISSING")
        return tuple(sorted(UNIVERSE_CODES))
