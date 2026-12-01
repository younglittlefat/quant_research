from calendar import monthrange
from fractions import Fraction

import pytest

from quant_research_signals.dividend_income_risk import anchor_wealth, covered_basket_returns, income_risk_weights
from quant_research_signals.dividend_sector_leadership import _departments, sector_leadership_weights
from quant_research_signals.dividend_sectors import BASE, NAMED_BANKS


def _row(code, sector="银行", income=.04, adv=5_000_000):
    return dict(code=code, sector=sector, price=10., yield_ttm=income, stable_yield=income,
                adv20=adv, in_rolling_pool=True)


def test_shared_coverage_retains_the_exchange_axis_and_old_anchor_wealth():
    basket = {"a": Fraction(4, 5), "b": Fraction(1, 5)}
    whole = {"a": [None] * 26 + [.01] * 100, "b": [.02] * 26 + [None] * 100}
    marked = list(covered_basket_returns(basket, whole))
    assert marked[:26] == [None] * 26
    assert marked[26:] == pytest.approx([.01] * 100)
    assert anchor_wealth(basket, whole) == (100, pytest.approx(1.01 ** 100))
    whole["a"][26] = None
    assert anchor_wealth(basket, whole) == (99, None)


def test_department_liquidity_rank_floor_ties_and_two_member_boundary():
    a, b, c, d, e, f = (f"00000{i}.SZ" for i in range(1, 7))
    rows = [_row(a, "煤炭", .06), _row(b, "石油石化", .06), _row(c, "煤炭", .04, 7_000_000),
            _row(d, "石油石化", .055), _row(e, "公用事业", .03), _row(f, "交通运输", .03)]
    daily = {code: [.001] * 126 for code in (a, b, c, d, e, f, BASE)}
    sets = _departments(rows, daily)
    assert sets["B"].weights == {c: Fraction(1, 3), a: Fraction(1, 3), b: Fraction(1, 3)}
    assert sets["C"].weights == {e: Fraction(1, 3), f: Fraction(1, 3), BASE: Fraction(1, 3)}
    assert sets["C"].income == pytest.approx(.02)
    assert set(_departments(rows[:-1], daily)) == {"A", "B"}
    daily[e][-5:] = [None] * 5
    sets = _departments(rows, daily)
    assert sets["C"].wealth is not None
    assert sets["C"].downside == 0.
    assert sets["C"].near_wealth is None


def test_momentum_and_risk_rankings_compete_with_the_same_formation_and_anchor():
    bank = NAMED_BANKS[0]
    groups = [[f"0000{j}{idx}.SZ" for idx in range(3)] for j in range(1, 4)]
    rows = [_row(bank)]
    daily = {bank: [.006] * 126, BASE: [0.] * 126}
    for codes, sector, path in zip(groups, ("煤炭", "交通运输", "通信"),
                                   ([-.05, .0645] * 63, [.002] * 126, [.0018] * 126)):
        rows.extend(_row(code, sector) for code in codes)
        daily.update(dict.fromkeys(codes, path))
    targets, _ = sector_leadership_weights("20200131", rows, daily)
    old, _ = income_risk_weights("20200131", rows, daily)
    assert list(targets["control_DSI01"].items()) == list(old["control_DSD01"].items())
    assert set(targets["DSI01"]) == {bank, BASE, *groups[0]}
    assert set(targets["DSI02"]) == {*groups[1], *groups[2]}
    assert set(targets["control_DSI02"]) == {*groups[0], *groups[1]}
    assert sector_leadership_weights("20200131", reversed(rows), daily)[0] == targets


def test_bank_income_challenge_preserves_anchor_availability_and_dual_weak_legs():
    bank = NAMED_BANKS[0]
    a, b, c, d = (f"00000{i}.SZ" for i in range(1, 5))
    rows = [_row(bank), _row(a, "煤炭", .06), _row(b, "石油石化", .06),
            _row(c, "公用事业", .05), _row(d, "交通运输", .05)]
    daily = {bank: [.001] * 126, BASE: [.001] * 126, a: [-.001] * 126, b: [-.001] * 126,
             c: [.004] * 126, d: [.004] * 126}
    targets, _ = sector_leadership_weights("20200131", rows, daily)
    assert set(targets["DSI03"]) == {c, d, BASE}
    assert set(targets["control_DSI03"]) == {a, b, BASE}
    no_core = sector_leadership_weights("20200131", rows, {**daily, BASE: [None] * 126})[0]
    assert no_core["DSI03"] == no_core["control_DSI03"] == no_core["control_DSI01"]
    a_only = sector_leadership_weights("20200131", rows[:1], {bank: [-.01] * 126, BASE: [-.01] * 126})[0]
    assert a_only["DSI04"] == {bank: 1/12, BASE: 5/12}
    assert a_only["control_DSI04"] == a_only["control_DSI01"]
    no_data = sector_leadership_weights("20200228", rows, dict.fromkeys(daily, [None] * 126))[0]
    assert all(weights == no_data["control_DSI01"] for weights in no_data.values())


def test_income_repricing_waits_for_every_month_and_requires_current_near_coverage():
    bank = NAMED_BANKS[0]
    a, b = "000001.SZ", "000002.SZ"
    previous = None

    def form(day, income, *, first_missing=False, path=None, prev=None):
        rows = [_row(bank), _row(a, "煤炭", income)]
        if not first_missing:
            rows.append(_row(b, "石油石化", income))
        return sector_leadership_weights(day, rows, {bank: [0.] * 126, BASE: [0.] * 126,
                                                     a: path or [.002] * 126, b: path or [.002] * 126}, prev)

    for month in range(1, 13):
        day = f"2020{month:02d}{monthrange(2020, month)[1]}"
        weights, previous = form(day, .04, first_missing=month == 1, prev=previous)
        assert weights["DSI05"] == weights["control_DSI05"] == weights["control_DSI01"]
    weights, previous = form("20210129", .06, prev=previous)
    assert len(previous.last_months) == 12
    assert weights["DSI05"] == weights["control_DSI05"] == weights["control_DSI01"]
    supported, _ = form("20210226", .06, prev=previous)
    assert supported["DSI05"] == supported["control_DSI05"] == {a: 1/3, b: 1/3, BASE: 1/3}
    falling, _ = form("20210226", .06, path=[.004] * 105 + [-.002] * 21, prev=previous)
    assert falling["DSI05"] == falling["control_DSI01"]
    assert falling["control_DSI05"] == supported["control_DSI05"]
    sparse, _ = form("20210226", .06, path=[.002] * 121 + [None] * 5, prev=previous)
    assert sparse["DSI05"] == sparse["control_DSI05"] == sparse["control_DSI01"]
    with pytest.raises(ValueError, match="increasing"):
        form("20210129", .06, prev=previous)
