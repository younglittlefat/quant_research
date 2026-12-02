from fractions import Fraction

from quant_research_signals.dividend_core_risk_budget import _volatility_jump
from quant_research_signals.dividend_frontier_y import (
    ROLES, capped_network_reinvestment, current_basket_budget, frontier_y_weights,
    individual_price_confirmation, relative_income_leadership, staged_acquisition,
)
from quant_research_signals.dividend_sleeve_leadership import blend


def test_staged_increases_finish_next_formation_and_sell_immediately():
    first = staged_acquisition({"A": .6, "B": .4}, {})
    assert first == {"A": .3, "B": .2}
    assert staged_acquisition({"A": .6, "B": .4}, {"A": .6, "B": .4}) == {"A": .6, "B": .4}
    assert staged_acquisition({"A": .2, "C": .8}, {"A": .6, "B": .4}) == {"A": .2, "C": .4}


def test_active_reference_and_both_t_controls_keep_original_rules():
    sleeves = {"C": {"C": 1.}, "X": {"X": 1.}, "B": {"B": 1.}, "V": {"V": 1.}}
    d, l = {"D": 1.}, {"L": 1.}
    history = [{"C": .01, "X": .01, "B": .01} for _ in range(126)]
    targets = frontier_y_weights(sleeves, d, l, {}, {}, {}, history)
    assert tuple(targets) == ROLES
    assert targets["control_DSY01"] == blend(((Fraction(2, 3), d), (Fraction(1, 3), l)))
    assert targets["control_DSY02"] == _volatility_jump(sleeves["C"], history)[1]
    assert targets["control_DSY03"] == targets["control_DSY05"] == sleeves["C"]
    assert targets["DSY01"] == {"C": .5}


def test_current_basket_budget_uses_current_members_and_needs_50_valid_days():
    target = {"A": .5, "B": .5}
    assert current_basket_budget(target, {"A": [.03, -.03] * 24, "B": [.03, -.03] * 24}) == target
    limited = current_basket_budget(target, {"A": [.04, -.04] * 32, "B": [.04, -.04] * 32})
    assert 0 < sum(limited.values()) < 1


def test_income_leadership_requires_absolute_and_relative_strength():
    rotating, earnings = {"X": 1.}, {"B": 1.}
    current = blend(((Fraction(2, 3), rotating), (Fraction(1, 3), earnings)))
    history = [{"X": 0., "B": .01} for _ in range(63)]
    assert relative_income_leadership(rotating, earnings, current, history) == {"B": 2/3, "X": 1/3}
    down = [{"X": -.01, "B": -.005} for _ in range(63)]
    assert relative_income_leadership(rotating, earnings, current, down) == current


def test_stock_cap_reroutes_only_to_paid_network_stock_below_same_cap():
    current = {"A": .5, "N": .1, "510880.SH": .4}
    network = {"N": 1.}
    daily = {"A": [-.005] * 126, "N": [.001] * 126, "510880.SH": [0.] * 126}
    candidate, control = capped_network_reinvestment(current, network, {"N": .04}, daily)
    assert control == {"510880.SH": .4, "A": .2, "N": .1}
    assert candidate == {"510880.SH": .4, "A": .2, "N": .2}
    assert sum(candidate.values()) < 1


def test_price_confirmation_uses_paired_lagged_c_history():
    current = {"A": .6, "510880.SH": .4}
    history = [{"C": 0.} for _ in range(126)]
    daily = {"A": [-.002] * 126}
    assert individual_price_confirmation(current, daily, history) == {"A": .3, "510880.SH": .4}
    assert individual_price_confirmation(current, daily, history[:99]) == current
