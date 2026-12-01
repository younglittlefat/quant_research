from math import sqrt
from statistics import stdev

import pytest

from quant_research_signals.dividend_sectors import BASE, NAMED_BANKS, ROLES, SECTORS, sector_weights


def stock(code, **features):
    return {"code": code, "sector": "其他", "price": 10., "yield_ttm": .13, "stable_yield": .05,
            "adv20": 5_000_000., "trailing_wealth": None, "quarterly_dps": None, **features}


def test_named_banks_have_fixed_slots_and_precede_infrastructure():
    banks = [stock(code, sector=SECTORS[0], stable_yield=.12 - i / 100)
             for i, code in enumerate(reversed(NAMED_BANKS))]
    banks[0]["stable_yield"] = None
    banks[1]["sector"] = SECTORS[3]
    utility = [stock(f"U{i}", sector=SECTORS[1], stable_yield=.05 + i / 100) for i in range(6)]
    transport = [stock("T", sector=SECTORS[2], stable_yield=.12)]
    targets = sector_weights("20191231", transport + banks + utility + [stock("other-bank", sector=SECTORS[0])])
    assert tuple(targets) == ROLES
    assert list(targets["DSC01"]) == [*NAMED_BANKS[:4], "U5", "U4", "U3", "U2", "T", BASE]
    assert targets["DSC01"][BASE] == .35
    assert list(targets["control_DSC01"]) == ["U5", "U4", "U3", "U2", "T", BASE]
    assert targets["control_DSC01"][BASE] == .75
    assert targets["control_DSC04"] == targets["DSC01"]


def test_industry_momentum_uses_all_stable_names_but_keeps_floor_rank_in_each_sector():
    sector_scores = ((.60, .70, .80, .90, 3.5),
                     (.60, .70, .80, 4.5, 5.5),
                     (1., 2., 3., 4., 5.),
                     (1.5, 1.5, 1.5, 1.5, 1.5))
    rows = [stock(f"S{sector}{i}", sector=label, stable_yield=.10 - i / 100, trailing_wealth=score)
            for sector, (label, scores) in enumerate(zip(SECTORS, sector_scores))
            for i, score in enumerate(scores)]
    targets = sector_weights("20191231", list(reversed(rows)))
    candidate = targets["DSC02"]
    control = targets["control_DSC02"]
    assert list(candidate) == list(control) == [f"S{s}{i}" for s in range(4) for i in range(3)]
    for s, budget in enumerate((.20, .15, .35, .30)):
        assert sum(candidate[f"S{s}{i}"] for i in range(3)) == pytest.approx(budget)
        assert sum(control[f"S{s}{i}"] for i in range(3)) == pytest.approx(.25)


def test_industry_ties_use_frozen_order_and_missing_industry_keeps_quarter_budgets():
    rows = [stock(f"S{sector}{i}", sector=label, trailing_wealth=1.)
            for sector, label in enumerate(SECTORS) for i in range(2)]
    targets = sector_weights("20191231", rows)
    assert list(targets["DSC02"]) == [f"S{s}{i}" for s in range(4) for i in range(2)] + [BASE]
    assert [targets["DSC02"][f"S{s}0"] for s in range(4)] == pytest.approx([.35 / 3, .30 / 3, .20 / 3, .15 / 3])
    assert targets["DSC02"][BASE] == pytest.approx(1 / 3)
    rows[-1]["trailing_wealth"] = None
    fallback = sector_weights("20191231", rows)
    assert fallback["DSC02"] == fallback["control_DSC02"]


def test_stressed_dividend_selection_changes_order_and_handles_decimal_ties():
    rows = [stock("A", sector=SECTORS[0], stable_yield=.10),
            stock("B", sector=SECTORS[0], stable_yield=.09),
            stock("C", sector=SECTORS[1], stable_yield=.06)]
    targets = sector_weights("20191231", rows)
    assert list(targets["DSC03"]) == ["A", "C", "B", BASE]
    assert list(targets["control_DSC03"]) == ["A", "B", "C", BASE]
    tied = [stock("Z0", sector=SECTORS[0], stable_yield=.31, yield_ttm=.31),
            stock("Z1", sector=SECTORS[0], stable_yield=.28, yield_ttm=.28),
            stock("A0", sector=SECTORS[1], stable_yield=.14, yield_ttm=.14),
            stock("A1", sector=SECTORS[1], stable_yield=.14, yield_ttm=.14)]
    assert list(sector_weights("20191231", tied)["DSC03"]) == ["Z0", "Z1", "A0", "A1", BASE]


