"""Apply close-only trailing risk controls to the published dividend income sleeves."""
from dataclasses import dataclass
from fractions import Fraction
from math import floor, prod, sqrt
from statistics import stdev

from .dividend_broader import _finite
from .dividend_income_risk import _ordered
from .dividend_intramonth import _defensive, _scale, risk_window
from .dividend_sleeve_leadership import HALF, QUARTER, blend


CANDIDATES = tuple(f"DSW0{i}" for i in range(1, 6))
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))
_RISK_SLEEVES = ("X", "B", "D", "E")


@dataclass(frozen=True)
class TrailingRiskState:
    defensive: frozenset[str] = frozenset()
    network_up: bool = False
    weekly_capital: Fraction = Fraction(1)
    monthly_capital: Fraction = Fraction(1)


def _eligible_returns(values):
    if not values or not _finite(values[-1]):
        return ()
    valid = tuple(value for value in values if _finite(value))
    return valid if len(valid) >= 50 else ()


def _capital_at_volatility(values):
    volatility = stdev(values) * sqrt(252)
    if volatility == 0.:
        return Fraction(1)
    share = min(1., .14 / volatility)
    return Fraction(max(2, floor(share * 8.)), 8)


def advance_trailing_risk(state, history, *, monthly, friday):
    """Observe today's close and keep both independent volatility decision clocks."""
    recent = history[-63:]
    returns = {name: [row[name] for row in recent] for name in (*_RISK_SLEEVES, "V")}
    defensive = frozenset(name for name in _RISK_SLEEVES
                          if _defensive(name in state.defensive, risk_window(returns[name])))
    network = _eligible_returns(returns["V"])
    network_up = bool(network) and prod(1. + value for value in network) > 1.
    weekly_capital = state.weekly_capital
    monthly_capital = state.monthly_capital
    if monthly or friday:
        core = _eligible_returns(returns["D"])
        if core:
            weekly_capital = _capital_at_volatility(core)
            if monthly:
                monthly_capital = weekly_capital
    return TrailingRiskState(defensive, network_up, weekly_capital, monthly_capital)


def trailing_risk_weights(ordinary, portfolios, state):
    """Return the unaltered monthly securities with the current risk capital applied."""
    rotating, growth, network, core, income = (portfolios[name] for name in ("X", "B", "V", "D", "E"))
    x_defensive, b_defensive, d_defensive, e_defensive = (name in state.defensive for name in _RISK_SLEEVES)

    def diversified_income(trim_rotating, trim_growth):
        if not (trim_rotating or trim_growth):
            return income
        return blend(((QUARTER if trim_rotating else HALF, rotating),
                      (QUARTER * HALF if trim_growth else QUARTER, growth), (QUARTER, network)))

    protected_core = core
    cash_core = core
    if d_defensive:
        cash_core = _scale(core, HALF)
        protected_core = blend(((HALF, core), (HALF, network))) if state.network_up else cash_core

    pairs = (
        (_scale(rotating, HALF) if x_defensive else rotating, ordinary),
        (protected_core, cash_core),
        (diversified_income(x_defensive, b_defensive), diversified_income(e_defensive, e_defensive)),
        (_scale(core, 1 - QUARTER) if d_defensive else core,
         _scale(core, 1 - QUARTER) if x_defensive else core),
        (_scale(core, state.weekly_capital), _scale(core, state.monthly_capital)),
    )
    return {role: _ordered(weights) for role, weights in zip(ROLES, (leg for pair in pairs for leg in pair))}
