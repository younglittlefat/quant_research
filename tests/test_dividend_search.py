from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from quant_research_signal_runtime.dividend_paid_history import _economic_history, _quote_history
from quant_research_signal_runtime.dividend_search_features import _history_medians, _risk_scores, _surplus
from quant_research_signals.dividend_search import BASE, ROLES, search_weights


def stock(code, **features):
    return {"code": code, "sector": code, "price": 10., "yield_ttm": .06,
            "stable_yield": .05, "adv20": 5_000_000., "downside_rms": .01,
            "prior_yield_median": .06, "prior_paid_dps_median": .60,
            "surplus_on_assets": .03, "relative_strength": 0., **features}


def test_matched_stock_controls_and_common_sector_and_capacity_constraints():
    rows = [stock(f"bank{i}", sector="bank", yield_ttm=.20 - i / 100) for i in range(6)]
    rows += [stock("small", adv20=4_999_999.99), stock("unknown", sector="未知"),
             stock("unquoted", price=np.nan), stock("cut", yield_ttm=0)]
    targets = search_weights(rows)
    assert tuple(targets) == ROLES
    assert set(targets["control_DSS05"]) == {"bank0", "bank1", "bank2", "bank3", BASE}
    for weights in targets.values():
        assert len([name for name in weights if name.startswith("bank")]) <= 4
        assert sum(weights.values()) == pytest.approx(1)
        assert set(weights).isdisjoint({"small", "unknown", "unquoted", "cut"})
    assert all(weights == {BASE: 1} for weights in search_weights([]).values())


def test_downside_cash_valuation_and_retained_cash_reorder_their_paired_pools():
    targets = search_weights([
        stock("A", stable_yield=.07, yield_ttm=.07, downside_rms=.02,
              prior_yield_median=.14, surplus_on_assets=0),
        stock("B", stable_yield=.10, yield_ttm=.06, downside_rms=0,
              prior_yield_median=.03, surplus_on_assets=.01),
        stock("C", stable_yield=None, yield_ttm=.05, prior_paid_dps_median=.70,
              surplus_on_assets=np.nan),
    ])
    for candidate in ("DSS01", "DSS02", "DSS03"):
        assert list(targets[candidate]) == ["B", "A", BASE]
        assert list(targets["control_" + candidate]) == ["A", "B", BASE]


def test_average_tie_rank_matches_relative_strength_control_eligibility():
    rows = [stock("C", relative_strength=.20), stock("B", relative_strength=.20),
            stock("A", yield_ttm=.07, relative_strength=0), stock("D", relative_strength=None)]
    targets = search_weights(rows)
    # A combines ranks (1, 1/3); B and C combine (1/2, 5/6), so all three tie.
    assert list(targets["DSS04"]) == ["A", "B", "C", BASE]
    assert list(targets["control_DSS04"]) == ["A", "B", "C", BASE]


def test_rank_buffer_keeps_rank_30_not_rank_31_and_never_new_future_members():
    rows = [stock(f"S{i:02d}", yield_ttm=.1 - i / 1000) for i in range(1, 33)]
    targets = search_weights(rows, previous_dss05=["S30", "S31", "FUTURE", BASE])
    assert list(targets["DSS05"]) == ["S30", *(f"S{i:02d}" for i in range(1, 20))]
    assert list(targets["control_DSS05"]) == [f"S{i:02d}" for i in range(1, 21)]


def test_paid_history_rolls_already_paid_per_share_through_only_effective_splits():
    dates = pd.date_range("2020-01-01", periods=6, freq="ME").strftime("%Y%m%d")
    past = [(day, {"A": (10., .1)}) for day in dates]
    splits = [("20200630", 2.), ("20200715", 1.25)]
    historical_yield, historical_dps = _history_medians(past, "A", splits, "")
    assert historical_yield == .1
    assert historical_dps == .4
    assert all(np.isnan(n) for n in _history_medians(past, "A", splits, "20200215"))


