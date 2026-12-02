"""Frozen cash-covered income and return opportunities around DSV03."""
from fractions import Fraction
from math import fsum, sqrt

from .dividend_broader import _finite
from .dividend_cash_coverage import _industry_picks, _rank
from .dividend_calendar_income import _allocate
from .dividend_income_risk import _ordered
from .dividend_sectors import NAMED_BANKS
from .dividend_sleeve_leadership import paired_windows, blend


CANDIDATES = tuple(f"DSX0{i}" for i in range(1, 6))
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))
SIXTH = Fraction(1, 6)
THIRD = Fraction(1, 3)
TWO_THIRDS = Fraction(2, 3)


def income_choices(rows, coverage_margin):
    """Use identical U eligibility and industry slots for income and covered yield."""
    eligible = [row for row in rows if row.continuous_cover]
    ordinary = _industry_picks(sorted(eligible, key=_rank))
    qualified = (row for row in eligible if row.code in coverage_margin)
    improved = _industry_picks(sorted(qualified, key=lambda row: (
        -row.yield_floor * min(1., coverage_margin[row.code] / 2.), row.code,
    )))
    return ordinary, improved


def bank_income_risk_core(core, yield_floor, daily_returns):
    """Keep the original named-bank budget and reassign it only with three valid ranks."""
    scores = []
    for code in NAMED_BANKS:
        if (core.get(code, 0.) <= 0 or code not in yield_floor or not _finite(yield_floor[code])
                or code not in daily_returns):
            continue
        values = [float(v) for v in daily_returns[code][-126:] if _finite(v)]
        if len(values) < 100 or yield_floor[code] <= 0:
            continue
        downside = sqrt(fsum(min(value, 0.)**2 for value in values) / len(values))
        scores.append((-yield_floor[code] / max(downside, .01), code))
    if len(scores) < 3:
        return core
    chosen = tuple(code for _, code in sorted(scores)[:3])
    budget = fsum(core.get(code, 0.) for code in NAMED_BANKS)
    revised = {code: weight for code, weight in core.items() if code not in NAMED_BANKS}
    revised.update({code: budget / 3. for code in chosen})
    return _ordered(revised)


def frontier_weights(sleeves, rows, margin, yield_floor, bank_daily, history):
    """Make five direct comparisons from one month's common PIT formations."""
    core, risk, rotating, earnings = (sleeves[name] for name in ("D", "L", "X", "B"))
    chosen, improved = income_choices(rows, margin)
    income = _allocate(rotating, chosen, Fraction(1, 4))
    quality = _allocate(rotating, improved, Fraction(1, 4))
    original = blend(((TWO_THIRDS, core), (THIRD, risk)))
    added = blend(((TWO_THIRDS, core), (SIXTH, risk), (SIXTH, income)))
    covered_yield = blend(((TWO_THIRDS, core), (SIXTH, risk), (SIXTH, quality)))
    observed = paired_windows(history, ("B", "D"), 63, 50)
    strong_earnings = bool(observed and observed["B"].wealth > max(1., observed["D"].wealth))
    earnings_tilt = blend(((TWO_THIRDS, core), (SIXTH, risk), (SIXTH, earnings))) if strong_earnings else original
    bank_share = fsum(core.get(code, 0.) for code in NAMED_BANKS)
    concentrated = added if bank_share >= .60 else original
    bank_core = bank_income_risk_core(core, yield_floor, bank_daily)
    bank_ranked = blend(((TWO_THIRDS, bank_core), (THIRD, risk)))
    pairs = ((added, original), (covered_yield, added), (earnings_tilt, original),
             (concentrated, added), (bank_ranked, original))
    return {role: _ordered(weights) for role, weights in zip(
        ROLES, (target for pair in pairs for target in pair)
    )}
