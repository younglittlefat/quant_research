from fractions import Fraction

from quant_research_signals.dividend_cash_coverage import IncomeSecurity
from quant_research_signals.dividend_frontier import (
    ROLES, bank_income_risk_core, frontier_weights, income_choices,
)
from quant_research_signals.dividend_sleeve_leadership import blend


def row(code, sector, floor):
    return IncomeSecurity(code, sector, floor, True, True, "20231231")


def test_frozen_active_control_and_distinct_income_and_earnings_targets():
    sleeves = {"D": {"601288.SH": .6, "510880.SH": .4}, "L": {"L": 1.},
               "X": {"X": 1.}, "B": {"B": 1.}}
    rows = [row("a", "A", .08), row("b", "B", .07), row("c", "C", .06),
            row("d", "D", .05), row("e", "E", .045)]
    margin = {"a": 1., "b": 3., "c": 3., "d": 3., "e": 3.}
    result = frontier_weights(sleeves, rows, margin, {}, {}, [])
    assert tuple(result) == ROLES
    assert result["control_DSX01"] == blend(((Fraction(2, 3), sleeves["D"]),
                                               (Fraction(1, 3), sleeves["L"])))
    assert result["control_DSX02"] == result["DSX01"] == result["control_DSX04"]
    assert result["DSX02"] != result["control_DSX02"]
    assert result["DSX04"] == result["DSX01"]
    assert result["DSX03"] == result["control_DSX03"]
    assert result["DSX05"] == result["control_DSX05"]
    assert all(abs(sum(weights.values()) - 1) < 1e-12 for weights in result.values())


def test_earnings_confirmation_and_bank_concentration_use_lagged_observations():
    sleeves = {"D": {"D": 1.}, "L": {"L": 1.}, "X": {"X": 1.}, "B": {"B": 1.}}
    history = [{"B": .01, "D": 0.} for _ in range(63)]
    result = frontier_weights(sleeves, [], {}, {}, {}, history)
    assert result["DSX03"] != result["control_DSX03"]
    assert result["DSX04"] == result["control_DSX01"]


def test_bank_selection_preserves_total_bank_budget_and_declines_short_history():
    core = {"601288.SH": .2, "601328.SH": .2, "601398.SH": .2, "601658.SH": .2,
            "601939.SH": .1, "601988.SH": .05, "510880.SH": .05}
    floors = {code: .03 + i * .01 for i, code in enumerate(core) if code != "510880.SH"}
    valid = {code: [0.] * 126 for code in floors}
    assert bank_income_risk_core(core, floors, {code: [0.] * 99 for code in floors}) == core
    target = bank_income_risk_core(core, floors, valid)
    assert target["510880.SH"] == .05
    assert abs(sum(weight for code, weight in target.items() if code != "510880.SH") - .95) < 1e-12
    assert len(target) == 4


def test_coverage_margin_changes_income_order_but_never_admits_uncovered_company():
    rows = [row("a", "A", .08), row("b", "B", .07),
            IncomeSecurity("c", "C", .20, True, None, "20231231")]
    ordinary, adjusted = income_choices(rows, {"a": 1., "b": 2.})
    assert ordinary == ("a", "b")
    assert adjusted == ("b", "a")
