"""Confirm the economic leadership of monthly dividend stocks and their downside."""
from dataclasses import dataclass
from fractions import Fraction
from math import fsum, log, prod
from statistics import stdev

from .dividend_broader import _finite, _positive, _select
from .dividend_calendar_income import _allocate
from .dividend_income_risk import _ordered, _valid_returns, covered_basket_returns
from .dividend_profit_leaders import SECTOR_ORDER, _by_income, eligible_leader_groups
from .dividend_sectors import BASE


CANDIDATES = tuple(f"DSN0{i}" for i in range(1, 6))
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))
THIRD = Fraction(1, 3)
QUARTER = Fraction(1, 4)


@dataclass(frozen=True)
class LeaderSignals:
    wealth63: float | None
    wealth126: float | None
    volatility: float | None
    profit_growth: float | None

    @property
    def both_up(self):
        return _above_one(self.wealth63) and _above_one(self.wealth126)


def _above_one(value):
    return _finite(value) and value > 1.


def _wealth(values, minimum):
    if len(values) < minimum:
        return None
    wealth = prod(1. + value for value in values)
    return wealth if _finite(wealth) else None


def _signals(row, values):
    long = [value for value in values[-126:] if _finite(value)]
    short = [value for value in values[-63:] if _finite(value)]
    previous = row["prior_profit"]
    growth = row["profit"] / previous - 1. if _positive(previous) else None
    return LeaderSignals(_wealth(short, 50), _wealth(long, 100),
                         stdev(short) if len(short) >= 50 else None, growth)


def _rank(scored):
    return [row for _, row in sorted(scored, key=lambda item: (-item[0], *_by_income(item[1])))]


def _two_duration(core, leaders, metrics):
    scores = []
    for row in leaders:
        stat = metrics[row["code"]]
        if stat.both_up and _positive(stat.volatility):
            score = min(2 * log(stat.wealth63), log(stat.wealth126)) / stat.volatility
            if _finite(score):
                scores.append((score, row))
    return _allocate(core, _select(_rank(scores), maximum=2, sector_slots=1), QUARTER)


def _financial_price_confirmation(ordinary, leaders, metrics):
    positive = [(metrics[row["code"]].profit_growth, row) for row in leaders
                if _positive(metrics[row["code"]].profit_growth)]
    confirmed = [(growth, row) for growth, row in positive if _above_one(metrics[row["code"]].wealth126)]
    return tuple(_allocate(ordinary, _select(_rank(pool), maximum=3, sector_slots=1), THIRD)
                 for pool in (confirmed, positive))


def _marginal_downside(core, leaders, metrics, daily):
    core_returns = tuple(covered_basket_returns(core, daily))
    changes, by_wealth = [], []
    for row in leaders:
        code = row["code"]
        if row["sector"] == "银行" or not metrics[code].both_up:
            continue
        pairs = [(current, stock) for current, stock in zip(core_returns, daily.get(code, ()))
                 if _finite(current) and _finite(stock)]
        if len(pairs) < 100:
            continue
        initial = fsum(min(current, 0.) ** 2 for current, _ in pairs) / len(pairs)
        blended = fsum(min(.75 * current + .25 * stock, 0.) ** 2 for current, stock in pairs) / len(pairs)
        if blended < initial:
            changes.append((initial - blended, row))
        by_wealth.append((metrics[code].wealth126, row))
    return tuple(_allocate(core, tuple(row["code"] for row in _rank(pool)[:1]), QUARTER)
                 for pool in (changes, by_wealth))


def _sector_growth(core, by_sector, metrics):
    eligible = []
    for sector, group in by_sector.items():
        if len(group) != 2 or not all(_positive(row["prior_profit"]) for row in group):
            continue
        growth = fsum(row["profit"] for row in group) / fsum(row["prior_profit"] for row in group) - 1.
        confirmed = [row for row in group if metrics[row["code"]].both_up]
        if _positive(growth) and confirmed:
            eligible.append((growth, sector, confirmed))
    order = sorted(eligible, key=lambda item: (-item[0], SECTOR_ORDER[item[1]]))[:2]
    by_growth = [min(group, key=lambda row: (-metrics[row["code"]].profit_growth, *_by_income(row)))["code"]
                 for _, _, group in order]
    by_income = [min(group, key=_by_income)["code"] for _, _, group in order]
    return tuple(_allocate(core, picks, THIRD) for picks in (by_growth, by_income))


def _protect(ordinary, daily):
    own = tuple(covered_basket_returns(ordinary, daily))
    fund = daily.get(BASE, ())
    forecasts = (
        _wealth([value for value in own[-63:] if _finite(value)], 50),
        _wealth([value for value in fund[-63:] if _finite(value)], 50),
        _wealth([value for value in own[-21:] if _finite(value)], 16),
    )
    return ({code: weight / 2 for code, weight in ordinary.items()}
            if all(_finite(value) and value < 1. for value in forecasts) else ordinary)


def leader_confirmation_weights(ordinary, seasonal, capital_core, _bank_rows, leader_rows, daily_returns):
    """Form the N pairs using the exact M market and frozen monthly leader gate."""
    daily = {code: values[-126:] for code, values in daily_returns.items()}
    _valid_returns(daily)
    leaders = list(leader_rows)
    by_sector = eligible_leader_groups(leaders)
    metrics = {row["code"]: _signals(row, daily.get(row["code"], ())) for row in leaders}
    complete = _two_duration(capital_core, leaders, metrics)

    def seasonally(weights):
        return _allocate(weights, (BASE,), Fraction(1, 2)) if seasonal != ordinary else weights

    pairs = (
        (complete, ordinary),
        tuple(seasonally(weights) for weights in _financial_price_confirmation(ordinary, leaders, metrics)),
        _marginal_downside(capital_core, leaders, metrics, daily),
        _sector_growth(capital_core, by_sector, metrics),
        (_protect(complete, daily), complete),
    )
    return {role: _ordered(weights) for role, weights in zip(ROLES, (leg for pair in pairs for leg in pair))}
