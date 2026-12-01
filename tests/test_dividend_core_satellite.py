from hashlib import sha256
import json
from pathlib import Path

import pandas as pd
import pytest

from quant_research_backtest_service import dividend_core_satellite as runner
from quant_research_backtest_service.child import call
from quant_research_backtest_service.protocol import ServiceError
from quant_research_signals.dividend_core_satellite import ALTERNATE, CORE, form_signals, total_return_close
from test_dividend_income_cash_account import event, market, run


def _variant():
    return {"schema": runner.V2, "study_id": "dividend-income-example-75", "core_weight": "0.75",
            "candidates": {"EXAMPLE01": "relative_total_return_126"}}


def test_definition_v2_inherits_v1_frozen_sources_costs_and_accounts():
    path = Path(__file__).resolve().parents[1] / "reports/dividend-core-satellite-20261201/definition.json"
    original = path.read_bytes()
    assert sha256(original).hexdigest() == "0e31ac3415cd132d0e312fb28c2d4f51c173a77622445c34f990a909fdec5d47"
    v1 = json.loads(original)
    assert runner.validate_definition(v1) == v1
    v2 = runner.validate_definition(_variant())
    assert len(runner.matrix(v2)) == 96
    for key in ("lane", "core_etf", "alternate_etf", "source_sha256", "cohorts", "scenarios", "market_history_start"):
        assert v1[key] == v2[key]
    assert v2["candidates"] == {"EXAMPLE01": ["relative_total_return_126", "static_dual_etf"]}
    decisions = [{"formation_date": "2024-01-31", "choices": {"relative_total_return_126": ALTERNATE}}]
    weights = runner._targets(decisions, v2["candidates"]["EXAMPLE01"][0], float(v2["core_weight"]))
    assert dict(zip(weights.ts_code, weights.target_weight)) == {CORE: .75, ALTERNATE: .25}


@pytest.mark.parametrize("patch", [
    {"study_id": runner.FIRST_STUDY},
    {"study_id": "dividend-income-../run"},
    {"study_id": "dividend-income-other:existing"},
    {"core_weight": "1.00"},
    {"core_weight": "0.000"},
    {"core_weight": 0.75},
    {"candidates": {}},
    {"candidates": {"../escape": "relative_total_return_126"}},
    {"candidates": {"OTHER": "external_signal"}},
    {"candidates": {"OTHER": ["relative_total_return_126", "static_cash"]}},
    {"candidates": {"C01": "downside_rms_63", "C02": "downside_rms_63"}},
    {"source_sha256": {"other-market": "0" * 64}},
    {"scenarios": {"normal": [50, 1, 1]}},
    {"cohorts": {"continuous": ["2024-01-01", "2024-02-01"]}},
    {"code": "arbitrary_module"},
])
def test_definition_v2_rejects_changes_outside_admitted_variant_fields(patch):
    with pytest.raises(ServiceError):
        runner.validate_definition({**_variant(), **patch})


def test_signal_wealth_marks_cash_right_at_ex_and_reinvests_on_payment():
    days = pd.bdate_range("2024-01-01", periods=7)
    price = pd.Series([10., 10., 9., 8., 8., 4., 5.], index=days)
    distributions = [dict(id="ex-cash", record=days[1], ex=days[2], pay=days[4], amount=1.)]
    conversions = [dict(effective=days[5], ratio=2.)]
    result = total_return_close(price, distributions, conversions)
    assert result.tolist() == [10., 10., 10., 9., 9., 9., 11.25]


def _history(days):
    return {"sessions": [day.date().isoformat() for day in days],
            "close": {CORE: [10.] * len(days), ALTERNATE: [10.] * len(days)},
            "cash_history_start": {CORE: "2016-01-01", ALTERNATE: "2016-01-01"},
            "distributions": [], "conversions": []}


def test_future_cash_does_not_change_pre_payment_eligibility_or_past_formations(tmp_path):
    days = pd.bdate_range("2024-01-01", "2024-04-30")
    history = _history(days)
    old = form_signals(history)
    history["distributions"] = [
        {"code": ALTERNATE, "id": "first", "visible": "2024-03-25", "record": "2024-03-27",
         "ex": "2024-03-28", "pay": "2024-04-02", "amount": 1.},
    ]
    evolved = call("dividend-core-signal", history, tmp_path / "signal.log")
    assert evolved[:2] == old[:2]
    assert evolved[2]["alternate_eligible"] is False
    assert evolved[2]["choices"]["static_dual_etf"] == CORE
    assert evolved[3]["alternate_eligible"] is True
    assert evolved[3]["choices"]["static_dual_etf"] == ALTERNATE
    assert evolved[3]["choices"]["paid_cash_growth_12_24"] == CORE
    assert evolved[3]["choices"]["total_return_trend_10_months"] == CORE


