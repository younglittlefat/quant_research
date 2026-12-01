from collections import deque
from fractions import Fraction

import pandas as pd
import pytest

from quant_research.core.experiment import EvidenceError
from quant_research.lanes.dividend_income import DividendTargets
from quant_research.markets.book import CashMarket
from quant_research_signal_runtime.dividend_intramonth_features import DividendIntramonthFormations
from quant_research_signals.dividend_broader import POOL_ROLES
from quant_research_signals.dividend_intramonth import (
    IntramonthState, RiskWindow, advance_risk, intramonth_weights, risk_window, weighted_daily_return,
)
from quant_research_signals.dividend_sectors import BASE, NAMED_BANKS


def test_coverage_exact_boundary_and_current_session_are_required():
    weights = {"kept": Fraction(4, 5), "missing": Fraction(1, 5)}
    assert weighted_daily_return(weights, {"kept": -.03}) == pytest.approx(-.03)
    assert weighted_daily_return(weights, {"missing": -.01}) is None
    assert risk_window([0.] * 49) is None
    assert risk_window([0.] * 49 + [-.08]).entry
    assert not RiskWindow(.92001, 1., 1.01).entry
    assert not RiskWindow(.96, 1., 1.01).recovery
    assert not RiskWindow(.97, 1., 1.).recovery
    assert RiskWindow(.96001, 1., 1.01).recovery
    assert risk_window([0.] * 59 + [None] * 3 + [0.]) is not None
    assert risk_window([0.] * 58 + [None] * 4 + [0.]) is None
    assert risk_window([0.] * 62 + [None]) is None


def test_five_session_streak_missing_day_and_earlier_recovery():
    bank = deque([0.] * 62, maxlen=63)
    fund = deque([0.] * 62, maxlen=63)
    state = IntramonthState()
    for i, value in enumerate((-.2, 0., None, 0., 0., 0., 0., 0.)):
        bank.append(value)
        fund.append(-.2 if i == 2 else 0.)
        state = advance_risk(state, bank, fund)
        assert state.bank_defensive
        assert state.slow_defensive == (i == 7)
        if i == 2:
            assert not state.fund_defensive and state.slow_streak == 0
    assert state.fund_defensive
    for _ in range(20):
        bank.append(.001)
        fund.append(.001)
        state = advance_risk(state, bank, fund)
    assert state.bank_defensive and not state.slow_defensive


def test_five_policy_cash_budgets_and_identical_pair_roles():
    code = NAMED_BANKS[0]
    ordinary = {code: Fraction(1, 6), BASE: Fraction(5, 6)}
    seasonal = {code: Fraction(1, 12), BASE: Fraction(11, 12)}
    bank_defensive = intramonth_weights(ordinary, seasonal, IntramonthState(bank_defensive=True))
    assert bank_defensive["DSJ01"] == {code: 1/12, BASE: 5/12}
    assert bank_defensive["DSJ04"] == {BASE: 1.}
    assert bank_defensive["DSJ03"] == bank_defensive["control_DSJ03"]
    both = intramonth_weights(ordinary, seasonal, IntramonthState(True, True, True))
    assert sum(both["DSJ03"].values()) == pytest.approx(.25)
    for name in ("DSJ04", "DSJ05", "control_DSJ04", "control_DSJ05"):
        assert both[name] == both["DSJ02"]
    assert list(both["control_DSJ01"].items()) == [(code, 1/6), (BASE, 5/6)]


def _empty_stock():
    return pd.DataFrame(columns=["ts_code", "imp_ann_date", "end_date", "record_date", "ex_date", "pay_date",
                                 "cash_div_tax", "stk_div", "conflict"])


def _empty_fund():
    return pd.DataFrame(columns=["ts_code", "publication", "record_date", "ex_date", "pay_date",
                                 "cash_per_share", "share_ratio", "conflict", "source_ref"])


def test_fund_distribution_terms_disclosed_on_the_ex_day_do_not_rewrite_that_day():
    day = "20200106"
    past = "20200103"
    observer = object.__new__(DividendIntramonthFormations)
    observer.base_close = pd.Series([10., 8.], index=[past, day])
    observer.base_reference = pd.Series([float("nan"), 9.], index=[past, day])
    row = dict(ts_code=BASE, publication=day, record_date=past, ex_date=day, pay_date="20200107",
               cash_per_share=1., share_ratio=0., conflict=False, source_ref="issuer")
    observer._base_actions = {day: pd.DataFrame([row])}
    assert observer._fund_return(day, 1) is None
    observer._base_actions = {day: pd.DataFrame([dict(row, publication=past)])}
    assert observer._fund_return(day, 1) == pytest.approx(-.1)
    observer.base_close.at[past] = float("nan")
    assert observer._fund_return(day, 1) is None


def test_month_end_marks_old_anchor_before_publishing_once_and_works_across_year(tmp_path):
    a, b = NAMED_BANKS[:2]
    calendar = pd.bdate_range("2019-11-25", "2020-04-03").strftime("%Y%m%d")
    pd.DataFrame({"cal_date": calendar}).to_parquet(tmp_path / "calendar.parquet")
    quotes = tmp_path / "quotes_verified"
    quotes.mkdir()
    for code in (a, b, BASE):
        close = pd.Series(10., index=calendar)
        if code == BASE:
            close.loc["20200331":] = 8.8
        if code == b:
            close.loc["20200401":] = 10.6
        q = pd.DataFrame(dict(ts_code=code, trade_date=calendar, close=close,
                              pre_close=close.shift(), volume=100., amount=15_000.))
        q.to_parquet(quotes / (code + ".parquet"))
    observer = DividendIntramonthFormations(tmp_path, _empty_stock(), _empty_fund())
    panel = pd.DataFrame(dict(price=[10., 10.], yield_ttm=[.04, .05], stable_yield=[.04, .05],
                              sector=["银行", "银行"]), index=[a, b])
    roles = dict.fromkeys(POOL_ROLES, {})
    for day in ("20191231", "20200131", "20200228", "20200331"):
        observer.observe(day, panel if day == "20200331" else panel.loc[[a]], None, roles)
    form = observer.targets().query('formation_date == "20200331" and role == "DSJ01"')
    assert list(zip(form.ts_code, form.target_weight, form.priority)) == [(a, 1/12, 0), (b, 1/12, 1), (BASE, 1/3, 2)]
    assert observer.daily_path()[-1][1] == pytest.approx(-.1)
    assert observer.event_dates()["DSJ01"] == ("20191231", "20200131", "20200228", "20200331")
    observer.advance("20200401")
    assert observer.daily_path()[-1][1] == pytest.approx(.01)
    assert observer.event_dates()["DSJ01"][-1] == "20200331"

    trade_calendar = pd.DatetimeIndex(pd.to_datetime(calendar))
    market = CashMarket(trade_calendar, [], set(), {}, [], [], set(), {}, {})
    formation = pd.Timestamp("20191231")
    policy = DividendTargets(observer.targets().query('role == "DSJ01"'))
    with pytest.raises(EvidenceError, match="decision does not precede execution"):
        policy.requests(formation, formation, {})
    first = market.next_session(formation)
    delayed = market.next_session(first)
    assert market.prior_session(first) == market.prior_session(delayed, delay=2) == formation
    assert policy.requests(formation, first, {}) == policy.requests(formation, delayed, {})
