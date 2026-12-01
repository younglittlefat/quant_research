from math import fsum

import numpy as np
import pandas as pd

from quant_research_signal_runtime.dividend_cash_coverage_features import (
    DividendCashCoverageFormations, IncomeCoverageStatements, fiscal_paid_bounds,
)
from quant_research_signal_runtime.dividend_paid_history import PaidStockHistory
from quant_research_signal_runtime.dividend_sleeve_leadership_features import LaggedDividendSleeveFormations
from quant_research_signals.dividend_cash_coverage import IncomeSecurity, cash_coverage_weights, coverage


def security(code, sector, income, latest=True, previous=True):
    return IncomeSecurity(code, sector, income, latest, previous)


R = {"R": 1.}
X = {"X": 1.}
B = {"B": 1.}


def test_portfolios_and_controls_keep_the_original_industry_budget_and_distinguish_missing_prior_values():
    rows = [security("a", "A", .10, previous=None), security("b", "A", .09),
            security("c", "B", .08, previous=False), security("d", "C", .07), security("e", "D", .07)]
    daily = {"b": [.01] * 100, "d": [-.01] * 100, "e": [.1] * 99}
    target, quarterly = cash_coverage_weights("20200123", R, X, B, rows, daily)
    assert quarterly == ("b", "d", "e")
    assert target["control_DSU01"] == R
    assert target["DSU01"] == target["control_DSU03"] == target["control_DSU05"]
    assert target["DSU01"] == {"X": 9/16, "B": 1/4, "b": 1/16, "d": 1/16, "e": 1/16}
    assert target["DSU02"] == {"X": 3/8, "B": 1/4, "b": 1/8, "d": 1/8, "e": 1/8}
    assert target["control_DSU02"] == {"X": 1/4, "B": 1/4, "a": 1/8, "c": 1/8, "d": 1/8, "e": 1/8}
    assert target["DSU03"] == {"X": 11/16, "B": 1/4, "b": 1/16}
    assert all(fsum(result.values()) == 1. for result in target.values())


def test_downside_ranks_only_before_income_half_and_both_arms_use_the_same_return_coverage():
    rows = [security("a", "A", .08), security("b", "A", .07), security("c", "C", .06),
            security("d", "D", .055), security("e", "E", .05)]
    observed = {"a": [-.03, .02]*50, "b": [-.001, .005]*50, "c": [0.]*99, "d": [.05]*126}
    target, _ = cash_coverage_weights("20200123", R, X, B, rows, observed)
    assert target["DSU04"] == {"X": 7/12, "B": 1/3, "b": 1/12}
    assert target["control_DSU04"] == {"X": 7/12, "B": 1/3, "a": 1/12}


def test_quarterly_state_preserves_original_order_resolves_reclassification_and_does_not_refill_until_quarter_end():
    rows = [security("a", "A", .08), security("b", "B", .07), security("c", "C", .06)]
    _, state = cash_coverage_weights("20191231", R, X, B, rows, {})
    assert state == ("a", "b", "c")
    next_rows = [security("a", "B", .08), security("b", "B", .20),
                 security("c", "C", .06, previous=None), security("d", "D", .10)]
    january, state = cash_coverage_weights("20200123", R, X, B, next_rows, {}, state)
    assert state == ("a",)
    assert january["DSU05"] == {"X": 11/16, "B": 1/4, "a": 1/16}
    assert january["control_DSU05"] == {"X": 5/8, "B": 1/4, "b": 1/16, "d": 1/16}
    _, state = cash_coverage_weights("20200228", R, X, B, rows, {}, state)
    assert state == ("a",)
    _, state = cash_coverage_weights("20200331", R, X, B, rows, {}, state)
    assert state == ("a", "b", "c")


def event(code, fiscal, publication, record, ex, pay, bound=20., cash=1., conflict=False):
    return dict(ts_code=code,end_date=fiscal,publication=publication,record_date=record,ex_date=ex,pay_date=pay,
                payout_bound=bound,cash_per_share=cash,share_ratio=0.,ledger_version=True,conflict=conflict)


