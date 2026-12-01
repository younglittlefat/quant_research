"""Seasonal dividend entitlement and its matched capital-allocation controls."""
from datetime import date
from fractions import Fraction
from statistics import median

from .dividend_broader import _finite, _positive, _select
from .dividend_income_risk import (
    _ordered, _valid_returns, anchor_wealth, fixed_bank_slots, named_bank_rows, stable_stock_rows,
)
from .dividend_sectors import BASE, _floor


CANDIDATES = tuple(f"DSH0{i}" for i in range(1, 6))
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))


def historical_record_months(day):
    """Return the last three years' copies of the next calendar month."""
    year, month = int(day[:4]), int(day[4:6])
    if month == 12:
        year, month = year + 1, 1
    else:
        month += 1
    return tuple(f"{year - offset:04d}{month:02d}" for offset in (3, 2, 1))


def _is_date(value):
    if not (isinstance(value, str) and len(value) == 8 and value.isascii() and value.isdigit()):
        return False
    try:
        date(int(value[:4]), int(value[4:6]), int(value[6:]))
    except ValueError:
        return False
    return True


def record_month_amounts(day, months, events, restate):
    """Sum visible paid entitlements on the record-month axis in current units.

    Events are formed from disclosures strictly before day. A known empty month
    has zero cash. A potentially relevant malformed or unresolved event makes
    the whole three-month comparison unknown.
    """
    totals = dict.fromkeys(months, 0.)
    for record, ex, pay, cash, ambiguous in events:
        if cash == 0 and not ambiguous:
            continue
        if _is_date(ex) and ex > day:
            continue
        if not _is_date(record):
            if not _is_date(ex) or any(month <= ex[:6] for month in months):
                return None
            continue
        month = record[:6]
        if month not in totals:
            continue
        if (ambiguous or not _finite(cash) or cash < 0 or not _is_date(ex)
                or not _is_date(pay) or not record < ex <= pay):
            return None
        if pay > day:
            continue
        amount = restate(record, cash)
        if not _finite(amount) or amount < 0:
            return None
        totals[month] += amount
    return tuple(totals.values())


def record_income_score(amounts, price):
    """Yield from the median comparable amount, zero only for known nonrepeat."""
    if (amounts is None or len(amounts) != 3 or not _positive(price)
            or not all(_finite(cash) and cash >= 0 for cash in amounts)):
        return None
    if sum(_positive(cash) for cash in amounts) < 2:
        return 0.
    return median(amounts) / price


def _allocate(ordinary, selections, slot):
    core_fraction = 1 - len(selections) * slot
    weights = {code: weight * core_fraction for code, weight in ordinary.items()}
    for code in selections:
        weights[code] = weights.get(code, 0) + slot
    return weights


def _income_order(row):
    return -_floor(row), row["code"]


def _record_order(row):
    return -row["record_income_score"], *_income_order(row)


def _record_targets(ordinary, ordered):
    return _allocate(ordinary, _select(ordered, maximum=3, sector_slots=1), Fraction(1, 6))


def _price_confirmation(values):
    valid = [value for value in values[-63:] if _finite(value)]
    if len(valid) < 55:
        return None
    wealth = peak = 1.
    for value in valid:
        wealth *= 1 + value
        peak = max(peak, wealth)
    if not _finite(wealth) or not _finite(peak):
        return None
    return wealth > 1 and wealth >= .95 * peak


def _opportunity_switch(ordinary, banks, etf_score, half_etf):
    if not _positive(etf_score):
        return ordinary
    scores = {code: row.get("record_income_score") for code, row in banks.items()}
    if not all(_finite(score) for score in scores.values()):
        return ordinary
    scores[BASE] = etf_score
    core_score = sum(weight * Fraction(float(scores[code])) for code, weight in ordinary.items())
    return half_etf if Fraction(float(etf_score)) > core_score else ordinary


def seasonal_bank_anchors(stable, etf_record_score):
    """Return fixed slots, H04's opportunity switch and its static half-ETF control."""
    banks = named_bank_rows(stable)
    ordinary = fixed_bank_slots(banks)
    half_etf = _allocate(ordinary, (BASE,), Fraction(1, 2))
    return ordinary, _opportunity_switch(ordinary, banks, etf_record_score, half_etf), half_etf


def calendar_income_weights(rows, daily_returns, etf_record_score):
    """Place the five frozen seasonal mechanisms on one as-of formation."""
    daily = {code: values[-126:] for code, values in daily_returns.items()}
    _valid_returns(daily)
    stable = stable_stock_rows(rows)
    ordinary, opportunity, half_etf = seasonal_bank_anchors(stable, etf_record_score)
    etf_repeats = _positive(etf_record_score)
    full_etf = {BASE: Fraction(1)}
    _, wealth = anchor_wealth(ordinary, daily)
    trend = {code: weight / 2 for code, weight in ordinary.items()} if wealth is not None and wealth < 1 else ordinary

    repeating = [row for row in stable if _positive(row.get("record_income_score"))]
    ranked = sorted(repeating, key=_record_order)
    by_income = sorted(repeating, key=_income_order)
    comparable, confirmed = [], []
    for row in ranked:
        supported = _price_confirmation(daily[row["code"]])
        if supported is not None:
            comparable.append(row)
            if supported:
                confirmed.append(row)

    pairs = (
        (full_etf if etf_repeats else ordinary, ordinary),
        (_record_targets(ordinary, ranked), _record_targets(ordinary, by_income)),
        (full_etf if etf_repeats else trend, trend),
        (opportunity, half_etf),
        (_record_targets(ordinary, confirmed), _record_targets(ordinary, comparable)),
    )
    return {role: _ordered(weights) for role, weights in zip(ROLES, (leg for pair in pairs for leg in pair))}