def _targets(days, choices):
    return runner._targets([{"formation_date": str(day.date()), "choices": {"strategy": choice}}
                            for day, choice in zip(days, choices)], "strategy", .7)


def test_full_core_matches_passive_and_return_to_core_uses_sale_proceeds():
    from quant_research.lanes.dividend_income import PassiveDividendFund

    days = pd.bdate_range("2024-01-02", periods=8)
    cash_event = event(CORE, days[2], days[3], days[4], 1.)
    m = market(days, {CORE: [10., 10., 11., 10., 10., 10., 10., 10.], ALTERNATE: 10.},
               stocks=(), actions=[cash_event])
    core = _targets(days[:-1], [CORE] * 7)
    passive = run(m, PassiveDividendFund(core))
    same = run(m, runner.CoreSatelliteTargets(core))
    pd.testing.assert_frame_equal(same["orders"], passive["orders"])
    pd.testing.assert_frame_equal(same["daily_equity"], passive["daily_equity"])
    tactical = _targets([days[0], days[5]], [ALTERNATE, CORE])
    changed = run(m, runner.CoreSatelliteTargets(tactical))
    sales = changed["orders"].query("fill_quantity < 0")
    assert sales.ts_code.tolist() == [ALTERNATE]
    assert changed["orders"].query("ts_code == @CORE").iloc[-1].fill_quantity >= 29_000
    runner._verify_orders(changed, m, {"delay": 1, "cost_multiple": 1.}, tactical, "candidate", days)
    # Remove both sides of an exit to keep their target IDs consistent. The prior holding still requires the exit.
    missing_exit = {**changed, **{name: changed[name].loc[~changed[name].target_id.isin(sales.target_id)]
                                 for name in ("orders", "targets")}}
    with pytest.raises(ServiceError, match="dividend_executed_targets_differ"):
        runner._verify_orders(missing_exit, m, {"delay": 1, "cost_multiple": 1.}, tactical, "candidate", days)
    runner._verify_distributions(changed, m, days)
    corrupted = {**changed, "corporate_actions": changed["corporate_actions"].assign(cash=0.)}
    with pytest.raises(ServiceError, match="dividend_distribution_entitlement_differs"):
        runner._verify_distributions(corrupted, m, days)


def test_service_replay_then_independent_readback_with_synthetic_market(tmp_path, monkeypatch):
    from quant_research_backtest_service.worker import _checked_audit

    days = pd.bdate_range("2023-12-29", "2024-01-31")
    cash_event = event(CORE, days[2], days[3], days[4], 1.)
    m = market(days, {CORE: [10.] * 3 + [9.] * (len(days)-3), ALTERNATE: 10.},
               stocks=(), actions=[cash_event])
    history = _history(days)
    path = Path(tmp_path)
    decisions = call("dividend-core-signal", history, path / "signal.log")
    definition = {"cohorts": {"continuous": ["2024-01-01", "2024-01-31"]},
                  "scenarios": {"normal": [1_000_000, 1, 1]}, "source_sha256": {}}
    mechanisms = {"candidate": "relative_total_return_126", "base": "base", "control": "static_cash"}
    targets = {role: runner._targets(decisions, mechanism, .7) for role, mechanism in mechanisms.items()}
    monkeypatch.setattr(runner, "_setup", lambda *args: (definition, m, decisions, mechanisms, targets))
    receipt = runner.replay({}, path, None, "fixture-build", "fixture-trial")
    audited = runner.verify({}, path, receipt, None, "fixture-build", "fixture-trial")
    _checked_audit({"accounts": runner.matrix(definition)}, audited)
    summaries = {row["role"]: row for row in audited["evaluation"]["accounts"]}
    assert summaries["candidate"]["total_return"] == summaries["base"]["total_return"]
    assert summaries["base"]["net_cash_dividends_cny"] == 99_800.
    assert 0 < summaries["control"]["net_cash_dividends_cny"] < summaries["base"]["net_cash_dividends_cny"]
