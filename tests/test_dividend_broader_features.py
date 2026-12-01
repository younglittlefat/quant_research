import numpy as np
import pandas as pd
import pytest

from quant_research_signal_runtime.dividend_broader_features import _Statements, equity_ratios
from quant_research_signal_runtime.dividend_paid_history import PaidStockHistory, _economic_history


def dividends(events):
    names = ["end_date", "record_date", "ex_date", "pay_date", "publication", "cash_per_share", "share_ratio", "conflict"]
    return pd.DataFrame(events, columns=names)


def test_three_paid_years_in_current_share_units_and_entry_restatement_use_only_visible_actions():
    calendar = pd.bdate_range("2019-01-01", "2022-12-31").strftime("%Y%m%d")
    close = pd.Series(12., index=calendar)
    events = dividends([
        ("20181231", "20190304", "20190305", "20190306", "20190301", 1., 0., False),
        ("20191231", "20200304", "20200305", "20200306", "20200301", 2., 0., False),
        ("20201231", "20210304", "20210305", "20210308", "20210301", 3., 0., False),
        ("20211231", "20220303", "20220304", "20220307", "20220301", 0., 1., False),
        # A later correction applied on the day after announcement revises the historical per-share amount.
        ("20201231", "20210304", "20210305", "20210308", "20220930", 2.5, 0., False),
    ])
    history = PaidStockHistory(close, close.shift(), pd.Series(dtype=float), events)
    history.advance("20220131")
    assert history.annual_payments("20220131", 2021) == (3., 2., 1.)
    assert history.restate("20210331", "20220131", 3.) == 3.
    history.advance("20220930")
    assert history.annual_payments("20220930", 2021) == (1.5, 1., .5)
    assert history.restate("20210331", "20220930", 3.) == 1.5
    history.advance("20221003")
    assert history.annual_payments("20221003", 2021) == (1.25, 1., .5)


def test_unexplained_reference_and_absent_session_match_breadth_input_and_block_unit_bridge():
    calendar = pd.bdate_range("2020-01-01", periods=140).strftime("%Y%m%d")
    close = pd.Series(10. * np.cumprod(np.linspace(.999, 1.003, len(calendar))), index=calendar)
    close.iloc[103] = np.nan
    reference = close.ffill().shift()
    reference.iloc[91] -= .3
    reference.iloc[113] -= 1.4
    events = dividends([("20191231", calendar[112], calendar[113], calendar[130], calendar[111], 1.4, 0., False)])
    history = PaidStockHistory(close, reference, pd.Series(dtype=float), events)
    for i in (99, 108, 120, 139):
        day = calendar[i]
        history.advance(day)
        returns, _, _ = _economic_history(close, reference, events, day, True)
        v = returns.iloc[-126:].dropna()
        if len(v) < 100:
            assert history.wealth(i) is None
        else:
            assert history.wealth(i) == pytest.approx((1 + v).prod(), rel=1e-14)
        assert history.restate(calendar[89], day, 3.) is None
        assert history.restate(calendar[92], day, 3.) == 3.
    assert history.annual_payments(calendar[120], 2020) == (0., 0., 0.)
    assert history.annual_payments(calendar[139], 2020) == (1.4, 0., 0.)


def test_latest_annual_version_conflict_strict_visibility_and_repair():
    fields = ["ts_code", "end_date", "ann_date", "f_ann_date", "equity", "assets"]
    statements = pd.DataFrame([
        ("S", "20181231", "20190326", None, 50., 100.),
        ("S", "20191231", "20200326", None, 40., 100.),
        ("S", "20191231", "20200326", "20200505", 30., 100.),
        ("S", "20191231", "20200326", "20200505", 35., 100.),
        ("S", "20191231", "20200601", "20200510", 38., 100.),
    ], columns=fields)
    reports = _Statements(statements, ["equity", "assets"])
    company = {("S", y): ["1"] for y in ("20191231", "20181231")}
    def ratios(day):
        reports.advance(day)
        return equity_ratios("S", "20191231", day, company, reports.visible)
    assert ratios("20200326") is None
    assert ratios("20200505") == (.4, .5)
    assert ratios("20200506") is None
    assert ratios("20200601") is None
    assert ratios("20200602") == (.38, .5)
    assert ratios("20210701") is None
