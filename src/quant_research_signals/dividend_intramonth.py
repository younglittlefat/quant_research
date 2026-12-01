"""Causal close-to-close defense states for two already frozen monthly anchors."""
from dataclasses import dataclass
from fractions import Fraction
from math import fsum, prod

from .dividend_broader import _finite
from .dividend_income_risk import _ordered
from .dividend_sectors import BASE


CANDIDATES = tuple(f"DSJ0{i}" for i in range(1, 6))
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))
HALF = Fraction(1, 2)
QUARTER = Fraction(1, 4)


@dataclass(frozen=True)
class IntramonthState:
    bank_defensive: bool = False
    fund_defensive: bool = False
    slow_defensive: bool = False
    slow_streak: int = 0


@dataclass(frozen=True)
class RiskWindow:
    wealth: float
    peak: float
    recent_wealth: float

    @property
    def entry(self):
        return self.wealth <= .92 * self.peak

    @property
    def recovery(self):
        return self.wealth > .96 * self.peak and self.recent_wealth > 1.


def weighted_daily_return(weights, values):
    """Mark a prior-frozen basket on one session if 80% of its capital is observable."""
    known = [(weight, values[code]) for code, weight in weights.items() if _finite(values.get(code))]
    covered = sum(weight for weight, _ in known)
    if covered < Fraction(4, 5):
        return None
    return fsum(float(weight) * value for weight, value in known) / float(covered)


def risk_window(values):
    days = tuple(values)[-63:]
    if not days or not _finite(days[-1]):
        return None
    long = [value for value in days if _finite(value)]
    recent = [value for value in days[-20:] if _finite(value)]
    if len(long) < 50 or len(recent) < 17:
        return None
    wealth = peak = 1.
    for value in long:
        wealth *= 1 + value
        peak = max(peak, wealth)
    recent_wealth = prod(1 + value for value in recent)
    if not all(_finite(value) for value in (wealth, peak, recent_wealth)):
        raise ValueError("nonfinite intramonth dividend risk wealth")
    return RiskWindow(wealth, peak, recent_wealth)


def _defensive(current, window):
    if window is None:
        return current
    return not window.recovery if current else window.entry


def advance_risk(current, bank_returns, fund_returns):
    """Mark one close. Insufficient current R observations freeze both indicators."""
    bank = risk_window(bank_returns)
    bank_valid = bool(bank_returns) and _finite(bank_returns[-1])
    fund = risk_window(fund_returns) if bank_valid else None
    streak = (current.slow_streak + 1) if bank is not None and bank.entry and not current.slow_defensive else 0
    if current.slow_defensive:
        slow = bank is None or bank.recent_wealth <= 1.
    else:
        slow = streak >= 5
    return IntramonthState(_defensive(current.bank_defensive, bank), _defensive(current.fund_defensive, fund), slow, streak)


def _scale(weights, capital):
    return {code: weight * capital for code, weight in weights.items()}


def intramonth_weights(ordinary, seasonal, state):
    """Compose five intent pairs. Unassigned capital remains as zero-interest cash."""
    half_seasonal = _scale(seasonal, HALF)
    bank_protected = half_seasonal if state.bank_defensive else seasonal
    both_defensive = state.bank_defensive and state.fund_defensive
    alternative = seasonal
    if state.bank_defensive:
        alternative = half_seasonal if both_defensive else {BASE: Fraction(1)}
    pairs = (
        (_scale(ordinary, HALF) if state.bank_defensive else ordinary, ordinary),
        (bank_protected, seasonal),
        (_scale(seasonal, QUARTER) if both_defensive else seasonal, seasonal),
        (alternative, bank_protected),
        (half_seasonal if state.slow_defensive else seasonal, bank_protected),
    )
    return {role: _ordered(weights) for role, weights in zip(ROLES, (leg for pair in pairs for leg in pair))}
