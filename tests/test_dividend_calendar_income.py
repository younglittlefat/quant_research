import pandas as pd
import pytest

from quant_research_signal_runtime.dividend_calendar_income_features import IssuerRecordHistory
from quant_research_signal_runtime.dividend_paid_history import PaidStockHistory
from quant_research_signals.dividend_calendar_income import (
    calendar_income_weights, historical_record_months, record_income_score, record_month_amounts,
)
from quant_research_signals.dividend_income_risk import income_risk_weights
from quant_research_signals.dividend_sectors import BASE, NAMED_BANKS


def _row(code, score, *, income=.04, sector="银行"):
    return dict(code=code, price=10., yield_ttm=income, stable_yield=income,
                adv20=5_000_000, sector=sector, record_income_score=score, in_rolling_pool=True)


def test_prior_natural_years_use_record_month_and_distinguish_unpaid_from_unknown():
    day = "20191231"
    months = historical_record_months(day)
    assert months == ("201701", "201801", "201901")
    assert historical_record_months("20210531") == ("201806", "201906", "202006")
    rows = [
        ("20170131", "20170201", "20170202", 3., False),
        ("20180122", "20180123", "20200101", 4., False),
        ("20190129", "20190130", day, 5., False),
        ("20181231", "20190102", "20190103", 9., False),
        ("20190115", "20190116", None, 0., False),
    ]
    restate = lambda _, amount: amount
    amounts = record_month_amounts(day, months, rows, restate)
    assert amounts == (3., 0., 5.)
    assert record_income_score(amounts, 10.) == .3
    assert record_income_score((0., 0., 5.), 10.) == 0.
    assert record_income_score((0., None, 5.), 10.) is None
    unresolved = [
        ("20180130", "20180131", None, 1., False),
        ("20180130", "20180131", "20180201", 1., True),
        ("20180130", "20180131", "20180201", float("nan"), False),
        ("20180130", "20180131", "20180230", 1., False),
        ("20180130", None, "20180201", 1., False),
        (None, "20180131", "20180201", 1., False),
    ]
    for item in unresolved:
        assert record_month_amounts(day, months, [*rows, item], restate) is None
    assert record_month_amounts(day, months, rows, lambda *_: None) is None


def test_stock_restates_prior_record_cash_and_excludes_same_day_revisions():
    old = dict(end_date="20161231", record_date="20170131", ex_date="20170201", pay_date="20170203",
               publication="20170123", cash_per_share=3., share_ratio=0., conflict=False)
    revision = dict(old, publication="20191230", cash_per_share=9.)
    stock_split = dict(end_date="20171231", record_date="20180620", ex_date="20180621", pay_date=None,
                       publication="20180614", cash_per_share=0., share_ratio=.5, conflict=False)
    index = pd.Index(["20170131", "20170201", "20180620", "20180621", "20191230", "20191231"])
    close = pd.Series(10., index=index)
    history = PaidStockHistory(close, pd.Series(float("nan"), index=index), close,
                               pd.DataFrame([old, revision, stock_split]))
    for day, expected in (("20191230", 2.), ("20191231", 6.)):
        history.advance(day)
        months = historical_record_months(day)
        assert record_month_amounts(day, months, history.cash_rows,
                                    lambda record, cash: history.restate(record, day, cash)) == (expected, 0., 0.)


def test_issuer_only_etf_respects_visibility_and_has_known_zero_and_unknown():
    def event(year, amount, *, month="01", ref="issuer", source=BASE, pay=True, publication=None):
        prefix = year + month
        pay_date = year + "0301" if month == "02" else prefix + "30"
        return dict(ts_code=source, publication=publication or prefix + "15", record_date=prefix + "27",
                    ex_date=prefix + "28", pay_date=pay_date if pay else None,
                    cash_per_share=amount, share_ratio=0., conflict=False, source_ref=ref)

    rows = [event("2017", 1.), event("2018", 2.), event("2019", 3., publication="20191231"),
            event("2019", 10., month="02", ref=None), event("2018", 8., month="01", source="515180.SH"),
            event("2018", 4., month="04", pay=False)]
    close = pd.Series([10.], index=["20191231"])
    fund = IssuerRecordHistory(pd.DataFrame(rows), close, close,
                               discovery_from="2016-01-01", observation_cutoff="2026-11-30")
    assert fund.score("20191231", ("201701", "201801", "201901")) == .1
    assert fund.score("20191231", ("201702", "201802", "201902")) is None
    assert fund.score("20191231", ("201703", "201803", "201903")) == 0.
    assert fund.score("20191231", ("201704", "201804", "201904")) is None
    assert fund.score("20191231", ("201503", "201603", "201703")) is None


def test_etf_calendar_switches_preserve_fixed_slots_and_half_cash_control():
    bank = NAMED_BANKS[0]
    rows = [_row(bank, 0.)]
    daily = {bank: [-.02] * 126, BASE: [-.01] * 126}
    targets = calendar_income_weights(rows, daily, .06)
    old, _ = income_risk_weights("20201231", rows, daily)
    ordinary = targets["control_DSH01"]
    half_etf = {bank: 1/12, BASE: 11/12}
    assert list(ordinary.items()) == list(old["control_DSD01"].items())
    assert targets["DSH01"] == targets["DSH03"] == {BASE: 1.}
    assert targets["control_DSH03"] == {bank: 1/12, BASE: 5/12}
    assert targets["DSH04"] == targets["control_DSH04"] == half_etf
    for etf, score in ((None, 0.), (0., 0.), (.06, None), (.06, .06)):
        alternative = calendar_income_weights([_row(bank, score)], daily, etf)
        assert alternative["DSH04"] == ordinary
    assert calendar_income_weights(rows, daily, None)["DSH03"] == targets["control_DSH03"]


def test_seasonal_positions_merge_core_and_enforce_price_support_on_same_coverage():
    a, b = NAMED_BANKS[:2]
    c, d, e = (f"00000{i}.SZ" for i in range(1, 4))
    rows = [_row(a, .06), _row(b, .03, income=.07), _row(c, .05, sector="煤炭"),
            _row(d, .02, sector="交通运输"), _row(e, .01, sector="公用事业")]
    daily = {code: ([0.] * 63) for code in (a, b, c, d, e, BASE)}
    daily[a] = [None] * 8 + [.10, -.05] + [0.] * 53
    daily[b] = [None] * 9 + [.10] + [0.] * 53
    daily[c] = [.30, -.10] + [0.] * 61
    daily[d] = [.02] + [0.] * 62
    targets = calendar_income_weights(rows, daily, 0.)
    assert targets["DSH02"] == {a: 1/4, b: 1/12, c: 1/6, d: 1/6, BASE: 1/3}
    assert targets["control_DSH02"] == {a: 1/12, b: 1/4, c: 1/6, d: 1/6, BASE: 1/3}
    assert targets["DSH05"] == {a: 5/18, b: 1/9, d: 1/6, BASE: 4/9}
    assert targets["control_DSH05"] == targets["DSH02"]
    assert calendar_income_weights(reversed(rows), daily, 0.) == targets
    with pytest.raises(ValueError, match="unaligned"):
        calendar_income_weights(rows, {**daily, a: [.04]}, 0.)
