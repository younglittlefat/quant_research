from collections import deque
from fractions import Fraction
from math import fsum

from quant_research_signal_runtime.dividend_trailing_risk_features import DividendTrailingRiskFormations
from quant_research_signals.dividend_trailing_risk import (
    TrailingRiskState, advance_trailing_risk, trailing_risk_weights,
)


R = {"r": 1.}
SLEEVES = {
    "X": {"shared": .5, "x": .5},
    "B": {"shared": .5, "b": .5},
    "V": {"v": 1.},
    "D": {"shared": .5, "d": .5},
    "E": {"shared": .375, "x": .25, "b": .125, "v": .25},
}


def mark(x=.001, b=.001, d=.001, e=.001, v=.001):
    return {"X": x, "B": b, "D": d, "E": e, "V": v}


def test_current_close_risk_states_are_independent_and_freeze_only_the_unobservable_sleeve():
    old = TrailingRiskState(defensive=frozenset({"B"}))
    history = [mark()] * 60 + [mark(x=-.09, b=None, d=-.11, v=None)]
    result = advance_trailing_risk(old, history, monthly=False, friday=False)
    assert result.defensive == {"X", "D", "B"}
    assert result.network_up is False
    assert result.weekly_capital == result.monthly_capital == 1
    # X's previous large decline is outside the 63-session window here.
    result = advance_trailing_risk(result, [mark(b=-.001)] * 62 + [mark(b=-.001)], monthly=False, friday=False)
    assert result.defensive == {"B"}
    assert result.network_up is True


def test_risk_requires_both_lookbacks_and_network_requires_a_current_eligible_observation():
    unavailable_short = [mark(x=0.)] * 43 + [mark(x=None)] * 4 + [mark(x=0.)] * 15 + [mark(x=-.2)]
    result = advance_trailing_risk(TrailingRiskState(), unavailable_short, monthly=False, friday=False)
    assert result.defensive == set()
    assert result.network_up
    missing_tail = [mark(v=.002)] * 62 + [mark(v=None)]
    assert not advance_trailing_risk(result, missing_tail, monthly=False, friday=False).network_up


def test_defensive_target_uses_each_sleeves_own_budget_and_merges_repeated_securities():
    state = TrailingRiskState(frozenset({"X", "D"}), True, Fraction(3, 8), Fraction(5, 8))
    targets = trailing_risk_weights(R, SLEEVES, state)
    assert targets["DSW01"] == {"shared": .25, "x": .25}
    assert targets["control_DSW01"] == R
    assert targets["DSW02"] == {"shared": .25, "d": .25, "v": .5}
    assert targets["control_DSW02"] == {"shared": .25, "d": .25}
    assert targets["DSW03"] == {"shared": .25, "x": .125, "b": .125, "v": .25}
    assert targets["control_DSW03"] == SLEEVES["E"]
    assert targets["DSW04"] == targets["control_DSW04"] == {"shared": .375, "d": .375}
    assert fsum(targets["DSW05"].values()) == 3/8
    assert fsum(targets["control_DSW05"].values()) == 5/8

    no_network = TrailingRiskState(frozenset({"D", "E"}), False)
    targets = trailing_risk_weights(R, SLEEVES, no_network)
    assert targets["DSW02"] == targets["control_DSW02"] == {"shared": .25, "d": .25}
    assert targets["DSW03"] == SLEEVES["E"]
    assert targets["control_DSW03"] == {"shared": 3/16, "x": 1/8, "b": 1/16, "v": 1/4}
    assert targets["control_DSW04"] == SLEEVES["D"]


def test_volatility_is_rounded_down_with_a_quarter_floor_and_decisions_keep_separate_clocks():
    history = [mark(d=.012 if i % 2 else -.012) for i in range(63)]
    original = TrailingRiskState()
    weekday = advance_trailing_risk(original, history, monthly=False, friday=False)
    assert weekday.weekly_capital == weekday.monthly_capital == 1

    friday = advance_trailing_risk(original, history, monthly=False, friday=True)
    assert friday.weekly_capital == Fraction(5, 8)
    assert friday.monthly_capital == 1
    missing = history[:-1] + [mark(d=None)]
    unchanged = advance_trailing_risk(friday, missing, monthly=True, friday=True)
    assert unchanged.weekly_capital == Fraction(5, 8)
    assert unchanged.monthly_capital == 1
    flat = advance_trailing_risk(friday, [mark(d=.001)]*63, monthly=True, friday=False)
    assert flat.weekly_capital == flat.monthly_capital == 1

    large = [mark(d=.1 if i % 2 else -.1) for i in range(63)]
    floor = advance_trailing_risk(original, large, monthly=True, friday=False)
    assert floor.weekly_capital == floor.monthly_capital == Fraction(1, 4)


def test_clock_emits_once_at_month_end_and_only_for_changed_weekly_risk_on_other_closes():
    observer = object.__new__(DividendTrailingRiskFormations)
    observer._ordinary = R
    observer._sleeves = [("20191231", SLEEVES)]
    observer._recent = deque((mark(d=.02 if i % 2 else -.02) for i in range(62)), maxlen=126)
    observer._risk_state = TrailingRiskState()
    observer._daily_path = []
    observer._last_targets = {}
    observer._decisions = {role: [] for role in observer.roles}
    observer._previous_marks = lambda end: iter((
        ("20200117", mark(d=.02)),
        ("20200120", mark(d=.02)),
        (end, mark(d=.02)),
    ))
    sent = []
    observer.collect = lambda day, targets: sent.append((day, targets))
    observer._changed_targets("20191231", R, SLEEVES, monthly=True)

    observer._mark_previous("20200123")
    assert len(sent) == 1
    assert sent[0][0] == "20200117"
    assert tuple(sent[0][1]) == ("DSW05",)
    assert "20200123" not in observer.event_dates()["DSW05"]
    targets = observer._changed_targets("20200123", R, SLEEVES, monthly=True)
    assert set(targets) == set(observer.roles)
    assert targets["DSW05"] == targets["control_DSW05"]
    assert observer.event_dates()["DSW05"] == ("20191231", "20200117", "20200123")
