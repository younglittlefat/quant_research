"""Score one contemporaneous A-share dividend cross-section and its controls."""

from itertools import groupby
from math import isfinite, sqrt

from .dividend_income import stock_slots


BASE = "510880.SH"
POOL_ROLES = ("ttm", "sector_ttm", "DIV01")
CANDIDATES = ("DSS01", "DSS02", "DSS03", "DSS04", "DSS05")
ROLES = tuple(role for candidate in CANDIDATES for role in (candidate, "control_" + candidate))


def _finite(value):
    return value is not None and isfinite(value)


def _positive(value):
    return _finite(value) and value > 0


def _target(ordered):
    # Assign ordinal priorities so zero surplus and seeded incumbents keep their rank.
    ranked = [dict(code=row["code"], sector=row["sector"], priority=len(ordered) - i)
              for i, row in enumerate(ordered)]
    weights = stock_slots(ranked, "priority", sector_slots=4)
    vacant = 20 - len(weights)
    if vacant:
        weights[BASE] = vacant / 20
    return weights


def _rank(rows, key):
    return sorted(rows, key=lambda row: (-key(row), row["code"]))


def _yield(row):
    return row["yield_ttm"]


def _income_floor(row):
    return min(row["stable_yield"], _yield(row))


def _downside_adjusted(rows):
    eligible = [row for row in rows if _positive(row.get("stable_yield"))
                and _finite(row.get("downside_rms")) and row["downside_rms"] >= 0]
    by_risk = _rank(eligible, lambda row: _income_floor(row) / max(.005, row["downside_rms"]))
    return by_risk, _rank(eligible, _income_floor)


def _seasoned_cheapness(rows):
    eligible = [row for row in rows if _positive(row.get("prior_yield_median"))
                and _positive(row.get("prior_paid_dps_median"))
                and _yield(row) * row["price"] >= .9 * row["prior_paid_dps_median"]]
    by_cheapness = _rank(eligible, lambda row: _yield(row) * max(
        .67, min(1.5, _yield(row) / row["prior_yield_median"])))
    return by_cheapness, _rank(eligible, _yield)


def _retained_operating_cash(rows):
    eligible = [row for row in rows if _finite(row.get("surplus_on_assets"))
                and row["surplus_on_assets"] >= 0]
    by_surplus = _rank(eligible, lambda row: sqrt(_yield(row) * row["surplus_on_assets"]))
    return by_surplus, _rank(eligible, _yield)


def _twice_mean_ranks(rows, key):
    """Use integer ranks to preserve mathematical ties after adding percentiles."""
    scores = {}
    offset = 0
    for _, tied in groupby(sorted(rows, key=key), key=key):
        group = list(tied)
        rank = 2 * offset + len(group) + 1
        scores.update((row["code"], rank) for row in group)
        offset += len(group)
    return scores


def _relative_strength(rows):
    eligible = [row for row in rows if _finite(row.get("relative_strength"))]
    yield_rank = _twice_mean_ranks(eligible, _yield)
    relative_rank = _twice_mean_ranks(eligible, lambda row: row["relative_strength"])
    # The two ranks share denominator 4N after averaging their percentiles.
    by_strength = _rank(eligible, lambda row: yield_rank[row["code"]] + relative_rank[row["code"]])
    return by_strength, _rank(eligible, _yield)


def search_weights(rows, previous_dss05=()):
    """Return ordered target weights for five hypotheses and their matched controls.

    Rows come only from the contemporaneous prior-role pool. Historical features supplied
    separately per row must already respect the formation cutoff. The prior DSS05 target
    names carry signal memory across formations independently of account fills.
    """
    rows = list(rows)
    codes = {row["code"] for row in rows}
    if len(codes) != len(rows) or BASE in codes:
        raise ValueError("expected distinct stock rows in the contemporaneous pool")
    common = [row for row in rows if _positive(row.get("price")) and _positive(row.get("yield_ttm"))
              and row.get("sector") not in (None, "", "未知")
              and _finite(row.get("adv20")) and row["adv20"] >= 5_000_000]

    by_yield = _rank(common, _yield)
    incumbents = set(previous_dss05)
    seeded = [row for row in by_yield[:30] if row["code"] in incumbents]
    seeded_codes = {row["code"] for row in seeded}
    buffered = seeded + [row for row in by_yield if row["code"] not in seeded_codes]
    pairs = (_downside_adjusted(common), _seasoned_cheapness(common), _retained_operating_cash(common),
             _relative_strength(common), (buffered, by_yield))
    return {role: _target(order) for role, order in zip(ROLES, (order for pair in pairs for order in pair))}
