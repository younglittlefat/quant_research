"""Conditional Z dividend signals built from the frozen T and V sleeves."""
from fractions import Fraction
from math import fsum, prod, sqrt

from .dividend_broader import _finite
from .dividend_core_risk_budget import _volatility_jump
from .dividend_income_risk import _ordered
from .dividend_sectors import NAMED_BANKS
from .dividend_sleeve_leadership import blend, paired_windows


CANDIDATES = tuple(f"DSZ0{i}" for i in range(1, 6))
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))
HALF = Fraction(1, 2)
THIRD = Fraction(1, 3)
TWO_THIRDS = Fraction(2, 3)


def _wealth(values, length, minimum):
    known = [float(value) for value in values[-length:] if _finite(value)]
    return prod(1. + value for value in known) if len(known) >= minimum else None


def _breadth(weights, daily, length, minimum):
    """Return positive/known capital; unknown names never count as declining."""
    positive = known = 0.
    for code, weight in weights.items():
        wealth = _wealth(daily.get(code, ()), length, minimum)
        if wealth is None:
            continue
        known += weight
        if wealth > 1.:
            positive += weight
    return (positive, known) if known >= .8 * fsum(weights.values()) else None


def _p_scale(current, past):
    control = _volatility_jump(current, past)[1]
    return fsum(control.values()) / fsum(current.values()), control


def bank_breadth_rotation(sleeves, daily):
    qualified = [_wealth(daily.get(code, ()), 63, 50) for code in NAMED_BANKS]
    known = [wealth for wealth in qualified if wealth is not None]
    if len(known) >= 4 and sum(wealth > 1. for wealth in known) * 2 < len(known) and sleeves["X"] == sleeves["K"]:
        return sleeves["V"]
    return sleeves["X"]


def constituent_breadth_rotation(sleeves, daily, past):
    rotating = sleeves["X"]
    breadth = _breadth(rotating, daily, 126, 100)
    if not breadth or 2 * breadth[0] >= breadth[1]:
        return rotating
    network = paired_windows(past, ("V",), 63, 50)
    defensive = sleeves["V"] if network and network["V"].wealth > 1. else {}
    return blend(((HALF, rotating), (HALF, defensive)))


def root_weighted(sleeve):
    """Preserve a sleeve's invested total and any uninvested cash."""
    denominator = fsum(sqrt(weight) for weight in sleeve.values())
    if denominator == 0:
        return {}
    budget = fsum(sleeve.values())
    return _ordered({code: budget * sqrt(weight) / denominator for code, weight in sleeve.items()})


def paid_yield_banks(current, bank_floor):
    banks = {code: current[code] for code in NAMED_BANKS if current.get(code, 0.) > 0}
    if len(banks) < 2 or any(not _finite(bank_floor.get(code)) or bank_floor[code] <= 0 for code in banks):
        return current
    budget = fsum(banks.values())
    total_score = fsum(bank_floor[code] for code in banks)
    revised = {code: weight for code, weight in current.items() if code not in banks}
    revised.update({code: budget * bank_floor[code] / total_score for code in banks})
    return _ordered(revised)


def confirmed_high_return(sleeves, reference, p_control, daily, past):
    pair = paired_windows(past, ("X", "B"), 63, 50)
    breadth = _breadth(sleeves["C"], daily, 126, 100)
    if (pair and pair["X"].wealth > 1. and pair["B"].wealth > 1.
            and breadth and 2 * breadth[0] > breadth[1]):
        return p_control
    return reference


def frontier_z_weights(sleeves, active_core, risk_sleeve, daily, bank_floor, past):
    """One current formation, five candidates and their exact direct controls."""
    current = sleeves["C"]
    reference = blend(((TWO_THIRDS, active_core), (THIRD, risk_sleeve)))
    scale, p_control = _p_scale(current, past)

    bank_rotated = blend(((TWO_THIRDS, bank_breadth_rotation(sleeves, daily)),
                          (THIRD, sleeves["B"])))
    broad_rotated = blend(((TWO_THIRDS, constituent_breadth_rotation(sleeves, daily, past)),
                           (THIRD, sleeves["B"])))
    rooted = blend(((TWO_THIRDS, root_weighted(sleeves["X"])),
                    (THIRD, root_weighted(sleeves["B"]))))
    candidates = (
        _ordered({code: weight * scale for code, weight in bank_rotated.items()}),
        _ordered({code: weight * scale for code, weight in broad_rotated.items()}),
        _ordered({code: weight * scale for code, weight in rooted.items()}),
        paid_yield_banks(p_control, bank_floor),
        confirmed_high_return(sleeves, reference, p_control, daily, past),
    )
    controls = (reference, p_control, p_control, p_control, current)
    return {role: _ordered(target) for role, target in zip(
        ROLES, (value for pair in zip(candidates, controls) for value in pair)
    )}
