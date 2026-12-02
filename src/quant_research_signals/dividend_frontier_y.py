"""Conditional Y batch: execution timing and distinct risks around T's income core."""
from fractions import Fraction
from math import fsum, prod, sqrt
from statistics import stdev

from .dividend_broader import _finite
from .dividend_core_risk_budget import _volatility_jump
from .dividend_income_risk import _ordered, covered_basket_returns
from .dividend_sectors import BASE, NAMED_BANKS
from .dividend_sleeve_leadership import blend, paired_windows


CANDIDATES = tuple(f"DSY0{i}" for i in range(1, 6))
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))
HALF = Fraction(1, 2)
THIRD = Fraction(1, 3)
TWO_THIRDS = Fraction(2, 3)
CAP = Fraction(1, 5)


def staged_acquisition(current, previous):
    """Sell immediately; enter only half of each increase from the prior published C target."""
    return _ordered({code: weight if weight <= previous.get(code, 0.) else
                     previous.get(code, 0.) + (weight - previous.get(code, 0.)) / 2.
                     for code, weight in current.items()})


def current_basket_budget(current, daily):
    """Use today's known constituents for the first available 63-day risk estimate."""
    values = [value for value in tuple(covered_basket_returns(current, daily))[-63:] if _finite(value)]
    if len(values) < 50:
        return current
    volatility = stdev(values) * sqrt(252)
    scale = min(1., .14 / volatility) if volatility > 0. else 1.
    return _ordered({code: weight * scale for code, weight in current.items()})


def relative_income_leadership(rotating, earnings, current, history):
    pair = paired_windows(history, ("X", "B"), 63, 50)
    if not pair:
        return current
    x, b = pair["X"].wealth, pair["B"].wealth
    if b > max(1., x):
        return blend(((THIRD, rotating), (TWO_THIRDS, earnings)))
    if x > max(1., b):
        return blend(((Fraction(5, 6), rotating), (Fraction(1, 6), earnings)))
    return current


def _paired_cash_downside(stock, basket):
    pairs = [(float(s), float(b)) for s, b in zip(stock[-126:], basket[-126:])
             if _finite(s) and _finite(b)]
    if len(pairs) < 100:
        return None
    return fsum(min(s, 0.) * min(b, 0.) for s, b in pairs) / len(pairs)


def capped_network_reinvestment(current, network, income_floor, daily):
    """Cap stocks at 20%; give freed budget to low joint-loss paid network stocks."""
    capped = {code: min(weight, CAP) if code != BASE else weight for code, weight in current.items()}
    released = fsum(current.values()) - fsum(capped.values())
    cash_control = _ordered(capped)
    basket_history = tuple(covered_basket_returns(current, daily))
    eligible = []
    for code in network:
        if (code in NAMED_BANKS or code == BASE or not _finite(income_floor.get(code))
                or income_floor[code] <= 0 or code not in daily):
            continue
        risk = _paired_cash_downside(daily[code], basket_history)
        if risk is not None:
            eligible.append((risk, -income_floor[code], code))
    for _, _, code in sorted(eligible):
        capacity = max(0., float(CAP) - capped.get(code, 0.))
        amount = min(released, capacity)
        if amount > 0:
            capped[code] = capped.get(code, 0.) + amount
            released -= amount
    return _ordered(capped), cash_control


def individual_price_confirmation(current, daily, history):
    """Halve a dividend stock only when its own price and lagged C both disagree."""
    basket = [row.get("C") for row in history[-126:]]
    target = dict(current)
    for code, weight in current.items():
        if code == BASE or code not in daily:
            continue
        pairs = [(float(s), float(b)) for s, b in zip(daily[code][-len(basket):], basket)
                 if _finite(s) and _finite(b)]
        if len(pairs) < 100:
            continue
        own, common = (prod(1. + r for r in values) for values in zip(*pairs))
        if own < 1. and own < common:
            target[code] = weight / 2.
    return _ordered(target)


def frontier_y_weights(sleeves, active_core, risk_sleeve, previous_c, daily, income_floor, history):
    """Return five candidates and matched controls on one common monthly clock."""
    current, rotating, earnings, network = (sleeves[key] for key in ("C", "X", "B", "V"))
    reference = blend(((TWO_THIRDS, active_core), (THIRD, risk_sleeve)))
    _, t_volatility_control = _volatility_jump(current, history)
    network_reinvested, cash_cap = capped_network_reinvestment(current, network, income_floor, daily)
    pairs = (
        (staged_acquisition(current, previous_c), reference),
        (current_basket_budget(current, daily), t_volatility_control),
        (relative_income_leadership(rotating, earnings, current, history), current),
        (network_reinvested, cash_cap),
        (individual_price_confirmation(current, daily, history), current),
    )
    return {role: _ordered(weights) for role, weights in zip(
        ROLES, (target for pair in pairs for target in pair)
    )}
