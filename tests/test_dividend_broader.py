from collections import Counter

import pytest

from quant_research_signals.dividend_broader import BASE, ROLES, broader_weights


def stock(code, **changes):
    return {"code": code, "sector": code, "price": 10., "yield_ttm": .06,
            "stable_yield": .05, "adv20": 5_000_000., "dps_by_year": None,
            "equity_ratios": None, "trailing_wealth": None, **changes}


def test_infrastructure_budgets_industry_order_and_matched_control_count():
    utility = [stock(f"U{i}", sector="公用事业") for i in range(9)]
    transport = [stock(f"T{i}", sector="交通运输", stable_yield=.08, yield_ttm=.09) for i in range(9)]
    others = [stock(f"A{i}", sector="煤炭", stable_yield=.10, yield_ttm=.11) for i in range(9)]
    targets, _ = broader_weights("20191231", transport + utility + others)
    assert tuple(targets) == ROLES
    assert list(targets["DSB01"]) == [*(f"U{i}" for i in range(7)), *(f"T{i}" for i in range(8)), BASE]
    assert list(targets["control_DSB01"]) == [*(f"A{i}" for i in range(8)), *(f"T{i}" for i in range(7)), BASE]
    assert targets["DSB01"][BASE] == targets["control_DSB01"][BASE] == .25


def test_growth_needs_three_years_and_two_nondecreases_and_ranks_zero_growth():
    base = dict(dps_by_year=(6, 4, 2), stable_yield=None)
    stocks = [stock("A", yield_ttm=.08, **base), stock("B", yield_ttm=.06, **base),
              stock("C", yield_ttm=.10, dps_by_year=(5, 4, 4)),
              stock("D", yield_ttm=.20, dps_by_year=(5, 3, 4)),
              stock("E", yield_ttm=.20, dps_by_year=(1.04, 1.02, 1.)),
              stock("F", yield_ttm=.20, dps_by_year=(2., None, 1.))]
    targets, _ = broader_weights("20191231", stocks)
    assert list(targets["DSB02"]) == ["A", "B", "C", BASE]
    assert list(targets["control_DSB02"]) == ["C", "A", "B", BASE]


def test_capital_control_matches_exact_industry_slots_and_global_priority():
    rows = [stock("U1", sector="公用事业", equity_ratios=(.55, .21), yield_ttm=.12, stable_yield=.10),
            stock("T1", sector="交通运输", equity_ratios=(.30, .30), yield_ttm=.10, stable_yield=.09),
            stock("U2", sector="公用事业", equity_ratios=(.30, .38), yield_ttm=.09, stable_yield=.08),
            stock("U3", sector="公用事业", equity_ratios=(.39, .38)),
            stock("U4", sector="公用事业", equity_ratios=(.49, 0), yield_ttm=.12, stable_yield=.12),
            stock("C1", sector="煤炭", equity_ratios=(.29, .30), yield_ttm=.15, stable_yield=.15)]
    targets, _ = broader_weights("20191231", rows)
    assert list(targets["DSB03"]) == ["T1", "U2", "U3", BASE]
    assert list(targets["control_DSB03"]) == ["U1", "T1", "U2", BASE]


def test_breadth_missing_breaks_streak_and_middle_values_hold_previous_state():
    def breadth(n, count=40):
        return [stock(f"S{i:02}", trailing_wealth=1.1 if i < n else 1.0 if i < count else None)
                for i in range(40)]

    state = None
    dates = ("20191231", "20200123", "20200228", "20200331", "20200430", "20200529", "20200630")
    cases = ((15, 40, False, 1), (0, 29, False, 0), (15, 40, False, 1), (15, 40, True, 2),
             (0, 29, True, 0), (16, 40, True, 0), (22, 40, False, 0))
    for day, (above, count, reduced, streak) in zip(dates, cases):
        targets, state = broader_weights(day, breadth(above, count), state)
        assert state.reduced == reduced
        assert state.weak_streak == streak
        assert list(targets["DSB04"]) == list(targets["control_DSB04"])
        assert targets["control_DSB04"] == targets["control_DSB05"]
        assert targets["DSB04"]["S00"] == (.025 if reduced else .05)
        assert targets["DSB04"][BASE] == (.60 if reduced else .20)


