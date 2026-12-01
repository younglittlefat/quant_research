"""Fixed bank-slot income challengers, evaluated from an observed formation."""
from dataclasses import dataclass
from fractions import Fraction
from itertools import groupby
from math import fsum, isfinite, prod
from statistics import median

from .dividend_broader import _finite
from .dividend_income_risk import (
    _ordered, _valid_returns, _with_base, fixed_bank_slots, named_bank_rows, stable_stock_rows,
)
from .dividend_sectors import BASE, NAMED_BANKS, _floor


CANDIDATES = tuple(f"DSF0{i}" for i in range(1, 6))
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))


def _bank_returns(codes, returns):
    if not codes:
        return ()
    basis = [returns[code] for code in sorted(codes)]
    basket = []
    for day in zip(*basis):
        known = [value for value in day if _finite(value)]
        basket.append(fsum(known) / len(known) if 5 * len(known) >= 4 * len(day) else None)
    return basket


def downside_beta(stock, peers):
    """OLS slope on paired days whose peer return is strictly negative."""
    pairs = [(x, y) for x, y in zip(peers, stock) if _finite(x) and x < 0 and _finite(y)]
    if len(pairs) < 30:
        return None
    x, y = zip(*pairs)
    if min(x) == max(x):
        return None
    xbar, ybar = fsum(x) / len(x), fsum(y) / len(y)
    variance = fsum((a - xbar) ** 2 for a in x)
    if not variance:
        return None
    slope = fsum((a - xbar) * (b - ybar) for a, b in pairs) / variance
    return slope if isfinite(slope) else None


def _tilt(ordinary, scores, *, prefer_high):
    observed = [(code, value) for code, value in scores.items() if _finite(value)]
    n = len(observed)
    if n < 2:
        return ordinary
    weights = ordinary.copy()
    first = 1
    ordered = sorted(observed, key=lambda item: item[1], reverse=prefer_high)
    for _, ties in groupby(ordered, key=lambda item: item[1]):
        group = list(ties)
        twice_rank = 2 * first + len(group) - 1
        for code, _ in group:
            weights[code] *= 1 + Fraction(n + 1 - twice_rank, 3 * (n - 1))
        first += len(group)
    return weights


def _satellite_slots(ranking):
    selected = {}
    for sector, code in ranking:
        selected.setdefault(sector, code)
        if len(selected) == 5:
            break
    return dict.fromkeys(selected.values(), Fraction(1, 20))


def _diversify(stable, banks, returns, ordinary):
    if not banks:
        return ordinary, ordinary
    benchmark = _bank_returns(banks, returns)
    floor = median(_floor(row) for row in banks.values())
    eligible = []
    for row in stable:
        code, sector = row["code"], row["sector"]
        if (row["in_rolling_pool"] and code not in NAMED_BANKS and sector != "银行" and _floor(row) >= floor):
            beta = downside_beta(returns[code], benchmark)
            if beta is not None:
                eligible.append((beta, -_floor(row), code, sector))
    ranked = sorted(eligible)
    by_income = sorted(eligible, key=lambda item: item[1:3])
    core = dict.fromkeys(banks, Fraction(1, 8))
    result = []
    for order in (ranked, by_income):
        satellite = _satellite_slots((sector, code) for _, _, code, sector in order)
        result.append(_with_base({**core, **satellite}))
    return tuple(result)


@dataclass(frozen=True)
class DriftState:
    day: str
    weights: tuple[tuple[str, float], ...]


def _drift(day, ordinary, returns, elapsed_sessions, previous):
    if previous is None or day[4:6] == "12":
        return ordinary
    old = dict(previous.weights)
    if old.keys() != ordinary.keys():
        return ordinary
    if elapsed_sessions is None or not 1 <= elapsed_sessions <= 126:
        return ordinary
    marked = {}
    for code, weight in old.items():
        series = returns.get(code, ())[-elapsed_sessions:]
        if len(series) != elapsed_sessions or not all(_finite(value) for value in series):
            return ordinary
        gross = prod(1 + value for value in series)
        if not isfinite(gross) or gross <= 0:
            return ordinary
        marked[code] = weight * gross
    total = fsum(marked.values())
    if total <= 0:
        return ordinary
    drifted = {code: wealth / total for code, wealth in marked.items()}
    if any(not (2 * slot / 3 <= drifted[code] <= 4 * slot / 3) for code, slot in ordinary.items()):
        return ordinary
    return drifted


def challenger_weights(day, rows, daily_returns, *, elapsed_sessions=None, previous=None):
    """Produce five matched pairs. Return the state of the annual drift signal separately."""
    if previous is not None and day <= previous.day:
        raise ValueError("dividend challenger formations must be strictly increasing")
    stable = stable_stock_rows(rows)
    daily_returns = {code: values[-126:] for code, values in daily_returns.items()}
    _valid_returns(daily_returns)
    banks = named_bank_rows(stable)
    ordinary = fixed_bank_slots(banks)
    book = {code: row.get("book_to_price") for code, row in banks.items()}
    downside = {code: downside_beta(daily_returns[code], _bank_returns(banks.keys() - {code}, daily_returns))
                for code in banks}
    profitability = {code: row.get("bank_asset_profitability") for code, row in banks.items()}
    diversified, diversification_control = _diversify(stable, banks, daily_returns, ordinary)
    drifted = _drift(day, ordinary, daily_returns, elapsed_sessions, previous)
    pairs = (
        (_tilt(ordinary, book, prefer_high=True), ordinary),
        (_tilt(ordinary, downside, prefer_high=False), ordinary),
        (_tilt(ordinary, profitability, prefer_high=True), ordinary),
        (diversified, diversification_control),
        (drifted, ordinary),
    )
    targets = {role: _ordered(weights) for role, weights in zip(ROLES, (leg for pair in pairs for leg in pair))}
    return targets, DriftState(day, tuple(targets["DSF05"].items()))
