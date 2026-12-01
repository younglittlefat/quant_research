from fractions import Fraction
from math import sqrt
from statistics import stdev

from quant_research_signal_runtime.dividend_growth_budget_features import DividendGrowthBudgetFormations
from quant_research_signal_runtime.dividend_sleeve_leadership_features import DividendSleeveLeadershipFormations
from quant_research_signals.dividend_growth_budget import growth_budget_weights


BASKETS = {name: {name: 1.} for name in "KBTV"}
R = {"R": 1.}


def test_fixed_mixes_merge_same_symbols_and_repeat_exact_matched_targets():
    books = {**BASKETS, "K": {"SHARED": .5, "K": .5}, "B": {"SHARED": .25, "B": .75}}
    target = growth_budget_weights(R, books, [])
    assert target["DSQ01"] == {"B": .25, "K": 1/3, "SHARED": 5/12}
    assert target["control_DSQ01"] == R
    assert list(target["DSQ01"].items()) == list(target["control_DSQ04"].items())
    assert target["DSQ03"] == {"B": 3/16, "K": .25, "SHARED": 5/16, "T": .25}
    assert target["DSQ02"] == target["DSQ01"]
    assert target["control_DSQ03"] == target["control_DSQ02"]


def test_risk_share_is_continuous_and_is_never_rationalized_at_one_million_denominator():
    x = [.01, -.01] * 31 + [0.]
    y = [sqrt(2.) * value for value in x]
    exact = stdev(x) / (stdev(x) + stdev(y))
    target = growth_budget_weights(R, BASKETS, [dict(K=k, B=b, V=0.) for k, b in zip(x, y)])
    expected_rational = float(Fraction(exact).limit_denominator(1_000_000))
    assert target["DSQ02"] == {"K": 1. - exact, "B": exact}
    assert expected_rational != target["DSQ02"]["B"]


def test_volatility_lookback_uses_50_joint_sessions_then_clamps_without_backfill():
    def days(scale, missing=0):
        subset = [None] * missing + [((-1) ** i * .01) for i in range(63 - missing)]
        latest = [dict(K=k, B=None if k is None else k * scale, V=0.) for k in subset]
        return [dict(K=.02, B=.02, V=.02)] * 63 + latest

    assert growth_budget_weights(R, BASKETS, days(5., 13))["DSQ02"] == {"K": .75, "B": .25}
    assert growth_budget_weights(R, BASKETS, days(.5, 13))["DSQ02"] == {"K": .5, "B": .5}
    for unknowable in (days(5., 14), days(0., 13)):
        assert growth_budget_weights(R, BASKETS, unknowable)["DSQ02"] == {"K": 2/3, "B": 1/3}


def test_growth_hedge_requires_both_weakness_conditions_and_allocates_to_network_only_on_its_own_coverage():
    # K/B have all 63 common observations; the independent B/V slice has only 49.
    history = [dict(K=.001, B=-.003, V=None if i < 14 else .004) for i in range(63)]
    cash = growth_budget_weights(R, BASKETS, history)
    assert cash["DSQ05"] == {"K": .5, "B": .25}
    assert cash["control_DSQ05"] == {"K": .5, "B": .25, "V": .25}
    history[13]["V"] = .004
    confirmed = growth_budget_weights(R, BASKETS, history)
    assert confirmed["DSQ05"] == confirmed["control_DSQ05"] == cash["control_DSQ05"]
    for k_value, b_value in ((-.003, -.003), (.002, 0.)):
        equal = [dict(K=k_value, B=b_value, V=.004) for _ in range(63)]
        assert growth_budget_weights(R, BASKETS, equal)["DSQ05"] == {"K": .5, "B": .5}
    for row in history[:14]:
        row["K"] = None
    incomplete = growth_budget_weights(R, BASKETS, history)
    assert incomplete["DSQ05"] == incomplete["control_DSQ05"] == {"K": .5, "B": .5}


def test_q_reuses_the_p_clock_but_excludes_sector_profit_sleeve_from_daily_observation():
    assert DividendGrowthBudgetFormations.observe is DividendSleeveLeadershipFormations.observe
    assert DividendGrowthBudgetFormations._mark_previous is DividendSleeveLeadershipFormations._mark_previous
    observer = object.__new__(DividendGrowthBudgetFormations)
    observer._anchors = [("20200131",)]
    observer._sleeves = []
    observer.record_sleeves(BASKETS, observed=("K", "B", "V"))
    assert tuple(observer._prior) == ("K", "B", "V")
    assert observer.monthly_sleeves() == (("20200131", BASKETS),)
