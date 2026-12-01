"""Build income sleeves from dividends covered by both reported profit and cash flow."""
from dataclasses import dataclass
from math import fsum, prod

from .dividend_broader import _finite, _positive
from .dividend_calendar_income import _allocate
from .dividend_income_risk import _ordered
from .dividend_sleeve_leadership import HALF, QUARTER, THIRD, blend


CANDIDATES = tuple(f"DSU0{i}" for i in range(1, 6))
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))
_QUARTER_ENDS = frozenset(("03", "06", "09", "12"))


@dataclass(frozen=True)
class IncomeSecurity:
    code: str
    sector: str
    yield_floor: float
    latest_cover: bool | None
    previous_cover: bool | None
    fiscal_year_end: str | None = None

    @property
    def continuous_cover(self):
        return self.latest_cover is True and self.previous_cover is True


def coverage(profit, operating_cash, paid_bound):
    """Separate missing inputs from a verified shortfall against paid distributions."""
    if not (_finite(profit) and _finite(operating_cash) and _positive(paid_bound)):
        return None
    return bool(profit >= paid_bound and operating_cash >= paid_bound)


def _rank(row):
    return -row.yield_floor, row.code


def _industry_picks(rows):
    names, industries = [], set()
    for row in rows:
        if row.sector in industries:
            continue
        names.append(row.code)
        industries.add(row.sector)
        if len(names) == 4:
            break
    return tuple(names)


def _market_history(daily_returns, continuous):
    observations = {}
    for row in continuous:
        values = tuple(value for value in daily_returns.get(row.code, ())[-126:] if _finite(value))
        if len(values) >= 100:
            observations[row.code] = values
    return observations


def _quarterly(day, eligible, initial, previous):
    if previous is None or day[4:6] in _QUARTER_ENDS:
        return initial
    by_code = {row.code: row for row in eligible}
    return _industry_picks(by_code[code] for code in previous if code in by_code)


def cash_coverage_weights(day, ordinary, rotating, earnings, rows, daily_returns, previous=None):
    """Select a fully funded income sleeve and compare only the frozen rules."""
    latest = sorted((row for row in rows if row.latest_cover is True), key=_rank)
    continuous = [row for row in latest if row.continuous_cover]
    observations = _market_history(daily_returns, continuous)
    initial = _industry_picks(continuous)
    screened = _industry_picks(
        row for row in continuous if row.code in observations and
        prod(1. + value for value in observations[row.code]) > 1.
    )
    top_half = [row for row in continuous[:(len(continuous) + 1) // 2] if row.code in observations]

    def downside(row):
        values = observations[row.code]
        return (fsum(min(0., value)**2 for value in values) / len(values), *_rank(row))

    defensive = _industry_picks(sorted(top_half, key=downside))
    quarterly = _quarterly(day, continuous, initial, previous)

    def portfolio(codes, rotating_share, earnings_share, income_share):
        income = _allocate(rotating, codes, QUARTER)
        return blend(((rotating_share, rotating), (earnings_share, earnings), (income_share, income)))

    def standard(codes):
        return portfolio(codes, HALF, QUARTER, QUARTER)

    standard_monthly = standard(initial)
    pairs = (
        (standard_monthly, _ordered(ordinary)),
        (portfolio(initial, QUARTER, QUARTER, HALF),
         portfolio(_industry_picks(latest), QUARTER, QUARTER, HALF)),
        (standard(screened), standard_monthly),
        (portfolio(defensive, THIRD, THIRD, THIRD),
         portfolio(_industry_picks(top_half), THIRD, THIRD, THIRD)),
        (standard(quarterly), standard_monthly),
    )
    weights = {role: target for role, target in zip(ROLES, (leg for pair in pairs for leg in pair))}
    return weights, quarterly