def test_commitment_tracks_age_and_resets_only_after_true_exit():
    other = [stock(f"S{i:02}", yield_ttm=.08) for i in range(16)]
    old = stock("OLD", yield_ttm=.16)
    _, state = broader_weights("20200131", other + [old])
    original = state.entries["OLD"]
    old = stock("OLD", yield_ttm=.06)
    for month in range(2, 15):
        day = f"{2020 + (month-1)//12:04}{(month-1)%12 + 1:02}28"
        targets, state = broader_weights(day, other + [old], state)
        assert "OLD" not in targets["control_DSB05"]
        if month <= 13:
            assert state.entries["OLD"] == original
            assert "OLD" in targets["DSB05"]
        else:
            assert "OLD" not in targets["DSB05"] and "OLD" not in state.entries
    _, state = broader_weights("20210331", [stock("OLD", yield_ttm=.07)], state)
    assert state.entries["OLD"].day == "20210331"
    assert state.entries["OLD"].dps == pytest.approx(.70)


def test_dps_cut_uses_entry_share_basis_and_unknown_units_only_skip_cut_test():
    current = [stock(f"S{i:02}", yield_ttm=.12) for i in range(16)] + [stock("OLD", yield_ttm=.06, price=5.)]
    _, state = broader_weights("20191231", [stock("OLD", price=10., yield_ttm=.10)])

    def double_shares(code, entry_day, entry_dps):
        assert (code, entry_day, entry_dps) == ("OLD", "20191231", 1.)
        return entry_dps / 2

    cut, _ = broader_weights("20200123", current, state, restated_entry_dps=double_shares)
    assert "OLD" not in cut["DSB05"]
    current[-1] = stock("OLD", yield_ttm=.07, price=5.)
    maintained, next_state = broader_weights("20200123", current, state, restated_entry_dps=double_shares)
    assert "OLD" in maintained["DSB05"]  # Exactly 70% is not an early cut.
    assert next_state.entries["OLD"] == state.entries["OLD"]
    current[-1] = stock("OLD", yield_ttm=.06, price=5.)
    unknown, _ = broader_weights("20200123", current, state, restated_entry_dps=lambda *args: None)
    assert "OLD" in unknown["DSB05"]
    current[-1] = stock("OLD", yield_ttm=.06, price=5., stable_yield=None)
    lost_stability, _ = broader_weights("20200123", current, state, restated_entry_dps=lambda *args: None)
    assert "OLD" not in lost_stability["DSB05"]


def test_reselected_name_keeps_entry_date_and_all_roles_respect_common_constraints():
    _, state = broader_weights("20191231", [stock("A", yield_ttm=.10)])
    rows = [stock("A", yield_ttm=.06), stock("small", adv20=4_999_999.), stock("unknown", sector="未知"),
            stock("unpaid", yield_ttm=0.), stock("no_quote", price=None)]
    targets, next_state = broader_weights("20200123", rows, state, restated_entry_dps=lambda *args: 1.)
    assert next_state.entries["A"] == state.entries["A"]
    for weights in targets.values():
        assert set(weights).isdisjoint({"small", "unknown", "unpaid", "no_quote"})
        assert sum(weights.values()) == pytest.approx(1.)
    with pytest.raises(ValueError, match="chronological"):
        broader_weights("20191231", rows, state)


def test_seeding_is_oldest_then_current_yield_inside_current_industry_caps():
    old = [stock(f"O{i}", yield_ttm=.06, sector=f"old{i}") for i in range(5)]
    _, state = broader_weights("20191231", old)
    recent = [stock(f"R{i}", yield_ttm=.08, sector=f"recent{i}") for i in range(5)]
    _, state = broader_weights("20200123", old + recent, state)
    candidates = [{**row, "sector": "通信"} for row in old + recent]
    result, _ = broader_weights("20200228", candidates, state)
    assert list(result["DSB05"]) == [*(f"O{i}" for i in range(5)), BASE]
    assert Counter(result["control_DSB05"].values()) == Counter({.05: 5, .75: 1})


def test_no_eligible_stocks_has_ten_independent_all_etf_targets():
    result, _ = broader_weights("20191231", [])
    assert tuple(result) == ROLES
    assert all(weights == {BASE: 1.} for weights in result.values())
    assert len({id(weights) for weights in result.values()}) == 10
