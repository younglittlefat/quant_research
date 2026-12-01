"""Allocate one merged dividend account from lagged observations of its income sleeves."""
from math import prod, sqrt
from statistics import stdev

from .dividend_income_risk import _ordered
from .dividend_sleeve_leadership import HALF, QUARTER, THIRD, blend, paired_rows, paired_windows


CANDIDATES = tuple(f"DST0{i}" for i in range(1, 6))
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))


def risk_budget_sleeves(core, network, earnings, history):
    pair = paired_windows(history, ("K", "V"), 63, 50)
    rotating = network if pair and pair["K"].wealth < 1. else core
    balanced = blend(((THIRD, earnings), (THIRD, core), (THIRD, network)))
    combined = blend(((1 - THIRD, rotating), (THIRD, earnings)))
    return {"K": core, "V": network, "B": earnings, "X": rotating, "Y": balanced, "C": combined}


def _observed_returns(history, length, minimum):
    return [value for (value,) in paired_rows(history, ("C",), length, minimum)]


def _budget_scale(history):
    values = _observed_returns(history, 63, 50)
    volatility = stdev(values) * sqrt(252) if values else 0.
    return min(1., .14 / volatility) if volatility > 0. else 1.


def _synchronized_weakness(combined, network, history):
    days = paired_rows(history, ("X", "B", "V"), 63, 50)
    if days:
        core, earnings, defensive = (prod(1. + value for value in leg) for leg in zip(*days))
        if core < 1. and earnings < 1.:
            half = blend(((HALF, combined),))
            return (blend(((HALF, combined), (HALF, network))) if defensive > 1. else half), half
    return combined, combined


def _volatility_jump(combined, history):
    short = _observed_returns(history, 21, 17)
    long = _observed_returns(history, 126, 100)
    if short and long:
        fast, slow = stdev(short), stdev(long)
        if slow > 0. and fast > 1.5 * slow:
            half = blend(((HALF, combined),))
            return (half if prod(1. + value for value in short) < 1. else combined), half
    return combined, combined


def income_core_allocations(sleeves):
    rotating, balanced = sleeves["X"], sleeves["Y"]
    earnings, network = sleeves["B"], sleeves["V"]
    return (blend(((1 - THIRD, rotating), (THIRD, balanced))),
            blend(((HALF, rotating), (QUARTER, earnings), (QUARTER, network))))


def core_risk_budget_weights(ordinary, sleeves, history):
    first, second = income_core_allocations(sleeves)
    rotating, earnings, network, combined = (sleeves[k] for k in ("X", "B", "V", "C"))
    scale = _budget_scale(history)
    pairs = (
        (first, ordinary),
        (second, blend(((HALF, rotating), (HALF, earnings)))),
        ({code: weight * scale for code, weight in combined.items()}, combined),
        _synchronized_weakness(combined, network, history),
        _volatility_jump(combined, history),
    )
    return {role: _ordered(weights) for role, weights in zip(ROLES, (leg for pair in pairs for leg in pair))}
