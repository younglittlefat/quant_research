import pandas as pd
import pytest

from quant_research_signal_runtime.dividend_challenger_features import BankStatements
from quant_research_signals.dividend_challenger import BASE, NAMED_BANKS, challenger_weights, downside_beta
from quant_research_signals.dividend_income_risk import income_risk_weights


def _row(code, sector="银行", dividend=.04, **features):
    return dict(code=code, sector=sector, price=10., yield_ttm=dividend,
                stable_yield=dividend, adv20=5_000_000, in_rolling_pool=True, **features)


def test_incumbent_exact_and_fundamental_ties_preserve_matched_budget():
    a, b, c, d, e, _ = NAMED_BANKS
    rows = [_row(a, book_to_price=2., bank_asset_profitability=-.02),
            _row(b, book_to_price=1., bank_asset_profitability=.01),
            _row(c, book_to_price=1., bank_asset_profitability=.02),
            _row(d, book_to_price=float("nan")), _row(e, sector="煤炭")]
    daily = {row["code"]: [None] * 126 for row in rows}
    targets, _ = challenger_weights("20200131", rows, daily)
    old, _ = income_risk_weights("20200131", rows, daily)
    incumbent = targets["control_DSF01"]
    assert list(incumbent.items()) == list(old["control_DSD01"].items())
    assert list(incumbent) == [a, b, c, d, BASE]
    assert list(targets["DSF01"].values()) == [2/9, 5/36, 5/36, 1/6, 1/3]
    assert list(targets["DSF03"].values()) == [1/9, 1/6, 2/9, 1/6, 1/3]
    assert targets["DSF02"] == incumbent
    assert targets["DSF05"] == incumbent
    assert challenger_weights("20200131", reversed(rows), daily)[0] == targets
    assert challenger_weights("20200131", [], {})[0]["DSF04"] == {BASE: 1.}


def test_lower_bank_downside_beta_with_coverage_and_income_matched_satellite():
    x = [-.02, -.01, .01] * 15
    y = [-.04, -.02, -.5] * 15
    assert downside_beta(y[:-2], x[:-2]) is None
    assert downside_beta(y, x) == pytest.approx(2.)
    assert downside_beta(x, [-.05] * len(x)) is None
    a, b, *_ = NAMED_BANKS
    low, high, too_low, other = "000001.SZ", "000002.SZ", "000003.SZ", "000004.SZ"
    rows = [_row(a), _row(b), _row(low, "煤炭", .04), _row(high, "煤炭", .055),
            _row(too_low, "交通运输", .039), _row(other, "公用事业", .045)]
    daily = {a: x, b: x, low: [0.] * len(x), high: y, too_low: [0.] * len(x), other: x}
    weights, _ = challenger_weights("20200131", rows, daily)
    assert weights["DSF04"] == {a: .125, b: .125, low: .05, other: .05, BASE: .65}
    assert weights["control_DSF04"] == {a: .125, b: .125, high: .05, other: .05, BASE: .65}
    weights, _ = challenger_weights("20200131", [_row(a), _row(b)], {a: x, b: [2*v for v in x]})
    assert weights["DSF02"] == {a: 2/9, b: 1/9, BASE: 2/3}


def test_annual_drift_uses_new_sessions_and_resets_on_incomplete_or_new_membership():
    a, b, *_ = NAMED_BANKS
    members = [_row(a)]
    initial, prior = challenger_weights("20200131", members, {a: [0.], BASE: [0.]})
    daily = {a: [None, .20], BASE: [None, 0.]}
    changed, next_state = challenger_weights("20200228", members, daily, elapsed_sessions=1, previous=prior)
    assert changed["DSF05"][a] == pytest.approx(6/31)
    assert changed["control_DSF05"] == initial["DSF05"]
    for day, rows, returns, elapsed in (
        ("20200331", members, daily, 2),
        ("20200331", [_row(a), _row(b)], {**daily, b: [0., 0.]}, 1),
        ("20200331", members, {a: [1.5], BASE: [0.]}, 1),
        ("20201231", members, daily, 1),
    ):
        weights, _ = challenger_weights(day, rows, returns, elapsed_sessions=elapsed, previous=next_state)
        assert weights["DSF05"] == weights["control_DSF05"]
    with pytest.raises(ValueError, match="strictly increasing"):
        challenger_weights("20200228", members, daily, elapsed_sessions=1, previous=next_state)


def test_statement_availability_fields_and_book_share_basis(tmp_path):
    code = NAMED_BANKS[0]
    base = dict(ts_code=code, end_date="20201231", ann_date="20210321", f_ann_date="20210323")
    original = dict(**base, total_hldr_eqy_exc_min_int=120., total_share=30., total_assets=1000.)
    revisions = [dict(original, ann_date="20210401", f_ann_date="20210401", total_share=s) for s in (40., 50.)]
    pd.DataFrame([original, *revisions]).to_parquet(tmp_path / "balance.parquet")
    pd.DataFrame([dict(**base, n_income_attr_p=-2., comp_type="2")]).to_parquet(tmp_path / "income.parquet")

    class Basis:
        def restate(self, period, day, amount):
            assert period == "20201231"
            return None if day == "20210325" else amount / 2

    statements = BankStatements(tmp_path)
    for day, expected in (("20210323", (None, None)), ("20210324", (.2, -.002)),
                          ("20210325", (None, -.002)), ("20210401", (.2, -.002)),
                          ("20210402", (None, -.002))):
        statements.advance(day)
        assert statements.features(code, "20201231", day, "20191001", 10., Basis()) == expected
    assert statements.features(code, "20201231", "20220701", "20210101", 10., Basis()) == (None, None)
    assert statements.features(code, "20211231", "20220701", "20210101", 10., Basis()) == (None, None)
