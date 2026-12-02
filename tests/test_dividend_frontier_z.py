from fractions import Fraction

from quant_research_signals.dividend_core_risk_budget import _volatility_jump
from quant_research_signals.dividend_frontier_z import (
    ROLES, bank_breadth_rotation, constituent_breadth_rotation,
    frontier_z_weights, paid_yield_banks, root_weighted,
)
from quant_research_signals.dividend_sectors import NAMED_BANKS
from quant_research_signals.dividend_sleeve_leadership import blend


def test_controls_preserve_registered_v_and_t_target_formulas():
    sleeves = {"K": {"K": 1.}, "V": {"V": 1.}, "B": {"B": 1.},
               "X": {"K": 1.}, "C": {"K": 2/3, "B": 1/3}}
    d, l = {"D": 1.}, {"L": 1.}
    history = [{"C": .01, "K": .01, "V": .01, "X": .01, "B": .01} for _ in range(126)]
    targets = frontier_z_weights(sleeves, d, l, {}, {}, history)
    assert tuple(targets) == ROLES
    assert targets["control_DSZ01"] == blend(((Fraction(2, 3), d), (Fraction(1, 3), l)))
    assert targets["control_DSZ02"] == targets["control_DSZ03"] == targets["control_DSZ04"] == _volatility_jump(sleeves["C"], history)[1]
    assert targets["control_DSZ05"] == sleeves["C"]


def test_fixed_bank_breadth_needs_four_evaluable_banks_and_strict_minority():
    k, v = {"K": 1.}, {"V": 1.}
    sleeves = {"K": k, "X": k, "V": v}
    daily = {code: ([.001] * 63 if i < 2 else [-.001] * 63)
             for i, code in enumerate(NAMED_BANKS)}
    assert bank_breadth_rotation(sleeves, daily) == v
    assert bank_breadth_rotation(sleeves, dict(list(daily.items())[:3])) == k
    assert bank_breadth_rotation({**sleeves, "X": v}, daily) == v


def test_current_constituent_breadth_moves_half_x_to_positive_v_or_cash():
    sleeves = {"X": {"A": .6, "B": .4}, "V": {"V": 1.}}
    daily = {"A": [-.001] * 126, "B": [-.001] * 126}
    positive_v = [{"V": .001} for _ in range(63)]
    assert constituent_breadth_rotation(sleeves, daily, positive_v) == {"A": .3, "B": .2, "V": .5}
    assert constituent_breadth_rotation(sleeves, daily, []) == {"A": .3, "B": .2}
    assert constituent_breadth_rotation(sleeves, {"A": [-.001] * 99}, positive_v) == sleeves["X"]


def test_sqrt_weights_and_paid_yield_keep_each_original_budget():
    assert root_weighted({"A": .8, "B": .2}) == {"A": 2/3, "B": 1/3}
    assert root_weighted({"A": .2, "B": .05}) == {"A": 1/6, "B": 1/12}
    a, b = NAMED_BANKS[:2]
    original = {a: .3, b: .2, "510880.SH": .4}
    result = paid_yield_banks(original, {a: .03, b: .02})
    assert abs(result[a] - .3) < 1e-12 and abs(result[b] - .2) < 1e-12
    result = paid_yield_banks(original, {a: .04, b: .01})
    assert result["510880.SH"] == .4 and abs(result[a] - .4) < 1e-12 and abs(result[b] - .1) < 1e-12
    assert paid_yield_banks(original, {a: .04}) == original


def test_joint_confirmation_uses_sleeve_wealth_and_constituent_breadth():
    sleeves = {"K": {"A": 1.}, "V": {"V": 1.}, "X": {"A": 1.},
               "B": {"B": 1.}, "C": {"A": 2/3, "B": 1/3}}
    history = [{"C": .001, "K": .001, "V": .001, "X": .001, "B": .001} for _ in range(126)]
    daily = {"A": [.001] * 126, "B": [.001] * 126}
    targets = frontier_z_weights(sleeves, {"D": 1.}, {"L": 1.}, daily, {}, history)
    assert targets["DSZ05"] == targets["control_DSZ02"]
    daily["A"] = [-.001] * 126
    targets = frontier_z_weights(sleeves, {"D": 1.}, {"L": 1.}, daily, {}, history)
    assert targets["DSZ05"] == targets["control_DSZ01"]
