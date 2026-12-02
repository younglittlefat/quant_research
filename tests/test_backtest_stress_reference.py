from contextlib import nullcontext
from copy import deepcopy

import numpy as np
import pandas as pd
import pytest

from quant_research_backtest_service import stress_reference as ref
from quant_research_backtest_service.stress_native import concentration, sector_concentration
from test_backtest_service import (ACCOUNTS, QueueFixture, RUNNERS, make_worker, plan, submit, validate)
from quant_research_backtest_service.protocol import ServiceError


def daily(returns):
    return pd.DataFrame({"trade_date": pd.bdate_range("2025-12-30", periods=len(returns)),
                         "daily_return": returns, "nav_cny": 100 * np.cumprod(1 + np.array(returns))})


def test_two_years_positive_profit_denominator_and_withdrawal():
    d = daily([.1, -.05, 0, 0])
    d["withdrawal_cny"] = [0, 0, 10, 0]
    d.loc[2:, "nav_cny"] -= 10
    pnl = pd.DataFrame([(d.trade_date[0], "A", 12), (d.trade_date[0], "B", -2),
                        (d.trade_date[1], "C", 1), (d.trade_date[1], "B", -6.5)],
                       columns=["trade_date", "ts_code", "pnl_contribution_cny"])
    c = concentration(d, pnl)["years"]
    assert c["2025"]["share_of_positive_pnl"] == pytest.approx(12/13)
    assert c["2025"]["net_pnl"] == 4.5
    assert c["2026"]["share_of_positive_pnl"] is None
    mapping = pd.DataFrame([("A", "20240101", None, "Bank"), ("B", "20251231", None, "Bank")],
                           columns=["ts_code", "in_date", "out_date", "l1_name"])
    s = sector_concentration(d, pnl, mapping, {"A", "B"})
    assert s["unclassified_or_ambiguous_rows"] == 1
    assert s["years"]["2025"]["top_profitable_group"] == "Bank"
    assert s["years"]["2025"]["share_of_positive_pnl"] == pytest.approx(5.5/6.5)
    with pytest.raises(ValueError, match="reconcile"):
        concentration(d, pnl.iloc[1:])


def test_common_evidence_calendars_blocked_and_aliases(tmp_path):
    normal = daily([.01, -.02, .03] * 12)
    for name, pnl in (("n", normal), ("h", normal.assign(daily_return=0.)), ("d", normal.iloc[:-1])):
        folder = tmp_path/name
        folder.mkdir()
        pnl.to_parquet(folder/"daily_equity.parquet")
    rows = []
    for role, scenario, name in [("candidate","normal","n"), ("candidate","cost","h"),
                                 ("candidate","late","d"), ("base","normal","n"), ("open","cost","h")]:
        rows.append(dict(role=role, scenario=scenario, cohort="sample", computation_id=name,
                         evidence=[name+"/daily_equity.parquet"]))
    rows.append(dict(role="blocked", scenario="normal", cohort="sample", computation_id="b", evidence=["blocked.json"]))
    report = ref.Reference(rows).finish(tmp_path, {"accounts": rows, "evaluation": {"accounts": [
        {**rows[-1], "status": "unavailable", "reason": "held corporate event"}]}})
    r = report["roles"]
    assert r["candidate"]["verified_scenarios"]["cost"]["metrics"]["annual_return"] == 0
    assert "calendar" in r["candidate"]["verified_scenarios"]["late"]["reason"]
    assert r["candidate"]["normal"] == r["base"]["normal"]
    assert r["base"]["worst_realized_20_sessions"]["sessions"] == 20
    assert r["base"]["execution"]["status"] == r["base"]["concentration"]["status"] == "unavailable"
    assert r["open"]["status"] == "unavailable"
    assert r["blocked"]["normal"]["reason"] == "held corporate event"


