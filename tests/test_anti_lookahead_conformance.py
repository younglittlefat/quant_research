"""Universal hard gates, behavioral markers and counts on native research functions."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
from contextlib import closing, nullcontext
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from ops.backtest_service.formed_research_orders import check_stock_targets
from ops.live_shortlist import comparison
from quant_research.core.admission import DecisionClock
from quant_research.core.asof import asof, declared_universe_metadata
from quant_research.core.experiment import EvidenceError
from quant_research.core.lookahead_diagnostics import (
    c1_trigger_census, c8_equal_exposure_derisk, c9_cashflow_conservation,
    c10_data_adjudication_symmetry, deduplicate_behaviors,
)
from quant_research.core.visibility import prior_results_visible
from quant_research.lanes import adapters, etf, fsta, stocks
from quant_research.lanes.conformance import (
    ConformanceAdapter, u1_future_perturbation_check, u2_truncation_equivalence_check,
    u6_ticker_rename_blind_test, u7_calendar_shift_blind_test, u9_evaluator_integrity_check,
)
from quant_research.markets import book, cash_account
from quant_research_signal_runtime.dividend_features import sector_asof
from quant_research_signals.dividend_profit_leaders import monthly_profit_leaders


STOCK = "equity_market_neutral"
FIRE = "bank_fire_cashflow"
FSTA = "financial_sector_tactical_allocation"
ETF = "adaptive_etf_rotation"
TREND = "trend_following"
DIVIDEND = "a_share_dividend_income"
DAYS = pd.bdate_range("2022-01-04", periods=24)
ROOT = Path(__file__).resolve().parents[1]


def prepared_research(lane, **fields):
    # Supply native in-memory state at the snapshot-loader boundary. All
    # calculation, replay, and audit methods are those of the registered class.
    research = object.__new__(adapters.REGISTRY[lane])
    research.__dict__.update(lane=lane, keys=["score"], sources={"snapshot": "fixture"},
                             clock=DecisionClock(), initial_cash=100500., **fields)
    return research


def stock_features():
    rng = np.random.default_rng(484)
    rows = pd.DataFrame(dict(ts_code=[f"S{i:02}" for i in range(50)], industry=np.arange(50) % 10,
                             adv20=rng.uniform(2e7, 3e7, 50), beta120=rng.normal(size=50),
                             circ_mv=rng.uniform(1e5, 2e5, 50), vol120=rng.random(50), payout=.04,
                             source_ann_date=DAYS[0], listed_date=DAYS[0], industry_vintage="v1"))
    return pd.concat([rows.assign(formation_date=day, available_at=day, industry_known_at=day,
                                  score=rng.normal(size=50)) for day in DAYS], ignore_index=True)


def etf_inputs(prices):
    score = prices.pct_change().fillna(0.)
    return dict(calendar=prices.index, codes=list(prices), score=score, mom=prices, mom126=prices,
                eligible=prices.notna(), features={"score": score},
                family=pd.Series(prices.columns, index=prices.columns))


def cash_market(days, codes, *, stock_codes=()):
    shape = (len(days), len(codes))
    quotes = {k: np.full(shape, v) for k, v in
              dict(open=10., close=10., pre_close=10., adv20=1e8, volume=1e6, up_limit=11., down_limit=9.).items()}
    return book.CashMarket(days, list(codes), set(stock_codes), quotes, [], [], set(), {}, {},
                           opening_clock="pre_open_v2")


def rust_service_case(name):
    cargo = str(ROOT / "ops/backtest_service/cargo.cmd") if os.name == "nt" else "cargo"
    run = subprocess.run([cargo, "test", "--locked", "--offline", "--manifest-path",
                          "rust/backtest-service/Cargo.toml", "--bin", "qr-backtest", name, "--", "--nocapture"],
                         cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert run.returncode == 0, run.stderr + run.stdout
    assert "1 passed;" in run.stdout, run.stdout
    return run.stdout


def test_all_registered_lanes_expose_conformance_adapter(monkeypatch):
    assert {STOCK, FIRE, FSTA, ETF, TREND, DIVIDEND} <= adapters.REGISTRY.keys()
    for lane in adapters.REGISTRY:
        frame = pd.DataFrame({"ts_code": ["A", "B"]})
        research = prepared_research(lane, market=cash_market(DAYS, ["A", "B"]), calendar=DAYS,
                                     prices=frame, inputs={"calendar": DAYS, "codes": ["A", "B"]})
        adapter = adapters.conformance_adapter(lane, research)
        assert isinstance(adapter, ConformanceAdapter)
        assert all(callable(getattr(adapter, name)) for name in
                   ("form", "declared_sources", "instrument_ids", "calendar", "replay", "wealth_decomposition"))
        assert adapter.declared_sources() == research.sources
        assert adapter.instrument_ids() == ("A", "B") and adapter.calendar().equals(DAYS)
    monkeypatch.setitem(adapters.REGISTRY, "future_lane", adapters.StockResearch)
    with pytest.raises(EvidenceError, match="missing_conformance_adapter.*future_lane"):
        adapters.check_registry_conformance()


def test_u01_future_invariance_and_positive_control():
    days = DAYS[:5]
    t = days[2]
    prices = pd.DataFrame({"A": [10., 11., 12., 13., 14.]}, index=days)
    reports = pd.DataFrame(dict(ts_code=["A", "A"], valid_from=days[0], known_at=[days[0], days[3]],
                                vintage_id=["v1", "v2"], source_ref="filing", profit=[3., 7.]))
    view = dict(prices=prices, adjustment=prices * 0 + 1, reports=reports)
    def form(data):
        marked = data["prices"] * data["adjustment"]
        for day in marked.index:
            facts, _ = asof(data["reports"], day, key_cols=("ts_code", "vintage_id"))
            marked.at[day, "A"] += facts.sort_values("known_at").iloc[-1].profit
        return marked.div(100.)

    def perturb(data, date):
        data["prices"].at[date, "A"] *= 2
        data["adjustment"].at[date, "A"] *= .75
        data["reports"].loc[1, ["known_at", "profit"]] = [date, 19.]
        return data
    after = lambda data, day: perturb(data, days[days.get_loc(day) + 1])
    before = lambda data, day: perturb(data, days[days.get_loc(day) - 1])
    u1_future_perturbation_check(form, view, t, after, before)
    with pytest.raises(AssertionError):
        u1_future_perturbation_check(lambda data: form(data) + data["reports"].profit.iloc[-1], view, t, after, before)
    with pytest.raises(AssertionError, match="positive sensitivity"):
        u1_future_perturbation_check(lambda data: data["prices"] * 0, view, t, after, before)


@pytest.mark.parametrize("lane", [STOCK, FIRE, ETF, TREND, FSTA])
def test_u02_native_truncation_equivalence(lane):
    if lane in (ETF, TREND):
        raw = pd.DataFrame(np.random.default_rng(2).uniform(10, 20, (len(DAYS), 6)), index=DAYS, columns=list("ABCDEF"))
        adapter = adapters.conformance_adapter(lane, prepared_research(lane, inputs=etf_inputs(raw)))
        def form(prices):
            return adapter.form({"inputs": etf_inputs(prices)}, None)
        truncate = lambda data, day: data.loc[:day]
        samples = DAYS[[0, 20]]
    elif lane in (STOCK, FIRE):
        raw = stock_features()
        adapter = adapters.conformance_adapter(lane, prepared_research(lane, features=raw, end=DAYS[-1], is_fire=lane == FIRE))
        def form(rows):
            return adapter.form({"features": rows}, None)
        truncate = lambda data, day: data.loc[data.formation_date <= day]
        samples = DAYS[[0, 12]]
    else:
        raw = pd.DataFrame(dict(ts_code=["A", "B", "A"], end_date="20211231", ann_date="20220104",
                                f_ann_date=["20220104", "20220104", "20220119"], roe=3., assets_to_eqt=[2., 5., 8.]))
        base = pd.MultiIndex.from_product([DAYS[1:], ["A", "B"]], names=["formation_date", "ts_code"]).to_frame(index=False)
        base = base.assign(subindustry="broker", target_weight=.5)
        research = prepared_research(FSTA, frames={}, base=base, features={}, snapshot=None)
        adapter = adapters.conformance_adapter(FSTA, {"research": research, "key": "capital_cushion"})
        def form(view):
            financial, dates = view
            roster = base.loc[base.formation_date.isin(dates)]
            features = fsta.annual_features(financial, dates[1:], ["A", "B"], dates)
            features["subindustry"] = "broker"
            return adapter.form({"base": roster, "features": {"formation_features": features}}, None)
        raw = (raw, DAYS)
        def truncate(view, day):
            financial, dates = view
            return financial.loc[pd.to_datetime(financial.f_ann_date) <= day], dates[dates <= day]
        samples = DAYS[[5, 20]]
    u2_truncation_equivalence_check(form, raw, samples, truncate)
    if lane == FSTA:
        assert not research.frames
        assert form(raw)[0].query("ts_code == 'A'").target_weight.nunique() == 2


def test_u02_full_sample_zscore_fails():
    raw = pd.DataFrame({"A": np.arange(len(DAYS))}, index=DAYS)
    with pytest.raises(AssertionError):
        u2_truncation_equivalence_check(lambda p: (p - p.mean()) / p.std(), raw, DAYS[[4, 12]],
                                        lambda p, day: p.loc[:day])


def test_u03_backfilled_taxonomy_actual_announcement_and_ambiguity():
    old = pd.DataFrame(dict(ts_code=list("ABCD"), in_date="20070101", out_date=None, published_at="20070101",
                            vintage_id="SW-old", l1_name="采掘"))
    new = old.assign(published_at="20210730", vintage_id="SW2021", l1_name=["煤炭"]*2 + ["石油石化"]*2)
    sectors = sector_asof(pd.concat([old, new]), "20191231")
    rows = [dict(code=c, sector=sectors[c], price=10., profit=p, yield_ttm=.03, stable_yield=.02)
            for c, p in zip("ABCD", [40., 30., 20., 10.])]
    assert [r.code for r in monthly_profit_leaders(rows)] == ["A", "B"]
    with pytest.raises(EvidenceError, match="historical_taxonomy_unavailable"):
        sector_asof(new, "20191231")
    with pytest.raises(EvidenceError, match="ambiguous_asof_record"):
        sector_asof(pd.concat([old, new]), "20210801")
    facts = pd.DataFrame([dict(ts_code="A", end_date="20211231", ann_date="20220104", f_ann_date="20220107",
                               roe=7., assets_to_eqt=5.)])
    result = fsta.annual_features(facts, DAYS, ["A"], DAYS)
    assert result.formation_date.min() == result.available_at.min() == pd.Timestamp("2022-01-10")


def test_u04_survivorship_and_unknown_static_roster():
    roster = pd.DataFrame(dict(ts_code=list("ABC"), valid_from=[DAYS[0], DAYS[-1], DAYS[0]],
                               valid_to=[DAYS[-1], pd.NaT, pd.NaT], known_at=DAYS[0], score=[90., 100., 10.]))
    visible, _ = asof(roster, DAYS[2])
    assert visible.sort_values("score", ascending=False).ts_code.tolist() == ["A", "C"]
    assert "universe_coverage_unknown" in declared_universe_metadata("Base20", DAYS[-1])["tags"]


@pytest.mark.parametrize("opening,volume,close", [(9.60, 10000., 10.), (10.40, 0., np.nan), (9.60, np.nan, np.nan)])
def test_u05_opening_worlds_and_independent_audit(opening, volume, close):
    days = DAYS[:2]
    code = "600000.SH"
    market = cash_market(days, [code], stock_codes=[code])
    for field, value in dict(open=opening, volume=volume, close=close).items():
        market.arrays[field][1, 0] = value
    market.valuation_halts.add((days[1], code))
    native = prepared_research(STOCK, market=market, start=days[0], end=days[-1], is_fire=False)
    adapter = adapters.conformance_adapter(STOCK, native)
    targets = pd.DataFrame([dict(formation_date=days[0], ts_code=code, target_weight=.5)])
    ledger = adapter.replay((targets, {"receipt": targets}))
    order = ledger["orders"].iloc[0]
    assert order.requested_quantity == order.fill_quantity == 5000
    assert adapter.wealth_decomposition(ledger)["wealth_delta"] == pytest.approx(ledger["daily_equity"].nav_cny.iloc[-1]-100500.)
    falsified = int(50250. / opening / 100) * 100
    with pytest.raises(EvidenceError, match="pre_open_quantity"):
        cash_account.audit_pre_open_quantity(falsified, market.pre_open_quote(days[1], code),
                                            allocation=50250., held=0, day=days[1], code=code, stock=True)


def test_u05_rust_preopen_worlds_and_independent_audit():
    rust_service_case("u5_pre_open_parallel_world_and_auditor_rejects_open_sized_ledger")


def test_u06_blind_renaming_reports_exact_codes():
    prices = pd.DataFrame(np.arange(18).reshape(6, 3)+10., index=DAYS[:6], columns=["512400.SH", "159980.SZ", "X"])
    generic = lambda p: p.div(p.sum(axis=1), axis=0)
    def specific(p):
        weights = generic(p)
        for code in ["512400.SH", "159980.SZ"]:
            if code in p:
                weights[code] *= .5
        return weights
    rename = lambda p, mapping: p.rename(columns=mapping)
    assert not u6_ticker_rename_blind_test(generic, prices, rename)["hardcoded_identifier"]
    assert u6_ticker_rename_blind_test(specific, prices, rename) == {
        "hardcoded_identifier": True, "divergent_tickers": ["159980.SZ", "512400.SH"]}


@pytest.mark.parametrize("calendar_rule", [lambda d: d.month == 1, lambda d: d.year == 2025])
def test_u07_shifted_price_rules_and_calendar_dependency(calendar_rule):
    days = pd.bdate_range("2024-11-01", periods=110)
    prices = pd.DataFrame({"A": np.arange(len(days))+10.}, index=days)
    def momentum(p):
        return p.pct_change(5).fillna(0.)
    def timed(p):
        out = momentum(p)
        out.loc[calendar_rule(p.index)] *= .5
        return out
    shift = lambda p, days: p.shift(freq=pd.Timedelta(days=days))
    def probe(rule, **kwargs):
        return u7_calendar_shift_blind_test(rule, prices, shift, shift_days=150, **kwargs)
    assert not probe(momentum)["hardcoded_calendar"]
    assert probe(timed)["hardcoded_calendar"]
    assert probe(timed, declared_calendar_input=True)["calendar_divergence"]
    assert not probe(timed, declared_calendar_input=True)["hardcoded_calendar"]


def test_u06_and_u07_native_ts88_rule_accepts_shift_and_reports_named_universe():
    from quant_research_signals.trend_industrial_risk_allocation import trend_commodity_jump_cash_industrial_95
    from quant_research_signals.trend_listed_industries import SYMBOLS, INDUSTRY_GROUPS
    days = pd.bdate_range("2019-01-02", periods=430)
    prices = pd.DataFrame(10., index=days, columns=SYMBOLS)
    prices["159980.SZ"] *= np.exp(np.arange(len(days))*.004)
    prices["512400.SH"] *= np.exp(np.arange(len(days))*.006)
    view = dict(prices=prices, amount=prices*100, observed=prices.notna(), sessions=days[-3:],
                decision_dates=days[-3:-2], industry_groups=INDUSTRY_GROUPS)
    def rename(data, mapping):
        for key in ("prices", "amount", "observed"):
            data[key] = data[key].rename(columns=mapping)
        data["industry_groups"] = {k: tuple(mapping[c] for c in members) for k, members in data["industry_groups"].items()}
        return data
    def shift(data, n):
        delta = pd.Timedelta(days=n)
        for key in ("prices", "amount", "observed"):
            data[key].index += delta
        for key in ("sessions", "decision_dates"):
            data[key] += delta
        return data
    rule = trend_commodity_jump_cash_industrial_95
    assert rule(view).targets["candidate"]["512400.SH"].iloc[0] == 1.
    result = u6_ticker_rename_blind_test(rule, view, rename)
    assert result["hardcoded_identifier"] and result["status"] == "named_universe_rejected"
    assert result["divergent_tickers"] == []
    assert not u7_calendar_shift_blind_test(rule, view, shift)["hardcoded_calendar"]


def test_u08_etf_ex_date_and_fire_withdrawals():
    adapter = adapters.conformance_adapter(ETF, prepared_research(ETF))
    row = dict(prior_wealth=10000., ending_wealth=10000., quantity=1000., prior_price=10., price=9.,
               distribution_per_share=1., security_type="etf")
    result = adapter.wealth_decomposition([row])
    assert result["wealth_delta"] == 0 and result["underlying_dividend"] == "unknown"
    assert result["price_pnl"] == -1000. and result["etf_distribution"] == 1000.
    with pytest.raises(EvidenceError, match="wealth_identity"):
        adapter.wealth_decomposition([{**row, "ending_wealth": 11000.}])
    payment = {"2022-01-04": 100.}
    row = dict(trade_date="2022-01-04", prior_wealth=10000., ending_wealth=9900., price_pnl=0., withdrawals=100.)
    result = c9_cashflow_conservation([row], contract_schedule=payment, actual_withdrawals=payment)
    assert result["fire_schedule_checked"] and result["wealth"]["wealth_delta"] == -100.
    for wrong in ({"2022-01-05": 100.}, {"2022-01-04": 99.}):
        with pytest.raises(EvidenceError, match="fire_withdrawal_violation"):
            c9_cashflow_conservation([row], actual_withdrawals=wrong, contract_schedule=payment)


def test_u08_etf_adapter_reconciles_native_ex_date_and_payment_books(tmp_path):
    days = DAYS[:5]
    code = "510880.SH"
    price = pd.DataFrame({code: [10., 10., 10., 9., 9.]}, index=days)
    quotes = dict(open=price, close=price, pre_close=price, volume=price*1e5)
    event = dict(event_id="d1", ts_code=code, record_date=str(days[2].date()), ex_date=str(days[3].date()),
                 pay_date=str(days[4].date()), cash_per_share=1., status="confirmed", action_type="cash_dividend")
    for file, content in (("actions_cash_events", [event]), ("actions_share_actions", []), ("post_split_dividend_basis", {})):
        (tmp_path / (file+".json")).write_text(json.dumps(content))
    native = prepared_research(ETF, inputs=dict(calendar=days, quotes=quotes), snapshot=SimpleNamespace(root=tmp_path))
    adapter = adapters.conformance_adapter(ETF, native)
    targets = pd.DataFrame({code: [.1]}, index=days[:1])
    ledger = adapter.replay((targets, dict(receipt=targets, decisions=days[:1])))
    summary = adapter.wealth_decomposition(ledger)
    assert summary["price_pnl"] == -1000. and summary["etf_distribution"] == 1000.
    assert summary["wealth_delta"] == -summary["fees"]
    assert ledger["daily_equity"].nav_cny.iloc[-3:].nunique() == 1


def nomination_inputs():
    incumbent = dict(total_return=.2, max_drawdown=-.11189, sessions=1500)
    candidate = {**incumbent, "total_return": .21, "max_drawdown": incumbent["max_drawdown"]+.0001827}
    flags = {f"C{i}": "observed" for i in range(1, 11)}
    contract = dict(noise_margin=.0001, diagnostics_2020=dict(full_window=True, flags=flags), formation_authenticated=True)
    pair = dict(candidate=candidate, control=incumbent)
    return candidate, incumbent, contract, dict(cost_2x=pair, delay_1d=pair)


def test_u09_unrounded_drawdown_missing_stress_and_evaluator_override():
    candidate, incumbent, contract, stress = nomination_inputs()
    def check(metrics, cells, **kwargs):
        return u9_evaluator_integrity_check(metrics, incumbent, evaluator_contract=contract, stress_checks=cells, **kwargs)
    clean = check(candidate, stress)
    assert clean["qualified"] and clean["unrounded_drawdown_margin"] * 10000 == pytest.approx(1.827)
    worse = {**candidate, "max_drawdown": candidate["max_drawdown"]-.0002}
    assert round(worse["max_drawdown"], 3) == round(incumbent["max_drawdown"], 3)
    decision = check(worse, stress)
    assert decision["reasons"] == ["deeper_drawdown"] and not decision["qualified"]
    assert decision["unrounded_drawdown_margin"] * 10000 == pytest.approx(-.173)
    for name in stress:
        decision = check(candidate, {name: stress[name]})
        assert set(decision["stress_status"].values()) == {"passed", "unverified"} and not decision["qualified"]
    for field in ("cagr", "window", "rounding"):
        with pytest.raises(EvidenceError, match="candidate_evaluator_override_rejected") as error:
            check(candidate, stress, candidate_overrides={field: "changed"})
        assert error.value.layer == "evaluation"


def test_u10_future_values_do_not_change_cross_section():
    frame = stock_features().loc[lambda f: f.formation_date == DAYS[0]]
    future = frame.iloc[[0]].assign(ts_code="new", listed_date=DAYS[1], score=1e12)
    late = frame.iloc[[1]].assign(ts_code="changed", factor_known_at=DAYS[1], score=-1e12)
    frame = frame.assign(factor_known_at=DAYS[0])
    clean, clean_receipt = stocks.targets(frame, STOCK, "score")
    poisoned = pd.concat([frame, future.assign(factor_known_at=DAYS[0]), late], ignore_index=True)
    actual, actual_receipt = stocks.targets(poisoned, STOCK, "score")
    pd.testing.assert_frame_equal(clean, actual, check_exact=True)
    pd.testing.assert_frame_equal(clean_receipt, actual_receipt, check_exact=True)


@pytest.mark.parametrize("date,hour", [("2024-01-09", 5), ("2024-07-09", 4)])
def test_u11_foreign_close_first_visible_next_shanghai_day(date, hour):
    days = pd.date_range(date, periods=2)
    clock = DecisionClock("15:00")
    known = clock.external_known_at([date], source_timezone="America/New_York")[0]
    assert known == days[1].tz_localize("Asia/Shanghai") + pd.Timedelta(hours=hour)
    with pytest.raises(EvidenceError, match="publication_after_decision"):
        clock.assert_no_future_leak(clock.at(days)[0], known)
    aligned = etf.align_available(pd.DataFrame(dict(available_at=[date], fx=[1.2])), days, "fx",
                                  clock=clock, source_timezone="America/New_York")
    assert pd.isna(aligned.iloc[0]) and aligned.iloc[1] == 1.2


def test_u12_sparse_rule_avoids_two_crashes():
    returns = pd.Series(0., index=pd.bdate_range("2020-01-02", periods=80))
    returns.iloc[[3, 58]] = [-.12, -.025]
    result = c1_trigger_census(returns.clip(lower=0.), returns, triggers=returns < 0)
    assert result["trigger_count"] == 2 and result["sparse_trigger"] and result["leave_one_event_out_collapse"]


def test_u13_cash_scaled_parent_flagged_derisk_equivalent():
    parent = np.tile([.015, -.01, -.025, .01], 20)
    cash = .0001
    mix = .95 * parent + .05 * cash
    assert c8_equal_exposure_derisk(parent, mix, .95, 1., cash)["derisk_equivalent"]
    assert not c8_equal_exposure_derisk(parent, mix+.002, .95, 1., cash)["derisk_equivalent"]


def test_u14_mutated_and_manual_formation_rejected_by_shortlist():
    targets = pd.DataFrame([dict(formation_date="2022-01-04", ts_code="600000.SH", target_weight=.5)])
    account = dict(sessions=["2022-01-04"], targets=targets.to_dict("records"))
    check_stock_targets(account, targets, "candidate", dividend=False)
    account["targets"][0]["target_weight"] = np.nextafter(.5, 1.)
    with pytest.raises(AssertionError):
        check_stock_targets(account, targets, "candidate", dividend=False)

    # Consume the real Rust service's status for both a changed order digest
    # and a manual submission. A fabricated HTTP response would bypass the gate.
    output = rust_service_case("u14_manual_or_mutated_orders_marked_formation_unauthenticated")
    receipts = [json.loads(line.removeprefix("U14_RECEIPT=")) for line in output.splitlines()
                if line.startswith("U14_RECEIPT=")]
    assert len(receipts) == 2
    cand, base, contract, stress = nomination_inputs()
    for receipt in receipts:
        assert not receipt["formation_authenticated"]
        assert receipt["limitations"]["formation_unauthenticated"]["status"] == "confirmed"
        row = comparison(TREND, "manual", "changed", "base", dict(start="2020-01-02", end="2026-06-30"),
                         50000, dict(candidate=cand, control=base), "service", {"sha256": "a"*64},
                         evidence={**contract, "stress_checks": stress, **receipt})
        assert not row["qualified"] and row["reasons"] == ["formation_unauthenticated"]


def test_u15_same_window_loser_must_share_the_data_adjudication():
    correction = dict(adjudication_id="revision", affected_dates=["2022-01-04"], affected_instruments=["A"])
    both = dict(held_instruments={"2022-01-04": ["A"]})
    books = [dict(**both, role="winner", rerun_after_adjudication=True), dict(**both, role="loser")]
    with pytest.raises(EvidenceError, match="asymmetric_data_adjudication") as error:
        c10_data_adjudication_symmetry([correction], books)
    assert error.value.context["role"] == "loser"
    books[1]["restricted_disclosure"] = True
    assert c10_data_adjudication_symmetry([correction], books)["affected_role_checks"] == 2


def test_u16_correlated_aliases_collapse_promoted_control_counts():
    weights = pd.DataFrame({"A": [.9, .3, .7, .1], "B": [.1, .7, .3, .9]}, index=DAYS[:4])
    near = weights * .99
    result = deduplicate_behaviors({"candidate": weights, "renamed": near, "control_winner": near},
                                   promoted_controls=["control_winner"])
    assert result["effective_n"] == 2
    assert result["clusters"] == {"candidate": ["candidate", "renamed"], "control_winner": ["control_winner"]}


def test_u17_snapshot_uses_only_prior_signed_lane_results():
    cutoff = pd.Timestamp("2026-12-07T10:00:00+08:00")
    earlier = cutoff - pd.Timedelta(nanoseconds=1)
    rows = [dict(run_id=name, lane=lane, published_at=ts, signed=signed) for name, lane, ts, signed in
            [("after", TREND, cutoff+pd.Timedelta(seconds=1), True), ("at", TREND, cutoff, True),
             ("other", ETF, earlier, True), ("draft", TREND, earlier, False), ("prior", TREND, earlier, True)]]
    assert [r["run_id"] for r in prior_results_visible(rows, lane=TREND, freeze_ts=cutoff)] == ["prior"]


def test_u17_store_query_uses_first_completion_even_after_later_readback():
    # Execute the production job/event query against a local fixture. SQLite's
    # scalar JSON extraction already returns unquoted strings.
    class Cursor(sqlite3.Cursor):
        def execute(self, query, args):
            return super().execute(query.replace("%s", "?"), args)

    with closing(sqlite3.connect(":memory:")) as db:
        db.create_function("JSON_UNQUOTE", 1, lambda text: text)
        db.execute("CREATE TABLE backtest_job(environment, run_id, sha256, state, body)")
        db.execute("CREATE TABLE backtest_job_event(environment, run_id, body)")
        for run_id, lane, state in (("issued", TREND, "succeeded"), ("future", TREND, "succeeded"),
                                    ("pending", TREND, "running"), ("other", ETF, "succeeded")):
            manifest = dict(lane=lane, artifact_ref={"sha256": "a"*64})
            db.execute("INSERT INTO backtest_job VALUES(?, ?, ?, ?, ?)",
                       ("fixture", run_id, "b"*64, state, json.dumps(dict(attestation=dict(manifest=manifest)))))
            for day in ([2, 8] if run_id == "issued" else [7]):
                event = json.dumps(dict(state=state, updated_at=f"2026-12-{day:02}T10:00:00Z"))
                db.execute("INSERT INTO backtest_job_event VALUES(?, ?, ?)", ("fixture", run_id, event))
        connection = SimpleNamespace(cursor=lambda: closing(db.cursor(factory=Cursor)))
        store = SimpleNamespace(prefix="", connection=lambda: nullcontext(connection))
        rows = prior_results_visible(store, lane=TREND, freeze_ts="2026-12-07T10:00:00Z")
    assert [(r["run_id"], r["published_at"], r["artifact_sha256"]) for r in rows] == [
        ("issued", "2026-12-02T10:00:00+00:00", "a"*64)]
