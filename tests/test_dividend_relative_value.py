from math import isnan

import pandas as pd
import pytest

from quant_research_signal_runtime import dividend_relative_value_features as runtime
from quant_research_signals import dividend_relative_value as signal
from quant_research_signals.dividend_sectors import BASE, NAMED_BANKS


def _row(code, cash=.05, adv=5_000_000):
    return dict(code=code, sector="银行", price=10., yield_ttm=cash, stable_yield=cash,
                adv20=adv, record_income_score=0.)


def test_relative_quotient_excludes_initial_and_final_wealth_and_preserves_session_windows():
    typical = signal.peer_valuation([.01] * 100, [0.] * 100)
    assert typical.quotient == pytest.approx((1.01 ** 100) / (1.01 ** 50))
    assert typical.recent_wealth == pytest.approx(1.01 ** 21)
    assert signal.peer_valuation([0.] * 99, [0.] * 99) is None
    assert signal.peer_valuation([0.] * 125 + [None], [0.] * 126) is None
    assert signal.peer_valuation([0.] * 125 + [-1.], [0.] * 126) is None
    assert signal.peer_valuation([0.] * 126, [0.] * 125 + [-1.]) is None
    first = [.01] * 105
    assert signal.peer_valuation(first + [None] * 5 + [0.] * 16, [0.] * 126).recent_wealth is None
    assert signal.peer_valuation(first + [None] * 4 + [0.] * 17, [0.] * 126).recent_wealth == 1.
    with pytest.raises(ValueError, match="unaligned"):
        signal.peer_valuation([.01] * 100, [0.] * 101)


def test_current_stock_is_not_in_peer_mean_and_coverage_uses_all_known_membership():
    codes = NAMED_BANKS
    rows = [_row(code) for code in codes]
    daily = {code: [0.] * 126 for code in codes}
    daily[codes[0]] = [.04] * 126
    daily[codes[-1]][-1] = None
    valuation = signal._relative_scores(rows, daily)[codes[0]]
    assert valuation == signal.peer_valuation(daily[codes[0]], [0.] * 126)
    daily[codes[-2]][-1] = None
    assert codes[0] not in signal._relative_scores(rows, daily)
    assert signal._relative_scores(rows[:2], daily) == {}


def test_income_and_repair_gates_use_matched_controls_and_set_seasonal_etf_only_as_frozen(monkeypatch):
    a, b, c, d, e, f = NAMED_BANKS
    q = dict(zip(NAMED_BANKS, (signal.RelativeValue(.81, .90), signal.RelativeValue(.83, 1.04),
                              signal.RelativeValue(.97, 1.02), signal.RelativeValue(.60, None),
                              signal.RelativeValue(.99, 1.), signal.RelativeValue(1.04, 1.12))))
    monkeypatch.setattr(signal, "_relative_scores", lambda rows, daily: {r["code"]: q[r["code"]] for r in rows})
    rows = [_row(code, cash) for code, cash in zip(NAMED_BANKS, (.05, .06, .07, .03, .02, .01))]
    targets = signal.relative_value_weights(rows, {}, .04)
    assert targets["DSL01"] == {a: 1/3, b: 1/3, d: 1/3}
    assert targets["control_DSL01"] == dict.fromkeys(NAMED_BANKS, 1/6)
    assert targets["DSL02"] == {a: .25, b: .25, BASE: .5}
    assert targets["control_DSL02"] == {b: .25, c: .25, BASE: .5}
    assert targets["DSL03"] == {b: .25, c: .25, BASE: .5}
    assert targets["control_DSL03"] == {a: .25, b: .25, BASE: .5}


def test_liquid_universe_is_fixed_before_relative_ranking_and_same_scores_tie_by_paid_yield():
    other = tuple(f"00000{i}.SZ" for i in range(1, 7))
    codes = (*NAMED_BANKS, *other)
    rows = [_row(code, .03 + i / 1000, 20_000_000 - i * 500_000) for i, code in enumerate(codes)]
    daily = {code: [0.] * 126 for code in codes}
    targets = signal.relative_value_weights(rows, daily, None)
    assert targets["DSL04"] == dict.fromkeys(codes[6:10], .25)
    assert targets["control_DSL04"] == dict.fromkeys(codes[:4], .25)
    assert signal.relative_value_weights(reversed(rows), daily, None) == targets


def test_bond_protection_needs_50_common_sessions_latest_and_all_strict_inequalities():
    bank = NAMED_BANKS[0]
    rows = [_row(bank)]
    normal = {bank: 1/6, BASE: 5/6}
    half = {bank: 1/12, BASE: 5/12}
    daily = {bank: [-.10] * 63, BASE: [.003] * 63, signal.TREASURY: [None] * 13 + [0.] * 50}
    targets = signal.relative_value_weights(rows, daily, None)
    assert targets["DSL05"] == normal and targets["control_DSL05"] == half
    for stock_fund in (0., -.003):
        daily[BASE] = [stock_fund] * 63
        targets = signal.relative_value_weights(rows, daily, None)
        assert targets["DSL05"] == (half if stock_fund < 0 else normal)
        assert targets["control_DSL05"] == half
    for bond in ([None] * 14 + [0.] * 49, [0.] * 62 + [None]):
        daily[signal.TREASURY] = bond
        targets = signal.relative_value_weights(rows, daily, None)
        assert targets["DSL05"] == targets["control_DSL05"] == normal
    with pytest.raises(ValueError, match="observation"):
        signal.relative_value_weights([_row(signal.TREASURY)], daily, None)


def test_treasury_window_uses_original_close_and_only_previously_announced_ex_right(monkeypatch):
    before, day = "20200103", "20200106"
    observer = object.__new__(runtime.DividendRelativeValueFormations)
    observer.treasury_close = pd.Series([120., 118.5], index=[before, day])
    observer.treasury_reference = pd.Series([float("nan"), 119.], index=[before, day])
    rule = dict(publication=before, record_date=before, ex_date=day, cash_per_share=1., share_ratio=0., conflict=False)
    observer.treasury = pd.DataFrame([rule])
    observer.monthly_inputs = lambda *_: ([], {}, None)
    observer.collect = lambda *_: None
    returns = []

    def inspect(rows, daily, score):
        returns.append(daily[signal.TREASURY][-1])
        return {}

    monkeypatch.setattr(runtime, "relative_value_weights", inspect)
    panel = pd.DataFrame(columns=["sector"])
    observer.observe(day, panel, None, {})
    observer.treasury = pd.DataFrame([dict(rule, publication=day)])
    observer.observe(day, panel, None, {})
    assert returns[0] == pytest.approx(119.5 / 120 - 1.)
    assert isnan(returns[1])
