import pytest

from quant_research_signals.dividend_competition import competition_weights
from quant_research_signals.dividend_income_risk import income_risk_weights
from quant_research_signals.dividend_sectors import BASE, NAMED_BANKS


def _row(code, income=.04, sector="银行", paid=None):
    return dict(code=code, price=10., yield_ttm=income, stable_yield=income,
                adv20=5_000_000, sector=sector, dps_by_year=paid, in_rolling_pool=True)


def test_open_bank_slots_and_exact_incumbent_order():
    a, b, *_ = NAMED_BANKS
    other = "000001.SZ"
    rows = [_row(other, .08), _row(b), _row(a)]
    daily = {code: [None] * 126 for code in (a, b, other)}
    targets = competition_weights(rows, daily)
    old, _ = income_risk_weights("20210129", rows, daily)
    assert list(targets["control_DSG01"].items()) == list(old["control_DSD01"].items())
    assert list(targets["DSG01"].items()) == [(other, 1/6), (a, 1/6), (b, 1/6), (BASE, .5)]
    assert competition_weights(reversed(rows), daily) == targets


def test_downside_selects_only_valid_members_of_rounded_up_income_half():
    a, b, c, d, e, f = NAMED_BANKS
    other = "000001.SZ"
    codes = (a, b, c, d, e, f, other)
    rows = [_row(code, .07 - i * .005) for i, code in enumerate(codes)]
    daily = {code: [None] * 26 + [r, .01] * 50
             for code, r in zip(codes, (-.03, -.04, -.10, 0., 0., 0., 0.))}
    targets = competition_weights(rows, daily)
    assert set(targets["DSG02"]) == {a, b, d}
    assert set(targets["control_DSG02"]) == {a, b, c}
    daily[b][-1] = None
    daily[d][-1] = None
    targets = competition_weights(rows, daily)
    assert targets["DSG02"] == targets["control_DSG02"] == {a: 1/3, c: 1/3, BASE: 1/3}


def test_portfolio_downside_industry_cap_ties_and_merged_bank_slots():
    bank = NAMED_BANKS[0]
    a, b, c, d, below_floor = (f"00000{i}.SZ" for i in range(1, 6))
    rows = [_row(bank), _row(a, .09, "煤炭"), _row(b, .08, "煤炭"), _row(c, .07, "煤炭"),
            _row(d, .06, "公用事业"), _row(below_floor, .039, "交通运输")]
    daily = {code: [value] * 63 for code, value in (
        (bank, -.04), (BASE, 0.), (a, .02), (b, .03), (c, .10), (d, .04), (below_floor, .5),
    )}
    targets = competition_weights(rows, daily)
    assert targets["DSG03"] == {bank: 1/6, a: 1/12, c: 1/12, d: 1/12, BASE: 7/12}
    assert targets["control_DSG03"] == {bank: 1/6, a: 1/12, b: 1/12, d: 1/12, BASE: 7/12}
    daily[BASE][0] = None
    targets = competition_weights(rows, daily)
    assert targets["DSG03"] == targets["control_DSG03"] == targets["control_DSG01"]
    targets = competition_weights(rows[1:], daily)
    assert targets["DSG03"] == targets["control_DSG03"] == {BASE: 1.}


def test_price_confirmation_keeps_true_growth_paid_basis_and_disallows_missing_wealth():
    a, b, c, d, e, f, g = (f"00000{i}.SZ" for i in range(1, 8))
    rows = [_row(a, .06, "煤炭", (1.01, 1., 1.)), _row(b, .055, "煤炭", (2., 1., 1.)),
            _row(c, .054, "煤炭", (2., 2., 1.)), _row(d, .05, "公用事业", (2., 2., 1.)),
            _row(e, .049, "采掘", (2., 1.5, 1.)), _row(f, .048, "交通运输", (2., 3., 1.)),
            _row(g, .047, "硬件", (2., None, 1.))]
    daily = {code: [None] * 26 + [r] * 100 for code, r in (
        (a, .005), (b, 0.), (c, .001), (d, -.005), (e, .005), (f, .005), (g, .005),
    )}
    daily[e][-1] = None
    targets = competition_weights(rows, daily)
    assert targets["DSG04"] == {a: 1/6, c: 1/6, BASE: 2/3}
    assert targets["control_DSG04"] == {a: 1/6, b: 1/6, d: 1/6, BASE: .5}


def test_rotation_compares_peak_to_valley_and_maintains_static_comparison_on_missing_data():
    bank = NAMED_BANKS[0]
    a, b = "000001.SZ", "000002.SZ"
    rows = [_row(bank), _row(a, .06, "煤炭"), _row(b, .05, "煤炭")]
    daily = {bank: [-.30, .70] + [0.] * 61, BASE: [0.] * 63, a: [0.] * 63, b: [0.] * 63}
    targets = competition_weights(rows, daily)
    blended = {a: .125, bank: 1/12, BASE: 19/24}
    assert targets["DSG05"] == targets["control_DSG05"] == blended
    for returns in ([0.] * 63, [None] + [0.] * 62):
        daily[bank] = returns
        targets = competition_weights(rows, daily)
        assert targets["DSG05"] == targets["control_DSG01"]
        assert targets["control_DSG05"] == blended
    with pytest.raises(ValueError, match="unaligned"):
        competition_weights(rows, {**daily, bank: [0.] * 62})
