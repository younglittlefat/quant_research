"""Compose the frozen sector, income and risk policies from one formation."""

from collections import Counter, defaultdict
from decimal import Decimal, localcontext
from fractions import Fraction
from math import fsum, sqrt
from statistics import median, stdev

from .dividend_broader import POOL_ROLES as POOL_ROLES
from .dividend_broader import _finite, _positive, _select
from .dividend_search import BASE as BASE


NAMED_BANKS = ("601288.SH", "601328.SH", "601398.SH", "601658.SH", "601939.SH", "601988.SH")
SECTORS = ("银行", "公用事业", "交通运输", "煤炭")
CANDIDATES = ("DSC01", "DSC02", "DSC03", "DSC04", "DSC05")
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))

_SLOT = Fraction(1, 20)
_MIN_VALID_WEIGHT = Fraction(4, 5)


def _floor(row):
    return min(row["stable_yield"], row["yield_ttm"])


def _infrastructure(by_sector):
    return {row["code"]: _SLOT for sector in SECTORS[1:3] for row in by_sector[sector][:4]}


def _with_etf(stock_weights):
    residual = 1 - sum(stock_weights.values())
    if residual:
        return {**stock_weights, BASE: residual}
    return dict(stock_weights)


def _industry_momentum(by_sector):
    medians = {}
    for sector in SECTORS:
        factors = [row.get("trailing_wealth") for row in by_sector[sector]]
        observed = [factor for factor in factors if _finite(factor) and factor >= 0]
        if len(observed) < 2:
            return dict.fromkeys(SECTORS, Fraction(1, 4))
        medians[sector] = median(observed)
    # Python sort is stable, so tied medians retain the frozen sector sequence.
    ranked = sorted(SECTORS, key=medians.__getitem__, reverse=True)
    return dict(zip(ranked, (Fraction(n, 100) for n in (35, 30, 20, 15))))


def _industry_slots(by_sector, budgets):
    return {row["code"]: budgets[sector] / 3 for sector in SECTORS for row in by_sector[sector][:3]}


def _stress_selection(stable):
    """Maximize forecast cash after halving the largest industry's contribution."""
    remaining = {r["code"]: (r["sector"], Decimal(str(_floor(r)))) for r in stable}
    used = Counter()
    sector_cash = defaultdict(Decimal)
    chosen = []
    with localcontext() as ctx:
        ctx.prec = 50
        half = Decimal("0.5")
        slot = Decimal("0.05")
        largest = Decimal(0)
        while remaining and len(chosen) < 16:
            def priority(code):
                sector, floor = remaining[code]
                cash = slot * floor
                stressed_increment = cash - half * max(largest, sector_cash[sector] + cash)
                return (-stressed_increment, -floor, code)

            # The already assigned total is identical for every possible next stock.
            code = min(remaining, key=priority)
            sector, floor = remaining.pop(code)
            chosen.append(code)
            used[sector] += 1
            sector_cash[sector] += slot * floor
            largest = max(largest, sector_cash[sector])
            if used[sector] == 5:
                remaining = {key: values for key, values in remaining.items() if values[0] != sector}
    return chosen


def _risk_scale(weights, daily_returns):
    series = [(weight, daily_returns[code]) for code, weight in weights.items() if code in daily_returns]
    if len({len(values) for _, values in series}) > 1:
        raise ValueError("expected aligned sector dividend return observations")
    observed = []
    for daily in zip(*(values[-63:] for _, values in series)):
        known = [(weight, value) for (weight, _), value in zip(series, daily) if _finite(value)]
        valid_weight = sum(weight for weight, _ in known)
        if valid_weight >= _MIN_VALID_WEIGHT:
            observed.append(fsum(float(weight) * value for weight, value in known) / float(valid_weight))
    if len(observed) < 40:
        return 1.
    annual = stdev(observed) * sqrt(252)
    return max(.50, min(1., .12 / annual)) if annual > 0 else 1.


def _quarterly_known(row):
    history = row.get("quarterly_dps")
    return history is not None and len(history) == 3 and all(
        len(year) == 4 and all(_finite(payment) and payment >= 0 for payment in year) and sum(year) > 0
        for year in history)


def _seasonal_order(rows, day):
    target_quarter = ((int(day[4:6]) - 1) // 3 + 1) % 4
    scores = {}
    for row in rows:
        cash = [year[target_quarter] for year in row["quarterly_dps"]]
        if sum(value > 0 for value in cash) >= 2:
            scores[row["code"]] = median(cash) / row["price"]
    return sorted((row for row in rows if row["code"] in scores),
                  key=lambda row: (-scores[row["code"]], -_floor(row), row["code"]))


def sector_weights(day, rows, *, daily_returns=None):
    """Return ten role targets in their frozen order, using formation-time inputs.

    The caller supplies current rows in the rolling pool plus the named banks.
    Stock rows can include trailing_wealth and a 3-year by 4-quarter quarterly_dps
    record with Q1 first. Daily returns, when supplied, end on the formation date
    and share an exchange-session axis including explicit missing observations.
    Any remainder in DSC04 represents idle cash through omitted asset weight.
    """
    rows = list(rows)
    codes = {row["code"] for row in rows}
    if len(codes) != len(rows) or BASE in codes:
        raise ValueError("expected distinct stock rows in the sector dividend pool")
    stable = sorted((row for row in rows if _positive(row.get("price")) and _positive(row.get("yield_ttm"))
                     and _positive(row.get("stable_yield")) and row.get("sector") not in (None, "", "未知")
                     and _finite(row.get("adv20")) and row["adv20"] >= 5_000_000),
                    key=lambda row: (-_floor(row), row["code"]))
    by_sector = {sector: [row for row in stable if row["sector"] == sector] for sector in SECTORS}
    known_banks = sorted(row["code"] for row in by_sector["银行"] if row["code"] in NAMED_BANKS)
    infrastructure = _infrastructure(by_sector)
    ordinary = _with_etf({**dict.fromkeys(known_banks, Fraction(1, 10)), **infrastructure})
    industry_control = dict.fromkeys(SECTORS, Fraction(1, 4))
    scale = _risk_scale(ordinary, daily_returns or {})

    seasonal_pool = [row for row in stable if row["code"] not in NAMED_BANKS and _quarterly_known(row)]
    seasonal = _select(_seasonal_order(seasonal_pool, day), 10, 3)
    seasonal_control = _select(seasonal_pool, 10, 3)
    bank_slots = dict.fromkeys(known_banks, Fraction(1, 12))

    targets = {
        "DSC01": ordinary,
        "control_DSC01": _with_etf(infrastructure),
        "DSC02": _with_etf(_industry_slots(by_sector, _industry_momentum(by_sector))),
        "control_DSC02": _with_etf(_industry_slots(by_sector, industry_control)),
        "DSC03": _with_etf(dict.fromkeys(_stress_selection(stable), _SLOT)),
        "control_DSC03": _with_etf(dict.fromkeys(_select(stable), _SLOT)),
        "DSC04": {code: float(weight) * scale for code, weight in ordinary.items()},
        "control_DSC04": ordinary,
        "DSC05": _with_etf({**bank_slots, **dict.fromkeys(seasonal, _SLOT)}),
        "control_DSC05": _with_etf({**bank_slots, **dict.fromkeys(seasonal_control, _SLOT)}),
    }
    return {role: {code: float(weight) for code, weight in target.items()}
            for role, target in targets.items()}
