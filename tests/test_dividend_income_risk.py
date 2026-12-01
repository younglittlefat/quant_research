from collections import Counter
from fractions import Fraction
from math import fsum, nan

import numpy as np
import pandas as pd
import pytest

from quant_research_signals.dividend_income_risk import (
    BASE, NAMED_BANKS, ROLES, anchor_wealth, income_risk_weights, residual_downside)
from quant_research_signal_runtime.dividend_broader_features import POOL_ROLES
from quant_research_signal_runtime.dividend_income_risk_features import IncomeRiskFormations


def stock(code, sector="industry", floor=.05, **options):
    return dict({"code": code, "sector": sector, "yield_ttm": floor, "stable_yield": floor,
                 "price": 10., "adv20": 5_000_000, "in_rolling_pool": True}, **options)


@pytest.mark.parametrize("n", [0, 1, 5, 6])
def test_named_bank_budget_broad_membership_and_stock_priority(n):
    names = NAMED_BANKS[:n]
    rows = [stock(c, "银行", in_rolling_pool=False) for c in reversed(names)]
    rows += [stock("600000.SH", "银行"), stock("X", "X", price=0)]
    result, _ = income_risk_weights("20191231", rows, {})
    assert tuple(result) == ROLES
    assert result["DSD01"] == (dict.fromkeys(names, 1 / n) if n else {BASE: 1})
    fixed = dict.fromkeys(names, 1 / 6)
    if n < 6:
        fixed[BASE] = (6-n)/6
    assert result["control_DSD01"] == fixed
    assert result["control_DSD02"] == result["DSD01"]
    assert result["control_DSD03"] == {"600000.SH": .05, BASE: .95}
    assert result["DSD04"] == {BASE: 1}
    assert all(list(t) == sorted(t, key=lambda c: (c == BASE, c)) for t in result.values())


def test_anchor_uses_100_valid_days_at_80_percent_renormalizes_and_leaves_cash():
    rows = [stock(c, "银行") for c in NAMED_BANKS[:5]]
    w = dict.fromkeys(NAMED_BANKS[:5], Fraction(1, 5))
    values = {c: [999.]*20 + [nan]*26 + [r]*100 for c, r in zip(w, [-.01, 0., 0., 0., nan])}
    n, wealth = anchor_wealth(w, values)
    assert n == 100 and wealth == pytest.approx((1 - .01/4)**100)
    targets, _ = income_risk_weights("20200131", rows, values)
    assert targets["DSD02"] == dict.fromkeys(w, .1) and BASE not in targets["DSD02"]
    values[next(iter(w))][-1] = nan
    assert anchor_wealth(w, values) == (99, None)
    assert income_risk_weights("20200131", rows, values)[0]["DSD02"] == dict.fromkeys(w, .2)
    assert income_risk_weights("20200131", [], {BASE: [0.]*100})[0]["DSD02"] == {BASE: 1.}
    assert income_risk_weights("20200131", [], {BASE: [-.01]*100})[0]["DSD02"] == {BASE: .5}


def test_residual_tilt_uses_paired_dates_and_sector_midranks():
    x = ([-.01, .01]*40)
    def returns(size):
        return [a + size*b for a, b in zip(x, [-1, -1, 1, 1]*20)]
    assert residual_downside(returns(.01), x) == pytest.approx(.01 / 2**.5)
    assert residual_downside(returns(.01)[:-1], x[:-1]) is None
    assert residual_downside(returns(.01), [0.]*80) is None
    rows = [stock(c) for c in "ABCD"] + [stock("Z", "other")]
    values = {BASE: x, "A": returns(.005), "B": returns(.01), "C": returns(.02), "D": [nan]*80}
    target, _ = income_risk_weights("20200228", rows, values)
    actual = target["DSD03"]
    assert actual == {"A": .075, "B": .05, "C": .025, "D": .05, "Z": .05, BASE: .75}
    assert target["control_DSD03"] == dict(dict.fromkeys("ABCDZ", .05), **{BASE: .75})
    values["C"] = list(values["B"])
    tied = income_risk_weights("20200228", rows, values)[0]["DSD03"]
    assert tied["B"] == tied["C"] == .0375
    values["B"] = values["C"] = values["A"]
    flat = income_risk_weights("20200228", rows, values)[0]
    assert flat["DSD03"] == flat["control_DSD03"]
    values["C"] = values["B"] = [nan]*80
    neutral = income_risk_weights("20200228", rows, values)[0]
    assert neutral["DSD03"] == neutral["control_DSD03"]


def test_industry_selection_median_ties_caps_and_missing_slots():
    rows = [stock("A"+s, s, y) for s, y in zip("ABCDEFGH", [.0002, .0001, .10, .10, .10, .10, .10, .10])]
    rows += [dict(r, code="B"+r["sector"]) for r in rows]
    results, _ = income_risk_weights("20210131", list(reversed(rows)), {})
    weights, control = results["DSD04"], results["control_DSD04"]
    for c in ("AA", "BA", "AB", "BB"):
        assert weights[c] == .1
    assert fsum(weights[k] for k in weights if k not in {"AA", "BA", "AB", "BB", BASE}) == pytest.approx(.4)
    assert weights[BASE] == control[BASE] == .2 and set(weights) == set(control)
    assert all(v == .05 for k, v in control.items() if k != BASE)
    # Median over every constituent, then choose the two highest; Unicode breaks the sector tie.
    more = [stock(s+str(i), s, y) for s in "ABCDEFGHI" for i, y in enumerate((.05, .08, .04))]
    more += [stock("top", "singleton", .99)]
    equal = income_risk_weights("20210131", more, {})[0]["DSD04"]
    assert "I1" not in equal and "top" not in equal and "A2" not in equal and len(equal) == 17
    assert income_risk_weights("20210131", rows[:1], {})[0]["DSD04"] == {BASE: 1.}


