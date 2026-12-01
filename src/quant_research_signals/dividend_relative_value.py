"""Same-session bank peer valuations and an observation-only Treasury comparator."""
from dataclasses import dataclass
from fractions import Fraction
from math import prod
from statistics import median

from .dividend_broader import _finite
from .dividend_calendar_income import _allocate, seasonal_bank_anchors
from .dividend_capital_quality import _concentrate, _required_codes
from .dividend_challenger import _bank_returns
from .dividend_income_risk import (
    _ordered, _valid_returns, covered_basket_returns, named_bank_rows, stable_stock_rows,
)
from .dividend_sectors import BASE, _floor


TREASURY = "511010.SH"
CANDIDATES = tuple(f"DSL0{i}" for i in range(1, 6))
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))
HALF = Fraction(1, 2)


@dataclass(frozen=True)
class RelativeValue:
    quotient: float
    recent_wealth: float | None


def peer_valuation(stock, peers):
    """Preserve the 126-session axis when assessing the final 21 sessions."""
    stock, peers = stock[-126:], peers[-126:]
    if len(stock) != len(peers):
        raise ValueError("unaligned bank peer return windows")
    factors = tuple(
        (1. + current) / (1. + other) if _finite(current) and _finite(other) and current > -1 and other > -1 else None
        for current, other in zip(stock, peers)
    )
    if not factors or factors[-1] is None:
        return None
    paired = [value for value in factors if value is not None]
    if len(paired) < 100:
        return None
    wealth = 1.
    path = []
    for value in paired:
        wealth *= value
        if not _finite(wealth) or wealth <= 0:
            return None
        path.append(wealth)
    recent = [value for value in factors[-21:] if value is not None]
    recent_wealth = prod(recent) if len(recent) >= 17 else None
    return RelativeValue(wealth / median(path[:-1]), recent_wealth if _finite(recent_wealth) else None)


def _by_income(row):
    return -_floor(row), row["code"]


def _by_liquidity(row):
    return -row["adv20"], *_by_income(row)


def _relative_scores(cohort, daily):
    if len(cohort) < 3:
        return {}
    codes = {row["code"] for row in cohort}
    results = {}
    for row in cohort:
        code = row["code"]
        valuation = peer_valuation(daily[code], _bank_returns(codes - {code}, daily))
        if valuation is not None:
            results[code] = valuation
    return results


def _by_discount(rows, scores):
    return sorted((row for row in rows if row["code"] in scores),
                  key=lambda row: (scores[row["code"]].quotient, *_by_income(row)))


def _bond_discrimination(ordinary, seasonal, daily):
    bank = tuple(covered_basket_returns(ordinary, daily))[-63:]
    fund = daily.get(BASE, ())[-63:]
    bond = daily.get(TREASURY, ())[-63:]
    paired = [row for row in zip(bank, fund, bond) if all(_finite(value) for value in row)]
    if len(paired) < 50 or not all(_finite(values[-1]) for values in (bank, fund, bond)):
        return seasonal, seasonal
    bank_wealth, fund_wealth, bond_wealth = (prod(1. + value for value in values) for values in zip(*paired))
    if not all(_finite(w) for w in (bank_wealth, fund_wealth, bond_wealth)):
        return seasonal, seasonal
    half = {code: weight / 2 for code, weight in seasonal.items()}
    control = half if bank_wealth < 1 else seasonal
    candidate = half if bank_wealth < min(1, bond_wealth) and fund_wealth < bond_wealth else seasonal
    return candidate, control


def relative_value_weights(rows, daily_returns, etf_record_score):
    """Form all five paired L roles. The Treasury ETF is never a target."""
    daily = {code: values[-126:] for code, values in daily_returns.items()}
    _valid_returns(daily)
    stable = stable_stock_rows(rows)
    if any(row["code"] == TREASURY for row in stable):
        raise ValueError("the Treasury ETF is an observation, not a stock candidate")
    ordinary, seasonal, _ = seasonal_bank_anchors(stable, etf_record_score)
    named = list(named_bank_rows(stable).values())
    scores = _relative_scores(named, daily)
    by_discount = _by_discount(named, scores)

    def seasonally(weights):
        return _allocate(weights, (BASE,), HALF) if seasonal != ordinary else weights

    def top(rows, count):
        return _concentrate(ordinary, _required_codes(rows, count))

    income_floor = median(_floor(row) for row in named) if named else None
    with_income = [row for row in by_discount if _floor(row) >= income_floor]
    comparable = [row for row in by_discount if scores[row["code"]].quotient < 1
                  and scores[row["code"]].recent_wealth is not None]
    confirmed = [row for row in comparable if scores[row["code"]].recent_wealth > 1]
    liquid = sorted((row for row in stable if row["sector"] == "银行"), key=_by_liquidity)[:10]
    wider = _relative_scores(liquid, daily)
    discount_wider = _by_discount(liquid, wider)
    liquid_wider = [row for row in liquid if row["code"] in wider]

    def wider_slots(order):
        codes = _required_codes(order, 4)
        return seasonally(dict.fromkeys(codes, Fraction(1, 4)) if codes else ordinary)

    pairs = (
        (top(by_discount, 3), ordinary),
        (seasonally(top(with_income, 2)), seasonally(top(sorted(with_income, key=_by_income), 2))),
        (seasonally(top(confirmed, 2)), seasonally(top(comparable, 2))),
        (wider_slots(discount_wider), wider_slots(liquid_wider)),
        _bond_discrimination(ordinary, seasonal, daily),
    )
    return {role: _ordered(weights) for role, weights in zip(ROLES, (leg for pair in pairs for leg in pair))}
