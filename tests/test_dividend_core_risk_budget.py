from math import sqrt
from statistics import stdev

import pytest

from quant_research_signals.dividend_core_risk_budget import core_risk_budget_weights, risk_budget_sleeves


def targets(days):
    sleeves = risk_budget_sleeves({"K": 1.}, {"V": 1.}, {"B": 1.}, days)
    return sleeves, core_risk_budget_weights({"R": 1.}, sleeves, days)


def day(core=0., network=0., earnings=0., rotating=0., combined=0.):
    return dict(K=core, V=network, B=earnings, X=rotating, C=combined)


def test_conditional_core_requires_fifty_common_days_and_uses_its_actual_defensive_weight():
    history = [day(core=-.001, network=.001)] * 49
    assert targets(history + [day(core=None)])[0]["X"] == {"K": 1.}
    sleeves, roles = targets(history + history[:1])
    assert sleeves["X"] == {"V": 1.}
    assert roles["DST02"] == {"V": .75, "B": .25}
    assert roles["control_DST01"] == {"R": 1.}


def test_volatility_budget_uses_sample_daily_risk_and_does_not_redistribute_cash():
    values = [-.02, .02] * 31 + [.02]
    sleeves, roles = targets([day(combined=v) for v in values])
    scale = .14 / (stdev(values) * sqrt(252))
    assert roles["DST03"] == pytest.approx({k: v * scale for k, v in sleeves["C"].items()})
    assert roles["control_DST03"] == sleeves["C"]
    assert targets([day(combined=.001)] * 63)[1]["DST03"] == sleeves["C"]


def test_only_network_with_positive_wealth_reinvests_the_withheld_half():
    falling = [day(rotating=-.001, earnings=-.002, network=.003)] * 50
    sleeves, roles = targets(falling)
    assert roles["DST04"]["V"] == .5
    assert sum(roles["control_DST04"].values()) == pytest.approx(.5)
    assert targets(falling[:-1])[1]["DST04"] == sleeves["C"]
    negative = [dict(row, V=-.001) for row in falling]
    assert targets(negative)[1]["DST04"] == roles["control_DST04"]


def test_volatility_jump_control_trims_a_volatile_rally_but_candidate_keeps_its_target():
    early = [day(combined=.0001)] * 105
    recent = [day(combined=v) for v in ([-.01, .03] * 10 + [.03])]
    sleeves, roles = targets(early + recent)
    assert roles["DST05"] == sleeves["C"]
    assert sum(roles["control_DST05"].values()) == pytest.approx(.5)
    downside = [dict(row, C=-row["C"]) for row in recent]
    assert targets(early + downside)[1]["DST05"] == roles["control_DST05"]
