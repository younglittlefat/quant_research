import ast
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_fundamental as signal
from quant_research_signals.model import SignalError
from quant_research_signal_runtime.trend_fundamental import denominator_matrices, weight_matrices, align_factor_scale
from quant_research.core.experiment import EvidenceError


def test_cash_reference_keeps_full_account_calendar_and_original_phase():
    dates = pd.bdate_range('2020-01-02', periods=9)
    formations = dates[[4, 8]]
    parent = pd.DataFrame([[.5, .5], [.25, .75]], index=formations, columns=['a', 'b'])
    result = signal.cash_reference({'sessions': dates, 'formations': formations,
                                   'targets': {'direct_parent': parent}, 'source_identity': 'fixture'})
    assert result.targets['cash'].index.equals(dates)
    assert result.targets['cash'].eq(0.).all().all()
    assert result.decisions.equals(formations)
    assert result.implementation['signal_start'] == str(formations[0].date())
    assert result.implementation['required_instruments'] == []
    assert parent.iloc[0].sum() == 1.


def test_growth_observes_previous_session_and_float32():
    dates = pd.bdate_range("2018-01-01", periods=150)
    earnings = pd.DataFrame({"a": np.exp(np.arange(150)/100.)}, index=dates, dtype=np.float32)
    actual = signal.growth_signals(earnings)
    expected = np.log(earnings.shift(1)).diff(63).astype(np.float32)
    pd.testing.assert_frame_equal(actual["ge63"], expected, check_exact=True)
    revised = earnings.copy()
    revised.iloc[-1] *= 10.
    pd.testing.assert_frame_equal(signal.growth_signals(revised)["ge63"], actual["ge63"], check_exact=True)


def test_percentile_is_strict_previous_756_with_252_minimum():
    dates = pd.bdate_range("2017-01-01", periods=1100)
    panel = pd.DataFrame([(day, code, float(i)) for i, day in enumerate(dates)
                          for code in signal.INDEX_CODES], columns=["trade_date", "index_code", "acceleration"])
    state = signal.acceleration_state(panel)
    assert state.iloc[:252].isna().all()
    assert state.iloc[252] == (252+.5)/(252+1.)
    assert state.iloc[-1] == (756+.5)/(756+1.)
    pd.testing.assert_series_equal(state.iloc[:700], signal.acceleration_state(panel[panel.trade_date <= dates[699]]), check_exact=True)


def test_future_constituent_cannot_change_past_pit_winsor_state():
    dates = pd.bdate_range("2017-01-01", periods=400)
    original = {"ge63": pd.DataFrame({"a": np.linspace(.01, .2, len(dates)), "b": .02}, index=dates),
                "ge126": pd.DataFrame({"a": .03, "b": .01}, index=dates)}
    weights = {code: pd.DataFrame({"a": .6, "b": .4}, index=dates) for code in signal.INDEX_CODES}
    first = signal.acceleration_panel(original, weights, winsor_eligibility=sum(weights.values()).gt(0.))
    future = {key: frame.assign(future=100.) for key, frame in original.items()}
    extended = {code: frame.assign(future=np.r_[np.zeros(350), np.full(50, .3)]) for code, frame in weights.items()}
    second = signal.acceleration_panel(future, extended, winsor_eligibility=sum(extended.values()).gt(0.))
    cutoff = dates[349]
    pd.testing.assert_frame_equal(first[first.trade_date <= cutoff].reset_index(drop=True),
                                  second[second.trade_date <= cutoff].reset_index(drop=True), check_exact=True)
    pd.testing.assert_series_equal(signal.acceleration_state(first).iloc[:350],
                                   signal.acceleration_state(second).iloc[:350], check_exact=True)


def test_carrier_requires_source_dates_and_preserves_normal_missing_fallback():
    day = pd.Timestamp("2020-01-08")
    parent = pd.DataFrame([[.1, .4, .3, .2, .01, .001]], index=[day], columns=list("abcdef"))
    eligible = pd.DataFrame(True, index=parent.index, columns=parent.columns)
    result, audit = signal.carrier_targets(parent, pd.Series([np.nan], index=[day]), eligible)
    assert result.loc[day].sum() == .5
    assert result.loc[day, "f"] == 0.
    assert audit.missing_state_fallback.all()
    with pytest.raises(SignalError, match="source dates missing"):
        signal.carrier_targets(parent, pd.Series(dtype=float), eligible)


def test_parent_keeps_same_day_target_ahead_of_future_halt():
    dates = pd.bdate_range("2019-01-01", periods=28)
    features = pd.DataFrame({"formation_date": dates, "ts_code": "a",
                             "premium_absorption20": [0.]*27+[1.]})
    base = pd.DataFrame(0., index=[dates[-1]], columns=["a"])
    current = pd.DataFrame(True, index=base.index, columns=base.columns)
    actual = signal.premium_absorption_parent(base, features, current)
    assert actual.iloc[0, 0] == .25
    unavailable = current.copy()
    unavailable.iloc[0, 0] = False
    assert signal.premium_absorption_parent(base, features, unavailable).iloc[0, 0] == 0.


