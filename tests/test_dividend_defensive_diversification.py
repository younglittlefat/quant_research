import pytest

from quant_research_signals.dividend_defensive_diversification import defensive_diversification_weights


SLEEVES = {"D": {"shared": .6, "bank": .4}, "E": {"shared": .3, "income": .7},
           "H": {"sector": 1.}, "L": {"low_risk": 1.}}
REFERENCE = {"base": 1.}


def test_diversifiers_merge_overlapping_securities_and_fund_the_cash_reserve():
    roles = defensive_diversification_weights(REFERENCE, SLEEVES, [])
    assert roles["DSV01"] == pytest.approx({"shared": .45, "bank": .2, "income": .35})
    assert roles["control_DSV01"] == REFERENCE
    assert roles["control_DSV02"] == SLEEVES["E"]
    assert roles["DSV03"]["low_risk"] == pytest.approx(1/3)
    assert roles["control_DSV03"]["sector"] == pytest.approx(1/3)
    assert sum(roles["DSV04"].values()) == pytest.approx(.95)
    assert roles["control_DSV04"] == SLEEVES["D"]


def test_joint_history_is_required_at_both_horizons_before_sector_tilt():
    leading = {"G": .002, "X": .001}
    warming = [leading] * 99
    assert defensive_diversification_weights(REFERENCE, SLEEVES, warming)["DSV05"] == SLEEVES["D"]
    result = defensive_diversification_weights(REFERENCE, SLEEVES, warming + [leading])
    assert result["DSV05"] == result["control_DSV05"]
    flat = [{"G": .001, "X": .001}] * 126
    assert defensive_diversification_weights(REFERENCE, SLEEVES, flat)["DSV05"] == SLEEVES["D"]
