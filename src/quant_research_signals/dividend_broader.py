"""Compose the frozen broader dividend policies from one as-of cross-section."""

from collections import Counter
from dataclasses import dataclass, field
from itertools import islice
from math import isfinite

from .dividend_income import stock_slots
from .dividend_search import BASE


POOL_ROLES = ("ttm", "sector_ttm", "DIV01", "DIV02")
CANDIDATES = ("DSB01", "DSB02", "DSB03", "DSB04", "DSB05")
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))


@dataclass(frozen=True)
class Entry:
    """A name's first continuous target, in that formation's share units."""

    day: str
    formation_number: int
    dps: float


@dataclass(frozen=True)
class BroaderState:
    day: str = ""
    formation_number: int = -1
    weak_streak: int = 0
    reduced: bool = False
    entries: dict[str, Entry] = field(default_factory=dict)


def _finite(value):
    return value is not None and isfinite(value)


def _positive(value):
    return _finite(value) and value > 0


def _yield(row):
    return row["yield_ttm"]


def _dps(row):
    return _yield(row) * row["price"]


def _select(ordered, maximum=16, sector_slots=5):
    # Preserve passed ordering for zero scores and incumbent priority.
    ranked = (dict(code=row["code"], sector=row["sector"], priority=len(ordered) - i)
              for i, row in enumerate(ordered))
    return tuple(islice(stock_slots(ranked, "priority", sector_slots=sector_slots), maximum))


def _target(codes, *, reduced=False):
    units = 1 if reduced else 2
    weights = dict.fromkeys(codes, units / 40)
    weights[BASE] = (40 - units * len(codes)) / 40
    return weights


def _rank_yield(rows):
    return sorted(rows, key=lambda row: (-_yield(row), row["code"]))


def _growth(row):
    years = row.get("dps_by_year")
    if years is None or len(years) != 3 or not all(_positive(value) for value in years):
        return None
    newest, middle, oldest = years
    if newest >= middle >= oldest and newest >= 1.05 * oldest:
        return min(newest - middle, middle - oldest) / row["price"]
    return None


def _capital_available(row):
    ratios = row.get("equity_ratios")
    return ratios is not None and len(ratios) == 2 and all(_positive(ratio) for ratio in ratios)


def _breadth_state(common, previous):
    wealth = [row.get("trailing_wealth") for row in common]
    observed = [value for value in wealth if _finite(value) and value >= 0]
    if len(observed) < 30:
        return 0, previous.reduced
    breadth = sum(value > 1 for value in observed) / len(observed)
    if breadth >= .55:
        return 0, False
    if breadth >= .40:
        return 0, previous.reduced
    weak_streak = min(2, previous.weak_streak + 1)
    return weak_streak, previous.reduced or weak_streak == 2


def _seeded_targets(ordinary, previous, formation_number, restated_entry_dps):
    seeds = []
    for row in ordinary:
        code = row["code"]
        entry = previous.entries.get(code)
        if entry is None or formation_number - entry.formation_number >= 13:
            continue
        if restated_entry_dps is not None:
            comparable = restated_entry_dps(code, entry.day, entry.dps)
            if _positive(comparable) and _dps(row) < .70 * comparable:
                continue
        seeds.append(row)
    seeds.sort(key=lambda row: (previous.entries[row["code"]].formation_number, -_yield(row), row["code"]))
    seeded_codes = {row["code"] for row in seeds}
    return _select(seeds + [row for row in ordinary if row["code"] not in seeded_codes])


def broader_weights(day, rows, previous=None, *, restated_entry_dps=None):
    """Return ten ordered role targets and the next formation's signal memory.

    The caller supplies a unique stock row per name in the contemporaneous rolling
    membership pool. Unknown numeric features use None or NaN. Annual cash and book
    capital are supplied in newest-to-oldest order after the source-time checks.
    ``restated_entry_dps(code, entry_day, original_dps)`` returns a factor-adjusted
    amount in current share units, or None when units cannot be compared.
    """
    if previous is None:
        previous = BroaderState()
    if day <= previous.day:
        raise ValueError("broader dividend formations must be in chronological order")
    rows = list(rows)
    by_code = {row["code"]: row for row in rows}
    if len(by_code) != len(rows) or BASE in by_code:
        raise ValueError("expected distinct stocks in the broader dividend pool")
    common = [row for row in rows if _positive(row.get("price")) and _positive(row.get("yield_ttm"))
              and row.get("sector") not in (None, "", "未知")
              and _finite(row.get("adv20")) and row["adv20"] >= 5_000_000]
    stable = [row for row in common if _positive(row.get("stable_yield"))]
    by_floor = sorted(stable, key=lambda row: (-min(row["stable_yield"], _yield(row)), row["code"]))
    utility = [row for row in by_floor if row["sector"] == "公用事业"]
    transport = [row for row in by_floor if row["sector"] == "交通运输"]
    infrastructure = tuple(row["code"] for row in utility[:7] + transport[:8])
    composition_control = _select(by_floor, len(infrastructure), 8)
    if len(composition_control) != len(infrastructure):
        raise ValueError("infrastructure control does not match the stock budget")

    growth = {row["code"]: score for row in common if (score := _growth(row)) is not None}
    growth_pool = [row for row in common if row["code"] in growth]
    by_growth = sorted(growth_pool, key=lambda row: (-growth[row["code"]], -_yield(row), row["code"]))

    financial_pool = [row for row in by_floor if _capital_available(row)]
    capital = _select([row for row in financial_pool if min(row["equity_ratios"]) >= .30])
    quotas = Counter(by_code[code]["sector"] for code in capital)
    capital_control = _select(financial_pool, len(capital), dict(quotas))
    if Counter(by_code[code]["sector"] for code in capital_control) != quotas:
        raise ValueError("capital control does not match the candidate's industries")

    ordinary = _rank_yield(stable)
    ordinary_codes = _select(ordinary)
    weak_streak, reduced = _breadth_state(common, previous)
    formation_number = previous.formation_number + 1
    aged = _seeded_targets(ordinary, previous, formation_number, restated_entry_dps)
    entries = {code: previous.entries[code] if code in previous.entries
               else Entry(day, formation_number, _dps(by_code[code])) for code in aged}
    targets = {
        "DSB01": _target(infrastructure), "control_DSB01": _target(composition_control),
        "DSB02": _target(_select(by_growth)), "control_DSB02": _target(_select(_rank_yield(growth_pool))),
        "DSB03": _target(capital), "control_DSB03": _target(capital_control),
        "DSB04": _target(ordinary_codes, reduced=reduced), "control_DSB04": _target(ordinary_codes),
        "DSB05": _target(aged), "control_DSB05": _target(ordinary_codes),
    }
    return targets, BroaderState(day, formation_number, weak_streak, reduced, entries)
