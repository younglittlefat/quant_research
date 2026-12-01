"""Point-in-time competition for the dividend strategy's fixed equity slots."""
from collections import Counter
from fractions import Fraction
from math import fsum, prod, sqrt
from statistics import median

from .dividend_broader import _finite, _positive, _select
from .dividend_income_risk import (
    _ordered, _valid_returns, _with_base, fixed_bank_slots, named_bank_rows, stable_stock_rows,
)
from .dividend_sectors import _floor


CANDIDATES = tuple(f"DSG0{i}" for i in range(1, 6))
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))


def _income_order(row):
    return -_floor(row), row["code"]


def _slots(codes, count):
    return _with_base(dict.fromkeys(codes, Fraction(1, count)))


def _semi_variance(values):
    return fsum(min(value, 0.) ** 2 for value in values) / len(values)


def _bank_downside(ranked, daily):
    by_income = []
    for row in ranked[:max(3, (len(ranked) + 1) // 2)]:
        code = row["code"]
        valid = [value for value in daily[code] if _finite(value)]
        if len(valid) >= 100:
            by_income.append((sqrt(_semi_variance(valid)), *_income_order(row)))
    control = _slots((code for _, _, code in by_income[:3]), 3)
    candidate = _slots((code for _, _, code in sorted(by_income)[:3]), 3)
    return candidate, control


def _complete_window(values):
    return len(values) == 63 and all(_finite(value) for value in values)


def _fixed_weight_returns(weights, recent):
    """Mark today's complete basket over the trailing 63 sessions."""
    if not all(code in recent for code in weights):
        return None
    by_code = [recent[code] for code in weights]
    capital = [float(weight) for weight in weights.values()]
    return tuple(fsum(w * r for w, r in zip(capital, day)) for day in zip(*by_code))


def _blend_halves(first, second):
    combined = Counter(first)
    combined.update(second)
    return {code: weight / 2 for code, weight in combined.items()}


def _greedy_downside(core_returns, ranked, recent):
    """Add six slots in order, keeping unallocated slots at zero proxy return."""
    used = Counter()
    selected = []
    modeled = tuple(value / 2 for value in core_returns)
    contributions = {row["code"]: tuple(r / 12 for r in recent[row["code"]]) for row in ranked}
    remaining = list(ranked)
    while remaining and len(selected) < 6:
        def score(row):
            addition = contributions[row["code"]]
            return _semi_variance(tuple(a + b for a, b in zip(modeled, addition)))

        # Input order supplies the frozen f/code tie-break when risks are equal.
        row = min(remaining, key=score)
        code, sector = row["code"], row["sector"]
        selected.append(code)
        modeled = tuple(a + b for a, b in zip(modeled, contributions[code]))
        used[sector] += 1
        remaining = [r for r in remaining if r["code"] != code and used[r["sector"]] < 2]
    return selected


def _portfolio_downside(ordinary, banks, ranked, recent, core_returns):
    if not banks or core_returns is None:
        return ordinary, ordinary
    floor = median(_floor(row) for row in banks.values())
    comparable = [row for row in ranked if _floor(row) >= floor and row["code"] in recent]
    selected = _greedy_downside(core_returns, comparable, recent)
    by_income = _select(comparable, maximum=6, sector_slots=2)
    return (_blend_halves(ordinary, _slots(selected, 6)),
            _blend_halves(ordinary, _slots(by_income, 6)))


def _paid_growth(row):
    years = row.get("dps_by_year")
    if years is None or len(years) != 3 or not all(_positive(value) for value in years):
        return False
    newest, middle, oldest = years
    return newest >= middle >= oldest and newest > oldest


def _growth_with_price_confirmation(ranked, daily):
    comparable, confirmed = [], []
    for row in ranked:
        if not _paid_growth(row):
            continue
        valid = [value for value in daily[row["code"]] if _finite(value)]
        if len(valid) < 100:
            continue
        wealth = prod(1 + value for value in valid)
        if not _finite(wealth):
            continue
        comparable.append(row)
        if wealth > 1:
            confirmed.append(row)
    return tuple(_slots(_select(pool, maximum=6, sector_slots=2), 6) for pool in (confirmed, comparable))


def _maximum_drawdown(returns):
    peak = wealth = 1.
    loss = 0.
    for value in returns:
        wealth *= 1 + value
        peak = max(peak, wealth)
        loss = max(loss, 1 - wealth / peak)
    return loss


def _bank_drawdown_rotation(ordinary, ranked, recent, core_returns):
    ranked_nonbank = [row for row in ranked if row["sector"] != "银行"]
    satellite = _slots(_select(ranked_nonbank, maximum=4, sector_slots=1), 4)
    blended = _blend_halves(ordinary, satellite)
    satellite_returns = _fixed_weight_returns(satellite, recent)
    if core_returns is not None and satellite_returns is not None:
        if _maximum_drawdown(core_returns) > _maximum_drawdown(satellite_returns):
            return blended, blended
    return ordinary, blended


def competition_weights(rows, daily_returns):
    """Form ten ordered targets from the union of rolling membership and named banks."""
    daily = {code: values[-126:] for code, values in daily_returns.items()}
    _valid_returns(daily)
    ranked = sorted(stable_stock_rows(rows), key=_income_order)
    banks = named_bank_rows(ranked)
    by_bank_income = [row for row in ranked if row["sector"] == "银行"]
    ordinary = fixed_bank_slots(banks)
    recent = {code: values[-63:] for code, values in daily.items() if _complete_window(values[-63:])}
    core_returns = _fixed_weight_returns(ordinary, recent)
    pairs = (
        (_slots((row["code"] for row in by_bank_income[:6]), 6), ordinary),
        _bank_downside(by_bank_income, daily),
        _portfolio_downside(ordinary, banks, ranked, recent, core_returns),
        _growth_with_price_confirmation(ranked, daily),
        _bank_drawdown_rotation(ordinary, ranked, recent, core_returns),
    )
    return {role: _ordered(weights) for role, weights in zip(ROLES, (leg for pair in pairs for leg in pair))}
