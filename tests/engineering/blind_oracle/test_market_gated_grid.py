import numpy as np
import pandas as pd
import pytest

from quant_research_blind_oracle.adapters.aer_etf import AERETF, market_gated_grid
from quant_research_blind_oracle.schema import VaultSpec
from test_cross_lane_adapters import fixture_lane


def test_market_brake_keeps_negative_leaders_and_emits_cash_on_closed_dates():
    # With eligible scores [-0.2, -0.3], A holds two seats. A positive-only
    # filter would flatten the open row. A constant negative sentinel would
    # tie both eligible names at rank 2 and buy both on the closed row.
    dates = pd.date_range("2020-01-01", periods=4)
    overnight = {"X": 0.5, "Y": 0.31}
    grid = {day: overnight.copy() for day in dates}
    ranks = pd.Series([0.74, 0.75, np.nan, 0.12], index=dates)
    result = market_gated_grid(grid, ranks, "below_upper_quartile")
    assert list(result) == list(grid)
    assert list(result.values()) == [overnight, {}, {}, overnight]
    assert all(row == overnight for row in grid.values())
    assert result[dates[0]] is not grid[dates[0]]


def test_contraction_compares_previous_session_and_requires_observed_pair():
    values = pd.Series([0.2, 0.9, 0.7, np.nan, 0.1, 0.1, 0.05])
    grid = {day: {"X": 0.23} for day in (0, 2, 3, 4, 5, 6)}
    result = market_gated_grid(grid, values, "falling")
    assert list(result.values()) == [{}, {"X": 0.23}, {}, {}, {}, {"X": 0.23}]
    prefix = {day: row for day, row in grid.items() if day < 5}
    assert market_gated_grid(prefix, values.iloc[:5], "falling") == {d: result[d] for d in prefix}


def test_missing_formation_date_cannot_silently_carry_a_position():
    with pytest.raises(ValueError, match="FEATURE_CONTRACT"):
        market_gated_grid({1: {"X": 0.5}, 2: {}}, pd.Series([0.2], index=[1]), "falling")


def test_two_eligible_negative_leaders_through_actual_top_two_construction():
    lane = fixture_lane(AERETF)
    symbols = lane.symbols(None)[:2]
    vault = VaultSpec("V1", "contaminated_retest")
    features = lane.features("negative", vault, symbols, b"fixture")
    spec = dict(top_k=2, volatility_target=.95, rebalance_step=10, weight_cap=.5, mode="long_only")
    scores = np.broadcast_to([-.2, -.3], features["can_buy"].shape)
    def construct(scores, construction):
        return lane.target_weights("negative", vault, symbols, scores, construction, base_policy="broad_liquid_20")
    original = construct(scores, spec)
    date = next(day for day, weights in original.grid.items() if len(weights) == 2)
    assert original.grid[date] == dict.fromkeys(symbols, .5)
    assert construct(scores, dict(spec, cash_gate="positive_score")).grid[date] == {}
    assert construct(np.full_like(scores,-999.), spec).grid[date] == original.grid[date]
    percentile = pd.Series(.74, index=original.returns.index)
    assert market_gated_grid(original.grid, percentile, "below_upper_quartile") == original.grid
    percentile.loc[date] = .75
    assert market_gated_grid(original.grid, percentile, "below_upper_quartile")[date] == {}
