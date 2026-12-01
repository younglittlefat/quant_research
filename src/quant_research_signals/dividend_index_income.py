"""Compare distributing domestic equity index representatives with the K02 core."""
from dataclasses import dataclass
from fractions import Fraction
from math import fsum, log, prod
from statistics import median, stdev

from .dividend_broader import _finite, _positive
from .dividend_calendar_income import _allocate
from .dividend_income_risk import _ordered, _valid_returns, covered_basket_returns


INDEX_FAMILIES = ("000016.SH", "000010.SH", "000300.SH", "000905.SH", "000852.SH", "000688.SH")
FAMILY_ORDER = {code: rank for rank, code in enumerate(INDEX_FAMILIES)}
CANDIDATES = tuple(f"DSO0{i}" for i in range(1, 6))
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))


@dataclass(frozen=True)
class IndexFund:
    code: str
    index_code: str
    adv20: float
    list_date: str


@dataclass(frozen=True)
class FundHistory:
    fund: IndexFund
    wealth63: float | None
    wealth126: float | None
    peak126: float | None
    vol63: float | None
    pairs: tuple[tuple[float, float], ...]


def index_representatives(eligible):
    """Choose each family before examining historical return availability."""
    order = sorted(eligible, key=lambda fund: (-fund.adv20, fund.list_date, fund.code))
    selected = {}
    for fund in order:
        selected.setdefault(fund.index_code, fund)
    return tuple(selected[family] for family in INDEX_FAMILIES if family in selected)


def _wealth(values, minimum):
    if len(values) < minimum:
        return None
    wealth = prod(1. + value for value in values)
    return wealth if _finite(wealth) else None


def _metrics(fund, core_returns, values):
    long = [value for value in values if _finite(value)]
    short = [value for value in values[-63:] if _finite(value)]
    wealth126 = peak = None
    if len(long) >= 100:
        level = peak = 1.
        for value in long:
            level *= 1. + value
            peak = max(peak, level)
        if _finite(level) and _finite(peak):
            wealth126 = level
        else:
            peak = None
    pairs = tuple((core, own) for core, own in zip(core_returns, values) if _finite(core) and _finite(own))
    return FundHistory(fund, _wealth(short, 50), wealth126, peak, stdev(short) if len(short) >= 50 else None, pairs)


def _up(value):
    return _finite(value) and value > 1.


def _by_score(rows):
    return [row for _, row in sorted(rows, key=lambda item: (-item[0], FAMILY_ORDER[item[1].fund.index_code]))]


def _leading(core, histories):
    qualified = []
    for stat in histories:
        if len(stat.pairs) < 100 or not _up(stat.wealth63):
            continue
        bank_w, fund_w = (prod(1. + value for value in values) for values in zip(*stat.pairs))
        if _up(fund_w) and 0 < bank_w < fund_w:
            ratio = fund_w / bank_w
            if _finite(ratio):
                qualified.append((ratio, stat))
    return _allocate(core, tuple(stat.fund.code for stat in _by_score(qualified)[:2]), Fraction(1, 6))


def _downside(core, histories):
    improvements, matched = [], []
    for stat in histories:
        if len(stat.pairs) < 100 or not _up(stat.wealth126):
            continue
        initial = fsum(min(bank, 0.) ** 2 for bank, _ in stat.pairs) / len(stat.pairs)
        blended = fsum(min(.75 * bank + .25 * own, 0.) ** 2 for bank, own in stat.pairs) / len(stat.pairs)
        if blended < initial:
            improvements.append((initial - blended, stat))
        matched.append((stat.wealth126, stat))
    return tuple(_allocate(core, tuple(item.fund.code for item in _by_score(pool)[:1]), Fraction(1, 4))
                 for pool in (improvements, matched))


def _size_group(core, histories):
    large, small = [], []
    for stat in histories:
        if stat.wealth126 is not None:
            group = large if FAMILY_ORDER[stat.fund.index_code] < 3 else small
            group.append(stat)
    if not large or not small:
        return core, core
    large_median = median(stat.wealth126 for stat in large)
    small_median = median(stat.wealth126 for stat in small)
    if large_median == small_median or max(large_median, small_median) <= 1.:
        return core, core
    winner = large if large_median > small_median else small
    finalists = [stat for stat in winner if _up(stat.wealth63)]
    by_return = ((stat.wealth126, stat) for stat in finalists)
    by_liquidity = ((stat.fund.adv20, stat) for stat in finalists)
    return tuple(_allocate(core, tuple(stat.fund.code for stat in _by_score(pool)[:1]), Fraction(1, 2))
                 for pool in (by_return, by_liquidity))


def _breadth_switch(ordinary, histories, core_returns):
    valid = [stat.wealth63 for stat in histories if _finite(stat.wealth63)]
    if len(valid) >= 2 and 2 * sum(value < 1. for value in valid) > len(valid):
        core = _wealth([value for value in core_returns[-63:] if _finite(value)], 50)
        if _finite(core) and core < 1.:
            return {code: weight / 2 for code, weight in ordinary.items()}
    return ordinary


def _near_high(core, histories):
    comparable = []
    for stat in histories:
        if _up(stat.wealth126) and _up(stat.wealth63) and _positive(stat.vol63):
            score = log(stat.wealth126) / stat.vol63
            if _finite(score):
                comparable.append((score, stat))
    guarded = [(score, stat) for score, stat in comparable if stat.wealth126 >= .95 * stat.peak126]
    return tuple(_allocate(core, tuple(stat.fund.code for stat in _by_score(pool)[:1]), Fraction(1, 3))
                 for pool in (guarded, comparable))


def index_income_weights(ordinary, capital_core, representatives, daily_returns):
    """Use the supplied single representative per family. No return-window backfill."""
    reps = list(representatives)
    if (any(fund.index_code not in FAMILY_ORDER for fund in reps)
            or len({fund.index_code for fund in reps}) != len(reps)
            or len({fund.code for fund in reps}) != len(reps)):
        raise ValueError("invalid dividend index family representatives")
    daily = {code: values[-126:] for code, values in daily_returns.items()}
    _valid_returns(daily)
    core_returns = tuple(covered_basket_returns(capital_core, daily))
    histories = [_metrics(fund, core_returns, daily.get(fund.code, ())) for fund in reps]
    leader = _leading(capital_core, histories)
    pairs = (
        (leader, ordinary),
        _downside(capital_core, histories),
        _size_group(capital_core, histories),
        (_breadth_switch(leader, histories, core_returns), leader),
        _near_high(capital_core, histories),
    )
    return {role: _ordered(weights) for role, weights in zip(ROLES, (leg for pair in pairs for leg in pair))}