def test_uncapped_industries_have_equal_forecast_cash_with_the_same_codes():
    rows = [stock(s+str(i), s, y) for s, y in (("A", .05), ("B", .10)) for i in (0, 1)]
    targets, _ = income_risk_weights("20210131", rows, {})
    expected = {"A0": 1/15, "A1": 1/15, "B0": 1/30, "B1": 1/30, BASE: .8}
    assert targets["DSD04"] == pytest.approx(expected)
    assert targets["control_DSD04"] == {"A0": .05, "A1": .05, "B0": .05, "B1": .05, BASE: .8}


def test_twelve_sleeves_refresh_remove_without_resurrection_and_ignore_year_boundary():
    universe = [stock(f"S{i:02}", f"S{i%4}", .15-i*.001) for i in range(17)]
    state = None
    dates = pd.date_range("2019-12-31", periods=14, freq="ME").strftime("%Y%m%d")
    result, first = income_risk_weights(dates[0], universe, {}, state)
    assert result["DSD05"] == result["control_DSD05"]
    incumbent, entrant = "S00", "S16"
    # Both remain eligible. A changed ranking enters only the newly refreshed sleeve.
    replaced = [dict(r, yield_ttm=.5, stable_yield=.5) if r["code"] == entrant
                else dict(r, yield_ttm=.01, stable_yield=.01) if r["code"] == incumbent else r for r in universe]
    state = first
    for i in range(1, 13):
        result, state = income_risk_weights(dates[i], replaced, {}, state)
        assert result["DSD05"][entrant] == pytest.approx(.05*i/12)
        assert result["DSD05"].get(incumbent, 0.) == pytest.approx(.05*(12-i)/12)
    assert result["DSD05"] == result["control_DSD05"]
    loss = [r for r in replaced if r["code"] != incumbent]
    missing, bumped = income_risk_weights(dates[1], loss, {}, first)
    assert incumbent not in missing["DSD05"] and missing["DSD05"][BASE] > .2
    restored, _ = income_risk_weights(dates[2], universe, {}, bumped)
    assert restored["DSD05"][incumbent] == pytest.approx(.05/12)
    assert all(incumbent in sleeve for sleeve in first.sleeves)
    with pytest.raises(ValueError, match="increasing"):
        income_risk_weights(dates[0], universe, {}, first)


def test_row_permutation_and_faults():
    rows = [stock(str(i), str(i%5), floor=.12-i/1000) for i in range(20)]
    a, state = income_risk_weights("20200131", rows, {})
    b, other = income_risk_weights("20200131", reversed(rows), {})
    assert state == other and list(a) == list(b)
    for role in a:
        assert list(a[role].items()) == list(b[role].items())
    with pytest.raises(ValueError, match="unaligned"):
        income_risk_weights("20200131", rows, {BASE: [1], "A": [1, 2]})
    with pytest.raises(ValueError, match="invalid economic"):
        income_risk_weights("20200131", rows, {BASE: [float("inf")]})
    with pytest.raises(ValueError, match="infinite dividend formation"):
        income_risk_weights("20200131", [stock("a", price=float("inf"))], {})


def test_runtime_advances_membership_once_and_named_stock_does_not_leak(tmp_path):
    dates = pd.bdate_range("2019-11-01", periods=155).strftime("%Y%m%d")
    pd.DataFrame({"cal_date": dates}).to_parquet(tmp_path / "calendar.parquet")
    symbols = [NAMED_BANKS[0], "A"]
    quotes = tmp_path / "quotes_verified"
    quotes.mkdir()
    for c in [*symbols, BASE]:
        pd.DataFrame(dict(ts_code=c, trade_date=dates, close=10., pre_close=10., volume=100.,
                          amount=6000.)).to_parquet(quotes / (c+".parquet"))
    stock_actions = pd.DataFrame(columns=["ts_code", "imp_ann_date", "cash_div_tax", "stk_div"])
    fund_actions = pd.DataFrame(columns=["ts_code", "publication", "ex_date"])
    snapshot = pd.DataFrame([stock(symbols[0], "银行"), stock("A")]).set_index("code")
    runtime = IncomeRiskFormations(tmp_path, stock_actions, fund_actions)
    for day in dates[-25:]:
        first = day == dates[-25]
        roles = {name: {"A": 1.} if first else {} for name in POOL_ROLES}
        runtime.observe(day, snapshot, None, roles)
    frame = runtime.targets()
    recent = frame.loc[frame.formation_date.eq(dates[-1])]
    assert list(recent.loc[recent.role.eq("DSD01"), "ts_code"]) == [symbols[0]]
    assert list(recent.loc[recent.role.eq("DSD05"), "ts_code"]) == [BASE]
    prior = frame.loc[frame.formation_date.eq(dates[-2]) & frame.role.eq("DSD05"), "ts_code"]
    assert list(prior) == ["A", BASE]
    assert Counter(frame.formation_date.unique()) == Counter(dates[-25:])
