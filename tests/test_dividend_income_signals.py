from types import SimpleNamespace

import pandas as pd
import pytest

from quant_research.lanes.dividend_income import LANE, MECHANISMS, DividendIncomeResearch, TaxAwarePolicy
from quant_research.lanes.capital import initial_cash_for
from quant_research_signal_runtime.dividend_features import paid_panel, sector_at
from quant_research_signals.dividend_income import after_tax_switch, mixed_income, persistent_income


def test_cash_history_respects_publication_pay_clock_and_share_units():
    events = pd.DataFrame([
        ("A", "20181101", "20181102", "20181105", "20181108", 2., 0.),
        ("A", "20191001", "20191009", "20191010", "20191011", 0., 1.),
        ("A", "20191031", "20191030", "20191031", "20191031", 1., 0.),
        ("A", "20191030", "20191031", "20191101", "20191104", 4., 0.),
    ], columns="ts_code publication record_date ex_date pay_date cash_per_share share_ratio".split())
    events["conflict"] = False
    prices = pd.Series({"A": 10.})
    panel, _ = paid_panel(events, "20191031", prices)
    assert panel.loc["A", "yield_ttm"] == .1
    panel, _ = paid_panel(events, "20191101", prices)
    assert panel.loc["A", "yield_ttm"] == .2


def test_rank_uses_fixed_slots_and_industry_exposures():
    rows = [dict(code=str(k), sector="银行", stable_yield=.10-k*.001) for k in range(6)]
    rows.append(dict(code="x", sector="钢铁", stable_yield=.03))
    assert persistent_income(rows) == {"0":.05,"1":.05,"2":.05,"3":.05,"x":.05}
    assert persistent_income(rows, exclude_bank=True) == {"x":.05}
    w = mixed_income({"A":.05}, {"E":1/3}, {"E":{"A": .5}}, {"A":"钢铁"})
    assert w == {"E":pytest.approx(.15)}
    w = mixed_income({}, {"E":1/3, "F":1/3}, {}, {})
    assert sum(w.values()) == pytest.approx(.25)


def test_tax_switch_compares_currency_and_honors_each_account():
    account = SimpleNamespace(held={"old":1000}, close={"old":10.})
    kwargs = dict(estimated_cost=lambda value:30., potential_tax=lambda code:100.)
    assert after_tax_switch({"new":.05}, {"old":.05,"new":.06}, account, **kwargs) == {"old":.05}
    assert after_tax_switch({"new":.05}, {"old":.02,"new":.06}, account, **kwargs) == {"new":.05}
    empty = SimpleNamespace(held={},close={})
    assert after_tax_switch({"new":.05}, {"old":.05,"new":.06}, empty, **kwargs) == {"new":.05}


def test_annual_accounts_use_a_million_and_source_registry_is_distinct():
    assert initial_cash_for(LANE) == 1_000_000
    assert initial_cash_for(LANE,500000) == 500000
    assert len({e.design_hash for e in DividendIncomeResearch.designs(LANE)}) == len(MECHANISMS) == 5
    industry = pd.DataFrame([("A","银行","20100101","20200101"),("A","通信","20200101",None)],
                            columns=["ts_code","l1_name","in_date","out_date"])
    assert sector_at(industry, "20191231") == {"A":"银行"}
    assert sector_at(industry, "20200101") == {"A":"通信"}


def test_uneconomic_exit_or_unknown_yield_sends_no_sell_or_rebalance():
    day = pd.Timestamp("2021-06-30")
    target = pd.DataFrame([{"formation_date":day, "ts_code":"new", "target_weight":.05}])
    observation = SimpleNamespace(as_of=day, held={"old":20000}, close={"old":10.},
                                  lots={"old":(SimpleNamespace(acquired=day, quantity=20000,
                                                               taxable_per_share=1.),)})
    for trailing in ({"new":.05001,"old":.05}, {"new":.05}):
        policy = TaxAwarePolicy(target, {day:trailing}, 1.)
        assert policy.requests_with_account(day, day+pd.Timedelta(days=1), observation) == {}


def test_terminal_event_uses_remaining_shares_at_delisting():
    from quant_research.markets.dividend_income import action_issues
    days = pd.date_range("2024-01-01", periods=5)
    issues = [dict(ts_code=c, event_id="end:"+c, ex_date=days[-1], exposure_basis="ownership_at_delisting",
                   error="terminal entitlement unresolved") for c in ("exited","held")]
    positions = pd.DataFrame([("exited",days[0],200),("exited",days[1],0),("held",days[0],100)],
                             columns=["ts_code","trade_date","position_after"])
    assert action_issues(issues,positions,days).set_index("ts_code").affects_positions.to_dict() == {
        "exited":False,"held":True}
