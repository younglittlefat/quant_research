"""Select positive paid-yield stocks using frozen annual earnings and capital."""
from dataclasses import dataclass
from fractions import Fraction
from statistics import median

from .dividend_broader import _finite, _positive, _select
from .dividend_calendar_income import _allocate, seasonal_bank_anchors
from .dividend_income_risk import _ordered, _with_base, named_bank_rows, stable_stock_rows
from .dividend_sectors import BASE, _floor


CANDIDATES = tuple(f"DSK0{i}" for i in range(1, 6))
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))
QUARTER_END_MONTHS = ("03", "06", "09", "12")


@dataclass(frozen=True)
class CapitalFeatures:
    bank: bool = False
    ordinary: bool = False
    profit: float | None = None
    prior_profit: float | None = None
    eps: float | None = None
    prior_eps: float | None = None
    book_per_share: float | None = None
    prior_book_per_share: float | None = None
    equity_ratio: float | None = None
    prior_equity_ratio: float | None = None
    operating_cash: float | None = None


@dataclass(frozen=True)
class DurableEarningsState:
    day: str
    selected: tuple[str, ...]
    control: tuple[str, ...]


def _income_order(row):
    return -_floor(row), row["code"]


def _rank(rows, score):
    scored = [(value, row) for row in rows if _finite(value := score(row))]
    return [row for value, row in sorted(scored, key=lambda x: (-x[0], *_income_order(x[1])))]


def _earnings_yield(row):
    capital = row["capital"]
    return capital.eps / row["price"] if _positive(capital.profit) and _positive(capital.eps) else None


def _book_growth(row):
    c = row["capital"]
    if not all(_positive(x) for x in (c.profit, c.book_per_share, c.prior_book_per_share)):
        return None
    if c.book_per_share < c.prior_book_per_share:
        return None
    return c.book_per_share / c.prior_book_per_share - 1.


def _lowest_capital_ratio(row):
    c = row["capital"]
    if not c.bank or not all(_positive(x) for x in (c.profit, c.equity_ratio, c.prior_equity_ratio)):
        return None
    return min(c.equity_ratio, c.prior_equity_ratio)


def _required_codes(ranked, count):
    return tuple(row["code"] for row in ranked[:count]) if len(ranked) >= count else ()


def _concentrate(core, codes):
    if not codes:
        return core
    bank_budget = Fraction(1) - core.get(BASE, 0)
    return _with_base(dict.fromkeys(codes, bank_budget / len(codes)))


def book_growth_target(ordinary, seasonal, named):
    """Return K02's existing named-bank equity growth target, including H04."""
    ranked = _rank((row for row in named if row["capital"].bank), _book_growth)
    weights = _concentrate(ordinary, _required_codes(ranked, 3))
    return _allocate(weights, (BASE,), Fraction(1, 2)) if seasonal != ordinary else weights


def _bank_capital_screen(stable, core):
    ranked = _rank(stable, _lowest_capital_ratio)
    upper_half = ranked[:max(3, (len(ranked) + 1) // 2)]
    result = []
    for eligible in (upper_half, ranked):
        codes = _required_codes(sorted(eligible, key=_income_order), 3)
        result.append(dict.fromkeys(codes, Fraction(1, 3)) if codes else core)
    return tuple(result)


def _cash_covered(ordinary, stable, banks):
    if not banks:
        return ordinary, ordinary
    floor = median(_floor(row) for row in banks.values())
    eligible = []
    for row in stable:
        c = row["capital"]
        if (c.ordinary and _positive(c.profit) and _finite(c.operating_cash) and c.operating_cash >= c.profit
                and _finite(_earnings_yield(row)) and _floor(row) >= floor):
            eligible.append(row)
    result = []
    for order in (_rank(eligible, _earnings_yield), sorted(eligible, key=_income_order)):
        selected = _select(order, maximum=3, sector_slots=1)
        result.append(_allocate(ordinary, selected, Fraction(1, 6)))
    return tuple(result)


def _positive_two_profits(row):
    c = row["capital"]
    return c.bank and _positive(c.profit) and _positive(c.prior_profit)


def _durable_earnings(day, banks, previous):
    still_eligible = {code for code, row in banks.items() if _positive_two_profits(row)}
    comparable = [row for code, row in banks.items() if code in still_eligible
                  and _positive(row["capital"].eps) and _positive(row["capital"].prior_eps)]
    scheduled = (previous is None or day[:4] != previous.day[:4] or day[4:6] in QUARTER_END_MONTHS)
    prior = ((), ()) if previous is None else (previous.selected, previous.control)

    def worst_yield(row):
        c = row["capital"]
        return min(c.eps, c.prior_eps) / row["price"]

    candidate, control = tuple(
        _required_codes(_rank(comparable, score), 2) if scheduled or not still_eligible.issuperset(held) else held
        for held, score in zip(prior, (worst_yield, _earnings_yield))
    )
    return DurableEarningsState(day, candidate, control)


def capital_quality_weights(day, rows, etf_record_score, previous=None):
    """Form the five K mechanisms and preserve independent quarterly membership."""
    if previous is not None and day <= previous.day:
        raise ValueError("dividend capital quality requires increasing formation days")
    stable = stable_stock_rows(rows)
    named_banks = named_bank_rows(stable)
    qualifying_banks = [row for row in named_banks.values() if row["capital"].bank]
    ordinary, seasonal, _ = seasonal_bank_anchors(stable, etf_record_score)

    def seasonally(weights):
        return _allocate(weights, (BASE,), Fraction(1, 2)) if seasonal != ordinary else weights

    current_eps = _required_codes(_rank(qualifying_banks, _earnings_yield), 3)
    book_growth = book_growth_target(ordinary, seasonal, named_banks.values())
    buffer = _bank_capital_screen(stable, ordinary)
    cash = _cash_covered(ordinary, stable, named_banks)
    state = _durable_earnings(day, named_banks, previous)
    pairs = (
        (_concentrate(ordinary, current_eps), ordinary),
        (book_growth, seasonal),
        tuple(seasonally(weights) for weights in buffer),
        tuple(seasonally(weights) for weights in cash),
        tuple(seasonally(_concentrate(ordinary, codes)) for codes in (state.selected, state.control)),
    )
    return {role: _ordered(weights) for role, weights in zip(ROLES, (leg for pair in pairs for leg in pair))}, state
