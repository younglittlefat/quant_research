"""Monthly whole-market profit-leader membership and its matched portfolios."""
from dataclasses import dataclass
from fractions import Fraction
from math import fsum, prod
from statistics import median

from .dividend_broader import _finite, _positive, _select
from .dividend_calendar_income import _allocate
from .dividend_income_risk import _ordered, _valid_returns, _with_base, covered_basket_returns
from .dividend_sectors import BASE, _floor


# An admitted pre-split SW vintage has one mining sector competing for two seats.
LEADER_SECTORS = ("银行", "煤炭", "石油石化", "公用事业", "交通运输", "通信", "食品饮料", "采掘")
SECTOR_ORDER = {sector: rank for rank, sector in enumerate(LEADER_SECTORS)}
NETWORK_SECTORS = ("公用事业", "交通运输", "通信")
CANDIDATES = tuple(f"DSM0{i}" for i in range(1, 6))
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))


@dataclass(frozen=True)
class ProfitLeader:
    code: str
    sector: str
    profit: float
    prior_profit: float | None


def monthly_profit_leaders(rows):
    """Take two PIT profit leaders per industry before any daily quote gate."""
    groups = {sector: [] for sector in LEADER_SECTORS}
    for row in rows:
        if row["sector"] in groups and all(_positive(row[name]) for name in ("price", "yield_ttm", "stable_yield", "profit")):
            groups[row["sector"]].append(ProfitLeader(row["code"], row["sector"], row["profit"], row.get("prior_profit")))
    return tuple(leader for group in groups.values()
                 for leader in sorted(group, key=lambda item: (-item.profit, item.code))[:2])


def _by_income(row):
    return -_floor(row), row["code"]


def _diversified(ordinary, by_sector):
    representatives = [min(group, key=_by_income) for group in by_sector.values() if group]
    ranked = sorted(representatives, key=lambda row: (-_floor(row), SECTOR_ORDER[row["sector"]]))
    return _allocate(ordinary, tuple(row["code"] for row in ranked[:4]), Fraction(1, 8))


def _networks(ordinary, by_sector):
    groups = [by_sector[sector] for sector in NETWORK_SECTORS if by_sector[sector]]
    by_profit = [min(group, key=lambda row: (-row["profit"], *_by_income(row)))["code"] for group in groups]
    by_income = [min(group, key=_by_income)["code"] for group in groups]
    return tuple(_allocate(ordinary, selected, Fraction(1, 6)) for selected in (by_profit, by_income))


def _profit_persistence(rows):
    comparable = sorted((row for row in rows if _positive(row["profit"]) and _positive(row["prior_profit"])),
                        key=_by_income)
    growing = [row for row in comparable if row["profit"] >= row["prior_profit"]]
    return tuple(_with_base(dict.fromkeys(_select(ordered, maximum=4, sector_slots=1), Fraction(1, 4)))
                 for ordered in (growing, comparable))


def _sector_trends(core, by_sector, bank_returns, daily):
    candidates = []
    for sector, group in by_sector.items():
        if len(group) != 2:
            continue
        first, second = (daily.get(row["code"], ())[-126:-21] for row in group)
        pairs = [(bank, (a + b) / 2) for bank, a, b in zip(bank_returns[-126:-21], first, second)
                 if all(_finite(value) for value in (bank, a, b))]
        if len(pairs) < 80:
            continue
        bank_wealth, industry_wealth = (prod(1. + v for v in values) for values in zip(*pairs))
        if 0 < bank_wealth < industry_wealth and _finite(industry_wealth) and industry_wealth > 1:
            ratio = industry_wealth / bank_wealth
            if _finite(ratio):
                candidates.append((ratio, sector))
    ranked = sorted(candidates, key=lambda pair: (-pair[0], SECTOR_ORDER[pair[1]]))
    picks = tuple(row["code"] for _, sector in ranked[:2] for row in by_sector[sector])
    return _allocate(core, picks, Fraction(1, 8))


def _down_days(core, leaders, bank_rows, bank_returns, daily):
    if not bank_rows:
        return core, core
    floor = median(_floor(row) for row in bank_rows)
    comparable = []
    for row in leaders:
        if row["sector"] == "银行" or _floor(row) < floor:
            continue
        own = daily.get(row["code"], ())[-126:]
        valid = [value for value in own if _finite(value)]
        if len(valid) < 100:
            continue
        wealth = prod(1. + value for value in valid)
        if not _finite(wealth) or wealth <= 1:
            continue
        down = [value for bank, value in zip(bank_returns, own)
                if _finite(bank) and bank < 0 and _finite(value)]
        if len(down) >= 30:
            comparable.append((fsum(down) / len(down), row))
    by_downside = [row for _, row in sorted(comparable, key=lambda item: (-item[0], *_by_income(item[1])))]
    by_income = sorted((row for _, row in comparable), key=_by_income)
    return tuple(_allocate(core, _select(ordered, maximum=2, sector_slots=1), Fraction(1, 4))
                 for ordered in (by_downside, by_income))


def eligible_leader_groups(leaders):
    """Group known monthly seats without admitting replacements."""
    if len({row["code"] for row in leaders}) != len(leaders):
        raise ValueError("duplicate monthly profit leader")
    by_sector = {sector: [row for row in leaders if row["sector"] == sector] for sector in LEADER_SECTORS}
    if any(len(group) > 2 for group in by_sector.values()) or sum(map(len, by_sector.values())) != len(leaders):
        raise ValueError("unexpected industry membership for monthly profit leaders")
    return by_sector


def profit_leader_weights(ordinary, seasonal, capital_core, bank_rows, leader_rows, daily_returns):
    """Build five matched pairs from only this month's already selected, tradable leaders."""
    daily = {code: values[-126:] for code, values in daily_returns.items()}
    _valid_returns(daily)
    leaders = list(leader_rows)
    by_sector = eligible_leader_groups(leaders)
    bank_returns = tuple(covered_basket_returns(ordinary, daily))

    def seasonally(weights):
        return _allocate(weights, (BASE,), Fraction(1, 2)) if seasonal != ordinary else weights

    pairs = (
        (_diversified(ordinary, by_sector), ordinary),
        tuple(seasonally(weights) for weights in _networks(ordinary, by_sector)),
        tuple(seasonally(weights) for weights in _profit_persistence(leaders)),
        (_sector_trends(capital_core, by_sector, bank_returns, daily), capital_core),
        _down_days(capital_core, leaders, bank_rows, bank_returns, daily),
    )
    return {role: _ordered(weights) for role, weights in zip(ROLES, (leg for pair in pairs for leg in pair))}
