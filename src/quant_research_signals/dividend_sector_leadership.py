"""Department-level income, trend and downside allocation on a frozen formation."""
from dataclasses import dataclass
from fractions import Fraction
from math import fsum, isfinite, prod, sqrt
from statistics import median

from .dividend_income_risk import (
    _ordered, _valid_returns, _with_base, covered_basket_returns, fixed_bank_slots, named_bank_rows, stable_stock_rows,
)
from .dividend_sectors import BASE, _floor


CANDIDATES = tuple(f"DSI0{i}" for i in range(1, 6))
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))
NONBANK_SECTORS = {
    "B": ("煤炭", "石油石化"),
    "C": ("公用事业", "交通运输"),
    "D": ("通信",),
}
HALF = Fraction(1, 2)


@dataclass(frozen=True)
class Department:
    weights: dict[str, Fraction]
    income: Fraction
    wealth: float | None
    downside: float | None
    near_wealth: float | None


@dataclass(frozen=True)
class SectorIncomeState:
    day: str
    last_months: tuple[dict[str, Fraction], ...]


def _wealth(values, minimum):
    if len(values) < minimum:
        return None
    wealth = prod(1. + value for value in values)
    if not isfinite(wealth):
        raise ValueError("nonfinite dividend department wealth")
    return wealth


def _department(weights, floors, daily):
    income = sum((weight * floors[code] for code, weight in weights.items() if code != BASE), Fraction())
    marked = tuple(covered_basket_returns(weights, daily))
    valid = tuple(value for value in marked if value is not None)
    wealth = _wealth(valid, 100)
    downside = None
    if wealth is not None:
        downside = sqrt(fsum(min(value, 0.) ** 2 for value in valid) / len(valid))
    near_wealth = _wealth(tuple(value for value in marked[-21:] if value is not None), 17)
    return Department(weights, income, wealth, downside, near_wealth)


def _departments(stable, daily):
    floors = {row["code"]: Fraction(float(_floor(row))) for row in stable}
    core = fixed_bank_slots(named_bank_rows(stable))
    departments = {"A": _department(core, floors, daily)}
    liquid_first = sorted(stable, key=lambda row: (-row["adv20"], -floors[row["code"]], row["code"]))
    for name, sectors in NONBANK_SECTORS.items():
        codes = [row["code"] for row in liquid_first if row["sector"] in sectors][:3]
        if len(codes) >= 2:
            weights = _with_base(dict.fromkeys(codes, Fraction(1, 3)))
            departments[name] = _department(weights, floors, daily)
    return departments


def _combine(*legs):
    weights = {}
    for department, budget in legs:
        for code, weight in department.weights.items():
            weights[code] = weights.get(code, 0) + weight * budget
    return weights


def _two_legs(ranked, core):
    return (tuple(ranked[:2]) + (core, core))[:2]


def _rising_pair(available, core):
    rising = [department for department in available if department.wealth > 1]
    adjusted = sorted(rising, key=lambda d: (d.wealth - 1.) / max(d.downside, .005), reverse=True)
    by_wealth = sorted(rising, key=lambda d: d.wealth, reverse=True)
    return tuple(_combine(*((dept, HALF) for dept in _two_legs(ranked, core)))
                 for ranked in (adjusted, by_wealth))


def _income_challenge(available, core):
    if core.wealth is None:
        return core.weights, core.weights
    eligible = [d for name, d in available.items() if name in ("B", "C") and d.income >= core.income]
    by_income = sorted(eligible, key=lambda d: (d.income, d.wealth), reverse=True)
    candidate = next((d for d in by_income if d.wealth > core.wealth), core)
    control = next(iter(by_income), core)
    return candidate.weights, control.weights


def _reduce_falling(legs):
    def scaled(department):
        if (department.wealth is not None and department.wealth < 1
                and department.near_wealth is not None and department.near_wealth < 1):
            return HALF / 2
        return HALF

    return _combine(*((dept, scaled(dept)) for dept in legs)), _combine(*((dept, HALF) for dept in legs))


def _growing_income(available, core, last_months):
    if len(last_months) < 12:
        return core.weights, core.weights
    comparable = []
    for name, dept in available.items():
        if dept.near_wealth is None or not all(name in past for past in last_months):
            continue
        increase = dept.income - median([past[name] for past in last_months])
        if increase > 0:
            comparable.append((increase, dept))
    ranked = sorted(comparable, key=lambda pair: pair[0], reverse=True)
    supported = next((d for _, d in ranked if d.wealth > 1 and d.near_wealth >= 1), core)
    control = ranked[0][1] if ranked else core
    return supported.weights, control.weights


def sector_leadership_weights(day, rows, daily_returns, previous=None):
    """Generate the ten roles and exactly the last twelve monthly income snapshots."""
    if previous is not None and day <= previous.day:
        raise ValueError("dividend sector leadership requires increasing formation days")
    _valid_returns(daily_returns)
    departments = _departments(stable_stock_rows(rows), daily_returns)
    core = departments["A"]
    available = {name: d for name, d in departments.items() if d.wealth is not None}
    by_wealth = sorted(available.values(), key=lambda d: d.wealth, reverse=True)
    leader = by_wealth[0] if by_wealth else core
    last_months = () if previous is None else previous.last_months
    pairs = (
        (_combine((leader, HALF), (core, HALF)), core.weights),
        _rising_pair(available.values(), core),
        _income_challenge(available, core),
        _reduce_falling(_two_legs(by_wealth, core)),
        _growing_income(available, core, last_months),
    )
    targets = {role: _ordered(weights) for role, weights in zip(ROLES, (leg for pair in pairs for leg in pair))}
    current = {name: d.income for name, d in available.items()}
    return targets, SectorIncomeState(day, (*last_months[-11:], current))
