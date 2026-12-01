"""Bank exposure, downside risk, income allocation and staggered dividend targets."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal, localcontext
from fractions import Fraction
from itertools import groupby
from math import fsum, isfinite, isinf, prod, sqrt
from statistics import median

from .dividend_broader import _finite, _positive, _select
from .dividend_sectors import BASE, NAMED_BANKS, _floor


CANDIDATES = tuple(f"DSD0{i}" for i in range(1, 6))
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))
SLOT = Fraction(1, 20)


def _ordered(weights):
    return {code: float(weights[code]) for code in sorted(weights, key=lambda c: (c == BASE, c))
            if weights[code] > 0}


def _with_base(stock_weights):
    remaining = 1 - sum(stock_weights.values())
    return {**stock_weights, BASE: remaining} if remaining else dict(stock_weights)


def _valid_returns(series):
    sizes = {len(values) for values in series.values()}
    if len(sizes) > 1:
        raise ValueError("unaligned dividend daily return windows")
    for values in series.values():
        if any(v is not None and (isinf(v) or v < -1) for v in values[-126:]):
            raise ValueError("invalid economic return in dividend risk window")


def covered_basket_returns(anchor, daily_returns):
    """Keep the trailing session axis, leaving days below 80% known capital blank."""
    observed = [(w, daily_returns[c][-126:]) for c, w in anchor.items() if c in daily_returns]
    for day in zip(*(values for _, values in observed)):
        valid = [(w, value) for (w, _), value in zip(observed, day) if _finite(value)]
        covered = sum(w for w, _ in valid)
        if covered >= Fraction(4, 5):
            yield fsum(float(w) * r for w, r in valid) / float(covered)
        else:
            yield None


def anchor_wealth(anchor, daily_returns):
    """Effective observations and terminal gross wealth of the current fixed-weight basket."""
    factors = [1. + value for value in covered_basket_returns(anchor, daily_returns) if value is not None]
    wealth = prod(factors) if len(factors) >= 100 else None
    if wealth is not None and not isfinite(wealth):
        raise ValueError("nonfinite dividend anchor wealth")
    return len(factors), wealth


def residual_downside(stock, base):
    """OLS with an intercept on paired days; positive residuals contribute zero."""
    pairs = [(x, y) for x, y in zip(base[-126:], stock[-126:]) if _finite(x) and _finite(y)]
    if len(pairs) < 80:
        return None
    x, y = zip(*pairs)
    if min(x) == max(x):
        return None
    n = len(x)
    xb, yb = fsum(x) / n, fsum(y) / n
    centered = [(a - xb, b - yb) for a, b in pairs]
    slope = fsum(a * b for a, b in centered) / fsum(a * a for a, _ in centered)
    score = sqrt(fsum(min(b - slope * a, 0.) ** 2 for a, b in centered) / n)
    if not isfinite(score):
        raise ValueError("nonfinite idiosyncratic downside")
    return score


def _tilt(ordinary, sectors, daily_returns):
    groups = defaultdict(list)
    weights = ordinary.copy()
    base = daily_returns.get(BASE, ())
    for code in ordinary:
        if code == BASE:
            continue
        score = residual_downside(daily_returns.get(code, ()), base)
        if score is not None:
            groups[sectors[code]].append((score, code))
    for scored in groups.values():
        n = len(scored)
        if n < 2:
            continue
        first = 1
        for _, tied_entries in groupby(sorted(scored), key=lambda item: item[0]):
            tied = list(tied_entries)
            twice_rank = 2 * first + len(tied) - 1
            weight = SLOT * (1 + Fraction(n + 1 - twice_rank, 2 * (n - 1)))
            for _, code in tied:
                weights[code] = weight
            first += len(tied)
    return weights


def _income_allocation(ranked):
    sectors = defaultdict(list)
    for row in ranked:
        sectors[row["sector"]].append((row["code"], Decimal(str(_floor(row)))))
    with localcontext() as ctx:
        ctx.prec = 50
        qualifying = [s for s, members in sectors.items() if len(members) >= 2]
        chosen = sorted(qualifying, key=lambda s: (-median(y for _, y in sectors[s]), s))[:8]
        yields = {s: (sectors[s][0][1] + sectors[s][1][1]) / 2 for s in chosen}
        budget = Decimal(".10") * len(chosen)
        remaining = budget
        allocations = {}
        cap = Decimal(".20")
        while yields:
            denominator = sum(1 / y for y in yields.values())
            provisional = {s: remaining / y / denominator for s, y in yields.items()}
            capped = [s for s in provisional if provisional[s] > cap]
            if not capped:
                allocations.update(provisional)
                break
            for s in capped:
                allocations[s] = cap
                remaining -= cap
                del yields[s]
        weighted = {code: allocations[s] / 2 for s in chosen for code, _ in sectors[s][:2]}
        control = dict.fromkeys(weighted, SLOT)
        return {**weighted, BASE: 1 - budget}, {**control, BASE: 1 - budget}


@dataclass(frozen=True)
class SleeveState:
    day: str
    formation: int
    # Each member of a sleeve represents one fixed 5% stock slot; the rest is ETF.
    sleeves: tuple[tuple[str, ...], ...]


def _stagger(day, selected, eligible, previous):
    if previous is None:
        state = SleeveState(day, 0, (selected,) * 12)
    else:
        if day <= previous.day:
            raise ValueError("income risk formations must be strictly increasing")
        refreshed = previous.formation % 12
        sleeves = tuple(selected if i == refreshed else tuple(c for c in sleeve if c in eligible)
                        for i, sleeve in enumerate(previous.sleeves))
        state = SleeveState(day, previous.formation + 1, sleeves)
    counts = Counter(code for sleeve in state.sleeves for code in sleeve)
    return _with_base({code: SLOT * count / 12 for code, count in counts.items()}), state


def stable_stock_rows(rows):
    """Apply the shared D-batch eligibility and input validation."""
    rows = list(rows)
    codes = {row["code"] for row in rows}
    if len(codes) != len(rows) or BASE in codes:
        raise ValueError("expected distinct dividend stock rows")
    stable = []
    for row in rows:
        numeric = [row[k] for k in ("price", "yield_ttm", "stable_yield", "adv20")]
        if any(x is not None and isinf(x) for x in numeric):
            raise ValueError("infinite dividend formation feature")
        if (all(_positive(x) for x in numeric) and row["adv20"] >= 5_000_000 and
                row["sector"] not in (None, "", "未知")):
            stable.append(row)
    return stable


def named_bank_rows(stable):
    banks = {r["code"]: r for r in stable if r["sector"] == "银行" and r["code"] in NAMED_BANKS}
    return {code: banks[code] for code in NAMED_BANKS if code in banks}


def fixed_bank_slots(banks):
    """Exact D-batch fixed six-bank slots before account-weight conversion."""
    return _with_base(dict.fromkeys(banks, Fraction(1, 6)))


def income_risk_weights(day, rows, daily_returns, previous=None):
    """Compose all ten targets. The runtime tags every row with its actual rolling membership."""
    stable = stable_stock_rows(rows)
    _valid_returns(daily_returns)
    banks = named_bank_rows(stable)
    bank_weights = dict.fromkeys(banks, Fraction(1, len(banks))) if banks else {BASE: Fraction(1)}
    _, wealth = anchor_wealth(bank_weights, daily_returns)
    scale = Fraction(1, 2) if wealth is not None and wealth < 1 else Fraction(1)
    ranked = sorted((r for r in stable if r["in_rolling_pool"]), key=lambda r: (-_floor(r), r["code"]))
    sectors = {r["code"]: r["sector"] for r in ranked}
    selected = _select(ranked)
    ordinary = _with_base(dict.fromkeys(selected, SLOT))
    industry, industry_control = _income_allocation(ranked)
    staggered, state = _stagger(day, selected, sectors, previous)
    targets = {
        "DSD01": bank_weights, "control_DSD01": fixed_bank_slots(banks),
        "DSD02": {c: w * scale for c, w in bank_weights.items()}, "control_DSD02": bank_weights,
        "DSD03": _tilt(ordinary, sectors, daily_returns), "control_DSD03": ordinary,
        "DSD04": industry, "control_DSD04": industry_control,
        "DSD05": staggered, "control_DSD05": ordinary,
    }
    return {role: _ordered(target) for role, target in targets.items()}, state