def test_fiscal_cash_uses_paid_components_needs_the_year_end_anchor_and_waits_for_disclosed_payments():
    rows = [
        event("A", "20190630", "20190801", "20190818", "20190819", "20190820", bound=10.),
        event("A", "20191231", "20200501", "20200515", "20200516", "20200518", bound=20.),
        event("A", "20190930", "20200701", "20200703", "20200704", "20200708", bound=5.),
        event("B", "20190630", "20190801", "20190818", "20190819", "20190820"),
        event("C", "20190630", "20190801", "20190818", "20190819", "20190820", bound=0.),
        event("C", "20191231", "20200501", "20200515", "20200516", "20200518"),
    ]
    events = pd.DataFrame(rows)
    prices = pd.Series({"A": 10., "B": 10., "C": 10.}).rename_axis("ts_code")
    assert fiscal_paid_bounds(events,"20200701",prices).get(("A","20191231")) == 30.
    assert ("A","20191231") not in fiscal_paid_bounds(events,"20200703",prices)
    assert ("A","20191231") not in fiscal_paid_bounds(events,"20200706",prices)
    assert fiscal_paid_bounds(events,"20200708",prices).get(("A","20191231")) == 35.
    totals = fiscal_paid_bounds(events,"20200708",prices)
    assert ("B","20191231") not in totals and np.isnan(totals[("C","20191231")])


def test_unresolvable_fiscal_event_and_same_day_duplicate_entitlements_do_not_create_partial_totals():
    annual = event("A", "20191231", "20200501", "20200515", "20200516", "20200518")
    unknown = event("A", None, "20200601", "20200614", "20200615", "20200616")
    duplicate = {**annual, "end_date": "20190630"}
    prices = pd.Series({"A": 10.}).rename_axis("ts_code")
    assert fiscal_paid_bounds(pd.DataFrame([annual]), "20200630", prices).get(("A","20191231")) == 20.
    for rows in ([annual, unknown], [annual, duplicate], [annual, {**unknown,"end_date":"20190930","pay_date":None}]):
        assert ("A","20191231") not in fiscal_paid_bounds(pd.DataFrame(rows), "20200630", prices)


def test_latest_visible_fiscal_record_is_not_replaced_with_older_complete_values(tmp_path):
    base = [("A","20191231","20200422","20200423",1e6,"1"),("A","20201231","20210421","20210422",2e6,"1")]
    income_columns = ["ts_code","end_date","ann_date","f_ann_date","n_income_attr_p","comp_type"]
    pd.DataFrame(base,columns=income_columns).to_parquet(tmp_path/"income.parquet")
    cash = [(*base[0][:4],1e6), ("A","20201231","20210421","20210426",3e6),
            ("A","20201231","20210426","20210426",2e6)]
    pd.DataFrame(cash,columns=[*income_columns[:4],"n_cashflow_act"]).to_parquet(tmp_path/"cashflow.parquet")
    statements = IncomeCoverageStatements(tmp_path)
    choices = {"A"}
    payout = {("A","20191231"): .8e6, ("A","20201231"): 1.5e6}
    assert statements.latest_periods("20210422",choices) == {"A":"20191231"}
    assert statements.fiscal_coverage("A","20191231",payout) is True
    assert statements.latest_periods("20210423",choices) == {"A":"20201231"}
    assert statements.fiscal_coverage("A","20201231",payout) is None
    statements.latest_periods("20210427",choices)
    assert statements.fiscal_coverage("A","20201231",payout) is None
    assert coverage(-1.,3.,2.) is False and coverage(1.,3.,0.) is None
    assert coverage(2., 3., np.float64(2.)) is True
    assert coverage(1., 3., np.float64(2.)) is False


def test_observed_stock_day_is_never_revised_by_an_implementation_announcement_after_its_close():
    observer = object.__new__(DividendCashCoverageFormations)
    observer.calendar = pd.Index(["20200102","20200103","20200106","20200107"])
    observer._economic_days = {}
    prices = pd.Series([10.,9.,9.,9.],index=observer.calendar)
    reference = pd.Series([10.,9.,9.,9.],index=observer.calendar)
    announced_later = pd.DataFrame([event("A","20191231","20200106","20200102","20200103","20200103")])
    history = PaidStockHistory(prices,reference,None,announced_later)
    observer.stock = lambda code: history
    assert np.isnan(observer._income_window("A",1)[-1])
    assert np.isnan(observer._income_window("A",3)[1])
    assert observer._income_window("A",3)[-1] == 0.
    assert observer._mark_previous.__func__ is LaggedDividendSleeveFormations._mark_previous