def test_stressed_picks_and_control_use_same_sixteen_slots_and_five_per_industry():
    rows = [stock(f"S{s}{i}", sector=sector, stable_yield=.10 - s / 100 - i / 1000)
            for s, sector in enumerate(SECTORS) for i in range(8)]
    targets = sector_weights("20191231", rows)
    for role in ("DSC03", "control_DSC03"):
        weights = targets[role]
        assert len(weights) == 17
        assert weights[BASE] == .20
        assert all(sum(code.startswith(f"S{s}") for code in weights) <= 5 for s in range(4))


def test_risk_target_renormalizes_valid_daily_weights_and_keeps_scaled_etf_and_cash():
    bank = stock(NAMED_BANKS[0], sector=SECTORS[0])
    returns = ([.01, -.01] * 20) + [None] * 23
    scale = .12 / (stdev(returns[:40]) * sqrt(252))
    targets = sector_weights("20191231", [bank], daily_returns={BASE: returns})
    assert targets["control_DSC04"] == {bank["code"]: .10, BASE: .90}
    assert targets["DSC04"] == pytest.approx({bank["code"]: scale * .10, BASE: scale * .90})
    assert sum(targets["DSC04"].values()) == pytest.approx(scale)
    assert sum(targets["DSC04"].values()) < 1
    targets = sector_weights("20191231", [bank], daily_returns={BASE: returns[1:] + [None]})
    assert targets["DSC04"] == targets["control_DSC04"]  # Only 39 dates.


def test_risk_target_accepts_exactly_eighty_percent_and_ignores_earlier_returns():
    rows = [stock(code, sector=SECTORS[0]) for code in NAMED_BANKS]
    rows += [stock(f"T{i}", sector=SECTORS[2]) for i in range(4)]
    returns = {row["code"]: [1.] * 100 + [.10, -.10] * 31 + [.10] for row in rows}
    targets = sector_weights("20191231", rows, daily_returns=returns)
    assert targets["control_DSC04"][BASE] == .20
    assert targets["DSC04"][BASE] == .10
    assert sum(targets["DSC04"].values()) == pytest.approx(.50)
    returns.pop(rows[-1]["code"])
    targets = sector_weights("20191231", rows, daily_returns=returns)
    assert targets["DSC04"] == targets["control_DSC04"]  # 75% available.
    returns = {row["code"]: [1., -1.] * 50 + [.10] * 63 for row in rows}
    targets = sector_weights("20191231", rows, daily_returns=returns)
    assert targets["DSC04"] == targets["control_DSC04"]  # Zero sample volatility.


def test_seasonality_uses_next_calendar_quarter_and_same_complete_control_pool():
    known_q2 = ((0., .9, .1, 0.), (0., 0., .1, 0.), (0., .8, .1, 0.))
    known_q1 = ((.12, 0., 0., 0.), (0., 0., .10, 0.), (.12, 0., 0., 0.))
    no_repeat = ((0., 0., .1, .3), (0., .10, .10, 0.), (0., 0., .1, 0.))
    bad = ((1., 1., 0., 0.), (1., 1., 0., 0.), (None, 1., 0., 0.))
    bank = stock(NAMED_BANKS[0], sector=SECTORS[0])
    rows = [bank, stock("A", quarterly_dps=known_q2),
            stock("B", quarterly_dps=known_q2, price=5., stable_yield=.02),
            stock("C", quarterly_dps=known_q1), stock("D", quarterly_dps=no_repeat, stable_yield=.09),
            stock("E", quarterly_dps=bad, stable_yield=.12)]
    q2 = sector_weights("20200131", rows)
    assert list(q2["DSC05"]) == [bank["code"], "B", "A", BASE]
    assert q2["DSC05"][bank["code"]] == pytest.approx(1 / 12)
    assert list(q2["control_DSC05"]) == [bank["code"], "D", "A", "C", BASE]
    assert list(sector_weights("20191231", rows)["DSC05"]) == [bank["code"], "C", BASE]
    assert list(sector_weights("20200630", rows)["DSC05"]) == [bank["code"], "B", "D", "A", BASE]


def test_common_invalid_rows_and_empty_season_keep_etf_budget():
    rows = [stock("A", yield_ttm=0.), stock("B", price=None), stock("C", adv20=4_999_999.),
            stock("D", sector="未知"), stock("E", stable_yield=0.)]
    targets = sector_weights("20191231", rows)
    assert all(weights == {BASE: 1.} for weights in targets.values())
    assert len({id(weights) for weights in targets.values()}) == 10
