from math import fsum

from quant_research_signal_runtime.dividend_growth_budget_features import DividendGrowthBudgetFormations
from quant_research_signal_runtime.dividend_sleeve_leadership_features import DividendSleeveLeadershipFormations
from quant_research_signal_runtime.dividend_trend_diversification_features import DividendTrendDiversificationFormations
from quant_research_signals.dividend_sectors import BASE, NAMED_BANKS
from quant_research_signals.dividend_trend_diversification import _least_variance, trend_diversification_weights


BASKETS = {name: {name: 1.} for name in "KBGV"}
R = {"R": 1.}
EQUAL = {name: 1/3 for name in "BGV"}
NORMAL = {"B": 5/12, "G": 5/12, "V": 1/6}
PROTECTED = {"B": .25, "G": .25, "V": .5}


def test_three_equal_sleeves_merge_common_stock_and_match_the_official_r_anchor():
    baskets = {**BASKETS, "B": {"B": .75, "shared": .25}, "G": {"G": .75, "shared": .25}}
    target = trend_diversification_weights({BASE: .25, "R": .75}, baskets, [])
    assert target["DSR01"] == target["control_DSR02"] == {"B": .25, "G": .25, "V": 1/3, "shared": 1/6}
    assert list(target["control_DSR01"].items()) == [("R", .75), (BASE, .25)]
    assert all(fsum(weights.values()) == 1. for weights in target.values())


def test_independent_exposure_ignores_only_the_six_banks_and_the_base_fund():
    bank = NAMED_BANKS[0]
    alternate = "another-bank"
    for nonbank_share in (.125, .25):
        baskets = {**BASKETS, "G": {bank: .5, BASE: .5 - nonbank_share, alternate: nonbank_share}}
        target = trend_diversification_weights(R, baskets, [])
        expected = {"B": 1/3, "K": 1/3, "V": 1/3} if nonbank_share < .25 else target["DSR01"]
        assert target["DSR02"] == expected
        assert target["control_DSR02"] == target["DSR01"]


def test_growth_and_trend_have_separate_pairs_and_need_strict_confirmation():
    history = [dict(K=.003, B=.004, G=None if i < 13 else .002, V=None) for i in range(63)]
    results = trend_diversification_weights(R, BASKETS, history)
    assert results["DSR03"] == {"B": 1/3, "K": 1/3, "V": 1/3}
    assert results["control_DSR03"] == EQUAL

    # The 64th session cannot restore G's 50th match. V is irrelevant to both pairs.
    history[13]["G"] = None
    results = trend_diversification_weights(R, BASKETS, [dict(K=0., B=0., G=.6, V=.6), *history])
    assert results["DSR03"] == results["control_DSR03"] == {"B": 1/3, "K": 1/3, "V": 1/3}

    # Exact relative equality stays in K for the candidate, while strictly positive wealth
    # suffices for the control. Exactly flat wealth stays in K on both sides.
    history = [dict(K=.004, B=.004, G=0., V=.01)] * 63
    results = trend_diversification_weights(R, BASKETS, history)
    assert results["DSR03"] == {"K": 2/3, "V": 1/3}
    assert results["control_DSR03"] == {"B": 1/3, "K": 1/3, "V": 1/3}


def test_common_covariance_budget_disagrees_with_independent_variance_on_the_same_dates():
    def daily(i):
        x = .01 if i % 2 else -.01
        return dict(K=None, B=x, G=-2 * x, V=4 * x)

    missing = dict(K=1., B=-1., G=1., V=None)
    history = [daily(0)] + [missing] * 26 + [daily(i) for i in range(100)]
    results = trend_diversification_weights(R, BASKETS, history)
    assert results["DSR04"] == {"B": 1/3, "G": .5, "V": 1/6}
    assert results["control_DSR04"] == {"B": .5, "G": 1/3, "V": 1/6}

    results = trend_diversification_weights(R, BASKETS, [history[0], missing, *history[1:-1]])
    assert results["DSR04"] == results["control_DSR04"] == EQUAL
    zero = trend_diversification_weights(R, BASKETS, [dict(K=0., B=0., G=0., V=0.)] * 126)
    assert zero["DSR04"] == zero["control_DSR04"] == EQUAL


def test_variance_ties_are_measured_from_the_minimum_and_center_precedes_lexicographic():
    a, b, center = (1, 2, 3), (1, 3, 2), (2, 2, 2)
    assert _least_variance({b: 0., a: .4e-12, center: .9e-12}) == center
    assert _least_variance({b: 0., a: .9e-12, center: 1.4e-12}) == a


def test_network_protects_only_after_50_joint_sessions_and_10_strictly_shared_loss_days():
    loss = dict(K=None, B=-.02, G=-.02, V=-.01)
    flat = dict(K=None, B=0., G=0., V=.01)
    missing = dict(K=.1, B=.1, G=None, V=-.3)

    def targets(rows):
        result = trend_diversification_weights(R, BASKETS, rows)
        return result["DSR05"], result["control_DSR05"]

    assert targets([missing] * 13 + [loss] * 10 + [flat] * 40) == (PROTECTED, PROTECTED)
    assert targets([missing] * 13 + [loss] * 9 + [flat] * 41) == (NORMAL, PROTECTED)
    assert targets([missing] * 14 + [loss] * 10 + [flat] * 39) == (NORMAL, NORMAL)
    loss_with_no_network_edge = {**loss, "V": -.02}
    assert targets([loss_with_no_network_edge] * 10 + [flat] * 53) == (NORMAL, PROTECTED)
    recovery = {**flat, "B": .03, "G": .03}
    assert targets([loss] * 10 + [recovery] * 53) == (NORMAL, NORMAL)


def test_r_and_p_q_share_exactly_the_lagged_observation_clock():
    cls = DividendTrendDiversificationFormations
    assert cls.observe is DividendSleeveLeadershipFormations.observe
    assert cls._mark_previous is DividendGrowthBudgetFormations._mark_previous