def test_weight_snapshots_are_lagged_and_earnings_use_implied_price():
    dates = pd.bdate_range("2020-01-01", periods=3)
    codes = [f"stock{i:02}" for i in range(50)]
    raw = pd.DataFrame([(index, code, dates[0].strftime("%Y%m%d"), 2.)
                        for index in signal.INDEX_CODES for code in codes],
                       columns=["index_code", "con_code", "trade_date", "weight"])
    weights, _, symbols = weight_matrices(raw, dates)
    assert weights[signal.INDEX_CODES[0]].iloc[0].sum() == 0.
    assert weights[signal.INDEX_CODES[0]].iloc[1, 0] == np.float32(.02)
    frame = pd.DataFrame({"trade_date": ["20200101"], "ts_code": [codes[0]], "total_mv": [200.],
                          "total_share": [10.], "pe_ttm": [5.], "ps_ttm": [2.]})
    matrix = denominator_matrices(frame, dates, symbols)
    assert matrix["earnings"].iloc[0, 0] == np.float32(4.)
    assert matrix["sales"].iloc[0, 0] == np.float32(10.)


def test_premium_feature_waits_for_completed_five_session_response():
    calendar = pd.bdate_range("2019-01-01", periods=30)
    events = pd.DataFrame({"ts_code": ["a"], "trade_date": [calendar[5]], "discount": [.02]})
    weights = pd.DataFrame({"index_code": ["index", "index"], "trade_date": [calendar[0]]*2,
                            "con_code": ["a", "b"], "weight": [60., 40.]})
    stock = pd.DataFrame({"a": np.arange(30, dtype=float)+10.}, index=calendar)
    index = pd.DataFrame({"index": 100.}, index=calendar)
    formations = calendar[[9, 10, 11]]
    actual = signal.premium_absorption_features(events, weights, stock, index, calendar, formations, {"etf": "index"})
    assert actual.premium_absorption20.tolist() == [0., .6, .6]
    prefix = signal.premium_absorption_features(events, weights, stock.iloc[:12], index.iloc[:12],
                                                calendar[:12], formations, {"etf": "index"})
    pd.testing.assert_frame_equal(actual, prefix, check_exact=True)


def test_factor_scale_alignment_uses_retained_overlap_and_preserves_tail_ratios():
    original = pd.DataFrame({"ts_code": ["688041.SH"], "trade_date": ["20260908"], "adj_factor": [1.004]})
    incoming = pd.DataFrame({"ts_code": ["688041.SH"]*3+["other"],
        "trade_date": ["20260908", "20260909", "20260910", "20260910"],
        "adj_factor": [1.0032, 1.0032, 2.0064, 3.], "close_price": [100., 101., 52., 40.]})
    frozen = original.copy(deep=True)
    actual, receipt = align_factor_scale(original, incoming, code="688041.SH", anchor_date="20260908")
    pd.testing.assert_frame_equal(original, frozen, check_exact=True)
    assert receipt["aligned_anchor"] == original.adj_factor.iloc[0]
    assert actual.adj_factor.iloc[2]/actual.adj_factor.iloc[1] == incoming.adj_factor.iloc[2]/incoming.adj_factor.iloc[1]
    pd.testing.assert_series_equal(actual.close_price, incoming.close_price, check_exact=True)
    assert actual.adj_factor.iloc[0] == incoming.adj_factor.iloc[0]
    assert actual.adj_factor.iloc[3] == incoming.adj_factor.iloc[3]
    with pytest.raises(EvidenceError, match="same-day anchor"):
        align_factor_scale(original, incoming, code="688041.SH", anchor_date="20260909")
    other_overlap = pd.concat([original, pd.DataFrame({"ts_code": ["688041.SH"], "trade_date": ["20260909"], "adj_factor": [2.]})])
    with pytest.raises(EvidenceError, match="nonconstant"):
        align_factor_scale(other_overlap, incoming, code="688041.SH", anchor_date="20260908")


def test_pure_reconstruction_modules_have_no_external_io_imports():
    root = Path(signal.__file__).parent
    for name in ("trend_fundamental.py", "trend_comparable.py"):
        tree = ast.parse((root/name).read_text(encoding="utf-8"))
        imported = [node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
        imported += [alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names]
        assert not any(module.startswith(("tools", "scripts", "backtesting", "quant_research_signal_runtime"))
                       for module in imported)


def test_parent_readiness_keeps_warmup_but_rejects_missing_current_feature():
    from quant_research_signal_runtime.trend_fundamental import parent_feature_readiness
    dates = pd.bdate_range("2020-01-01", periods=30)
    features = pd.DataFrame({"formation_date": dates[:-1], "ts_code": "a",
                             "premium_absorption20": 0.})
    closes = pd.DataFrame({"a": 10.}, index=dates[[0, 25, 26, 29]])
    gaps, warmups = parent_feature_readiness(features, closes, ["a"])
    assert gaps[0]["dates"] == [str(dates[29].date())]
    assert warmups[0]["dates"] == [str(dates[i].date()) for i in (0, 25)]
    base = pd.DataFrame({"a": .4}, index=dates[[0, 25]])
    actual = signal.premium_absorption_parent(base, features, base.notna())
    pd.testing.assert_frame_equal(actual, base, check_exact=True)