def test_signed_default_retry_read_and_financial_parity(tmp_path, monkeypatch):
    calls = []
    def runner(*_):
        def replay(_, folder):
            daily([0., -.02, .01] * 9).to_parquet(folder/"daily_equity.parquet", index=False)
            return {"completed": True}
        def verify(_, folder, receipt):
            calls.append(receipt)
            return {"accounts": [{**ACCOUNTS[0], "computation_id": "a"*64, "evidence": ["daily_equity.parquet"]}],
                    "evaluation": {"qualification": {"eligible": False}}, "audit_version": "fixture_v1"}
        return replay, verify
    monkeypatch.setitem(RUNNERS, "historical", runner)
    for label in ("default", "off"):
        folder = tmp_path/label
        folder.mkdir()
        worker, api = make_worker(folder, plan(), QueueFixture())
        if label == "off":
            monkeypatch.setattr(ref, "collect_reference", lambda _: nullcontext(None))
        submit(api)
        job = worker.step()
        signed = validate(worker, job["attestation"])
        assert signed["evaluation"]["qualification"] == {"eligible": False}
        if label == "default":
            expected = signed["accounts"]
            assert signed["evaluation"]["stress_reference"]["roles"]["candidate"]["worst_realized_20_sessions"]["status"] == "available"
            for _ in range(2):
                assert validate(worker, job["attestation"]) == signed
            changed = deepcopy(job["attestation"])
            changed["manifest"]["evaluation"]["stress_reference"]["roles"] = {}
            with pytest.raises(ServiceError):
                validate(worker, changed)
        else:
            assert expected == signed["accounts"] and "stress_reference" not in signed["evaluation"]
    assert len(calls) == 2



def test_three_native_failures_match_independently_removed_orders():
    from test_dividend_income_cash_account import ETF, STOCK, Orders, buy, market, run
    from quant_research_backtest_service.stress_native import risk
    days = pd.bdate_range("2025-01-06", periods=8)
    venue = market(days, {ETF: np.linspace(10, 11, len(days)), STOCK: np.linspace(10, 9, len(days))})
    schedule = {days[1]: {ETF: buy(.1), STOCK: buy(.1)}, days[2]: {ETF: buy(.2)},
                days[3]: {STOCK: buy(.3)}, days[4]: {ETF: buy(.35)}, days[5]: {STOCK: buy(.4)}}
    row = ACCOUNTS[0]
    normal = run(venue, Orders(schedule))
    with ref.collect_reference([row]) as reference:
        ref.observe_book(row, normal, lambda fault: run(venue, Orders(schedule), execution_fault=fault)["daily_equity"])
    results = reference.faults[ref.key(row)]["samples"]
    assert len(results) == 3
    for result in results:
        keep = deepcopy(schedule)
        chosen = result["selection"]
        if result["case"] == "miss_rebalances":
            for day in chosen:
                keep.pop(pd.Timestamp(day))
        elif result["case"] == "miss_buys":
            for day, code in chosen:
                del keep[pd.Timestamp(day)][code]
        else:
            for orders in keep.values():
                orders.pop(chosen[0], None)
        gold = run(venue, Orders(keep))["daily_equity"]
        assert result["metrics"] == risk(gold)
        assert result["baseline_fills_with_suppressed_intent"] >= 3
    assert len({case["metrics"]["total_return"] for case in results}) == 3


def test_historical_trend_string_booking_dates_reconcile_with_datetime_calendar(tmp_path):
    dates = pd.bdate_range("2025-01-06", periods=3)
    stamps = dates.strftime("%Y-%m-%d")
    tables = {
        "daily_equity": pd.DataFrame({"trade_date": dates, "daily_return": [0, .02, -1/102]}),
        "daily_account": pd.DataFrame({"trade_date": stamps, "reported_nav": [100,102,101]}),
        "positions": pd.DataFrame({"trade_date": stamps, "ts_code": ["A"]*3, "market_value": [50,52,51]}),
        "fills": pd.DataFrame({"trade_date": [stamps[0]], "ts_code": ["A"], "fill_notional": [50.], "cost": [0.]}),
        "corporate_actions": pd.DataFrame(columns=["trade_date","ts_code","kind","receivable_delta"]),
        "execution_contract": pd.DataFrame({"initial_cash": [100.]}),
    }
    for name, frame in tables.items():
        frame.to_parquet(tmp_path/(name + ".parquet"), index=False)
    row = {**ACCOUNTS[0], "computation_id": "a"*64, "evidence": [k + ".parquet" for k in tables]}
    report = ref.Reference([row]).report(tmp_path, {"accounts": [row], "evaluation": {}})
    year = report["roles"]["candidate"]["concentration"]["years"]["2025"]
    assert year["net_pnl"] == 1 and year["share_of_positive_pnl"] == 1