def test_adv_is_twenty_consecutive_sessions_in_thousand_yuan_through_formation(tmp_path):
    dates = pd.bdate_range("2019-12-01", periods=21).strftime("%Y%m%d").rename("trade_date")
    quotes = pd.DataFrame(dict(ts_code="A", trade_date=dates, close=5., pre_close=5., volume=1., amount=5000.))
    quotes.at[0, "amount"] = 0.
    directory = tmp_path / "quotes_verified"
    directory.mkdir()
    quotes.to_parquet(directory / "A.parquet")
    _, _, adv = _quote_history(tmp_path, "A", dates)
    assert adv.iloc[:-1].isna().all()
    assert adv.iloc[-1] == 5_000_000.


def test_return_ex_day_awards_known_old_share_rights_and_respects_revisions_and_gaps():
    dates = ["20200102", "20200103", "20200106", "20200107", "20200108", "20200109"]
    close = pd.Series([10., 4.5, 4.5, np.nan, 4.5, 4.5], index=dates)
    # A provider leaving pre_close unchanged does not suppress a valid disclosed action.
    reference = pd.Series([10., 10., 4.5, 4.5, 4.5, 4.2], index=dates)
    events = pd.DataFrame([
        ("20191231", "20191231", "20200102", "20200103", 1., 1., False),
        ("20200103", "20191231", "20200102", "20200103", 2., 1., False),
    ], columns="publication end_date record_date ex_date cash_per_share share_ratio conflict".split())
    first, _, _ = _economic_history(close, reference, events, "20200103", True)
    assert first.loc["20200103"] == 0
    later, _, unresolved = _economic_history(close, reference, events, "20200109", True)
    assert later.loc["20200103"] == pytest.approx(.1)
    assert later.loc["20200106"] == 0
    assert later.loc[["20200107", "20200108", "20200109"]].isna().all()
    assert unresolved == {"20200109"}


def test_disclosed_cash_does_not_excuse_unexplained_simultaneous_reference_reset():
    dates = ["20200102", "20200103", "20200106"]
    close = pd.Series([10., 7., 7.], index=dates)
    reference = pd.Series([10., 7., 7.], index=dates)
    events = pd.DataFrame([
        ("20191231", "20191231", "20200102", "20200103", 1., 0., False),
    ], columns="publication end_date record_date ex_date cash_per_share share_ratio conflict".split())
    returns, _, unresolved = _economic_history(close, reference, events, "20200106", True)
    assert unresolved == {"20200103"}
    assert np.isnan(returns.loc["20200103"])
    reference.loc["20200103"] = 9.01  # A one-tick reference rounding discrepancy is fine.
    returns, _, unresolved = _economic_history(close, reference, events, "20200106", True)
    assert not unresolved
    assert returns.loc["20200103"] == pytest.approx(-.2)


def test_risk_windows_use_exact_lags_joint_days_and_rms_counts_positive_days():
    days = [date(2020, 1, 1) + timedelta(days=i) for i in range(127)]
    stock_returns = pd.Series(0., index=days)
    base_returns = stock_returns.copy()
    stock_returns.iloc[-126] = .1
    stock_returns.iloc[-22] = .2
    stock_returns.iloc[-21] = .8
    stock_returns.iloc[-1] = -.1
    base_returns.iloc[-126] = np.nan
    downside, strength = _risk_scores(stock_returns, base_returns)
    assert downside == pytest.approx(.1 / np.sqrt(63))
    assert strength == pytest.approx(.2)
    stock_returns.iloc[:-20] = np.nan
    assert np.isnan(_risk_scores(stock_returns, base_returns)[1])


def test_same_publication_conflict_remains_unknown_until_later_visible_revision():
    statement = pd.Series(dict(comp_type="1", end_date="20201231", payout=5., total_assets=20.,
                               n_income_attr_p=11., n_cashflow_act=9.))
    conflicts = [{("A", "20201231"): pd.Series([True, False], index=["20210301", "20210309"])}]
    assert np.isnan(_surplus(statement, "A", "20210309", conflicts))
    assert _surplus(statement, "A", "20210310", conflicts) == .2
    assert np.isnan(_surplus(statement, "A", "20210310", [{("A", "20201231"):
                      pd.Series([True], index=["20210301"])}]))
