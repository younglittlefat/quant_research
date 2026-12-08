from concurrent.futures import ThreadPoolExecutor
import json

import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

from ops.live_shortlist import comparison
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import EvidenceError
from quant_research.core.live_selection import nomination_evidence
from quant_research.core.lookahead_diagnostics import (
    c1_trigger_census, c2_concentration, c3_margin_and_stress, c4_placebo_comparison,
    c5_multiple_testing, c6_patch_depth, c7_prospective_shrinkage, c8_equal_exposure_derisk,
    c9_cashflow_conservation, c10_data_adjudication_symmetry, deduplicate_behaviors,
    evaluate_diagnostics_2020,
)
from quant_research.core.precommitment import evaluate_prospective_cohort, record_precommitment
from quant_research_backtest_service.stress_reference import Reference
from quant_research_backtest_service.worker import _checked_audit


def test_c1_two_crashes_and_diffuse_state_changes():
    days = pd.bdate_range("2020-01-02", periods=60)
    base = pd.Series(0., index=days)
    base.iloc[[2, 48]] = [-.18, -.04]
    result = c1_trigger_census(0*base, base, triggers=base.lt(0))
    assert result["trigger_count"] == 2 and result["active_fraction"] == 2/60
    assert result["sparse_trigger"] and result["leave_one_event_out_collapse"]
    assert result["events"][0]["leave_one_out_excess"] == pytest.approx(.82*.04)
    assert sum(event["excess_contribution"] for event in result["events"]) == pytest.approx(result["cumulative_excess"])
    weights = pd.DataFrame({"A": np.tile([1., .75, 0.], 20)}, index=days)
    diffuse = c1_trigger_census(base*0+.0001, base*0, candidate_weights=weights, baseline_weights=0*weights,
                                parameter_jitter={"plus_10pct": .003})
    assert diffuse["trigger_count"] == 40
    assert diffuse["jitter_min_excess"] == .003
    assert not diffuse["leave_one_event_out_collapse"] and not diffuse["sparse_trigger"]


def test_c2_positive_net_asset_year_and_sector_shares():
    result = c2_concentration(dict(A=47.3, B=30, C=22.7, D=-10), {2020: 30, 2021: 40, 2022: 20})
    assert result["top_asset_share"] == pytest.approx(.473) and result["high_concentration"]
    assert result["hhi"] == pytest.approx(.473**2 + .3**2 + .227**2)
    rows = pd.DataFrame([(f"{year}-05-01", name, 5., "s") for year in range(2020, 2024) for name in "ABCD"],
                        columns=["trade_date", "ts_code", "pnl_contribution_cny", "sector"])
    result = c2_concentration(pnl_table=rows)
    assert result["top_asset_share"] == result["top_year_share"] == .25 and not result["high_concentration"]
    assert result["top_sector_share"] == 1.


def test_c3_paired_bootstrap_unrounded_margin_stress_and_reproducibility():
    rng = np.random.default_rng(44)
    base = rng.normal(0, .01, 420)
    cand = base + rng.normal(0, .001, 420)
    factor = ((np.prod(1+base)+.000183)/np.prod(1+cand))**(1/len(base))
    cand = (1+cand)*factor-1
    scenarios = dict(cost_2x=dict(candidate=metrics(base-.001), control=metrics(base)),
                     delay_1d=dict(candidate=metrics(base), control=metrics(base)))
    thin = c3_margin_and_stress(cand, base, **scenarios)
    assert thin == c3_margin_and_stress(cand, base, **scenarios)
    assert thin["unrounded_return_margin"] == pytest.approx(.000183)
    assert thin["within_noise_margin"] and thin["bootstrap_se"] > .000183
    assert thin["stress_status"] == {"cost_2x": "inverted", "delay_1d": "passed"}
    wide = c3_margin_and_stress(cand+.001, base)
    assert not wide["within_noise_margin"] and wide["margin_to_se_ratio"] > 1
    assert set(wide["stress_status"].values()) == {"unverified"}
    with pytest.raises(ValueError, match="calendars"):
        c3_margin_and_stress(pd.Series(cand), pd.Series(base, index=np.arange(len(base))+1))


def test_c4_placebo_matches_and_independent_target_gate():
    cand = dict(total_return=.2, max_drawdown=-.12)
    weak = {**cand, "total_return": .1}
    assert c4_placebo_comparison(cand, {"swap": weak})["status"] == "observed"
    result = c4_placebo_comparison(cand, {"ticker": cand, "symmetric": {**weak, "passed_target_gate": True}})
    assert result["placebo_beat_or_matched"] and result["matched_controls"] == ["symmetric", "ticker"]
    assert c4_placebo_comparison(cand, {})["status"] == "unverified"


def test_u16_session_and_asset_alignment_promoted_controls_and_constant_weights():
    a = pd.DataFrame({"A": [0, .2, 1, .7], "B": [1, .8, 0, .3]})
    b = a[["B", "A"]].copy()
    b.iloc[0, 0] -= .03
    result = deduplicate_behaviors({"control_x": a, "A": a, "Z": b.iloc[::-1]}, promoted_controls=["control_x"])
    assert result["clusters"] == {"A": ["A", "Z"], "control_x": ["control_x"]}
    assert result["effective_n"] == 2
    assert deduplicate_behaviors({"a": a*0, "b": a*0, "c": a*0+1})["effective_n"] == 2
    with pytest.raises(ValueError, match="calendars"):
        deduplicate_behaviors({"a": a, "b": b.iloc[:2]})


def test_c5_non_gaussian_dsr_cscv_and_joint_spa():
    rng = np.random.default_rng(87)
    x = rng.exponential(.01, 320)-.0095
    frame = pd.DataFrame({"target": x, "peer": rng.normal(-.001, .01, len(x))})
    low = c5_multiple_testing(frame, "target", effective_n=1)
    high = c5_multiple_testing(frame, "target", effective_n=300)
    sr = x.mean()/x.std(ddof=1)
    z = (x-x.mean())/x.std()
    var = 1 - sr*np.mean(z**3) + .25*sr**2*(np.mean(z**4)-1)
    assert low["dsr"] == pytest.approx(norm.cdf(sr*np.sqrt((len(x)-1)/var)))
    assert low["dsr"]-high["dsr"] > .45 and high["n_is_lower_bound"]
    assert low["pbo"] == high["pbo"] and high["cscv_folds"] == 70
    assert 0 < high["spa_pvalue"] <= 1
    # With symmetric train/test reversals, the in-sample winner always loses out of sample.
    block = np.repeat(np.array([1, 2, 4, 8, -1, -2, -4, -8]), 40)*.001
    jitter = np.tile([-.001, .001], len(x)//2)
    unstable = pd.DataFrame({"a": jitter+block, "b": jitter-block})
    stable = pd.DataFrame({"a": jitter+.002, "b": jitter-.002})
    assert c5_multiple_testing(unstable, "a")["pbo"] > .9
    assert c5_multiple_testing(unstable.assign(c=jitter+.05), "c")["pbo"] == 0
    result = c5_multiple_testing(stable, "a")
    assert result["pbo"] == 0 and result["spa_pvalue"] < .01


def test_c6_verified_ancestor_resets_local_clauses_only():
    local = {"affected_instruments": ["T"]}
    wide = {"affected_instruments": list("ABC"), "formation_fraction": .5}
    lineage = [local, {"prospectively_verified": True}, {"clauses": [local, wide]}]
    assert c6_patch_depth(lineage)["status"] == "observed"
    chain = lineage + [local, {"formation_fraction": .1}, local]
    assert c6_patch_depth(chain) == {"status": "flagged", "high_patch_depth": True, "patch_depth": 4}


def test_c7_median_and_empty_state():
    assert c7_prospective_shrinkage([])["status"] == "unobserved"
    rows = [dict(backtest_excess_return=b, prospective_excess_return=p)
            for b, p in [(1., .6), (.5, -.2), (2., .6), (0., .4), (1., None)]]
    assert c7_prospective_shrinkage(rows) == dict(status="observed", paired_count=3, shrinkage_ratio=.3)


def test_c8_static_095_cash_mix_and_incremental_alpha():
    parent = np.tile([.02, -.01, .01, -.025], 40)
    cash = np.full(len(parent), .0001)
    mix = .95*parent+.05*cash
    result = c8_equal_exposure_derisk(parent, mix, .76, .8, cash)
    assert result["derisk_equivalent"]
    assert result["mix_total_return"] == pytest.approx(metrics(mix)["total_return"])
    assert result["mix_sharpe"] == pytest.approx(metrics(mix)["sharpe"])
    assert not c8_equal_exposure_derisk(parent, mix+.002, .76, .8, cash)["derisk_equivalent"]
    assert c8_equal_exposure_derisk(parent, parent*0, 0., 1.)["derisk_equivalent"]


def test_c9_schedule_exact_dates_amounts_and_ledger():
    row = dict(prior_wealth=101., ending_wealth=92., price_pnl=1., withdrawals=10., trade_date="2020-02-03")
    due = {"2020-02-03": 10.}
    assert c9_cashflow_conservation([row], actual_withdrawals=due, contract_schedule=due)["fire_schedule_checked"]
    with pytest.raises(EvidenceError, match="wealth_identity"):
        c9_cashflow_conservation([{**row, "ending_wealth": 99}])
    for actual in ({"2020-02-02": 10.}, {"2020-02-04": 10.}, {"2020-02-03": 11.}, {}):
        with pytest.raises(EvidenceError, match="fire_withdrawal_violation"):
            c9_cashflow_conservation([row], actual_withdrawals=actual, contract_schedule=due)
    with pytest.raises(EvidenceError, match="fire_withdrawal_violation"):
        c9_cashflow_conservation([{**row, "trade_date": "2020-02-02"}], actual_withdrawals=due, contract_schedule=due)


def test_c10_u15_symmetry_bind_role_date_and_correction_id():
    record = dict(adjudication_id="x", affected_dates=["2020-05-01"], affected_instruments=["A"])
    held = {"2020-05-01": ["A"]}
    books = [dict(role="winner", held_instruments=held, rerun_after_adjudication=True),
             dict(role="base", held_instruments=held, restricted_disclosure=True),
             dict(role="loser", held_instruments=held, rerun_after_adjudication={"other": True}),
             dict(role="control", held_instruments={"2020-04-30": ["A"]})]
    with pytest.raises(EvidenceError, match="asymmetric_data_adjudication") as error:
        c10_data_adjudication_symmetry([record], books)
    assert error.value.layer == "source" and error.value.context["role"] == "loser"
    plan = dict(accounts=[dict(role=b["role"], cohort="continuous", scenario="normal") for b in books])
    audit = dict(audit_version="u15", accounts=[dict(**a, computation_id="f"*64, evidence=["daily.parquet"])
                                               for a in plan["accounts"]],
                 evaluation=dict(data_adjudications=[record], role_books=books))
    with pytest.raises(EvidenceError, match="asymmetric_data_adjudication"):
        _checked_audit(plan, audit)
    books[2]["rerun_after_adjudication"]["x"] = True
    assert c10_data_adjudication_symmetry([record], books)["affected_role_checks"] == 3
    _checked_audit(plan, audit)
    audit["evaluation"]["role_books"] = [b for b in books if b["role"] != "loser"]
    with pytest.raises(EvidenceError, match="missing_roles.*loser"):
        _checked_audit(plan, audit)


def test_precommitment_concurrency_public_count_holm_and_clock(tmp_path):
    path = tmp_path/"ledger.json"
    def commit(i, **extra):
        data = dict(lane="trend", candidate_id=str(i), definition_sha256=f"{i:064x}", git_commit="f"*40,
                    committed_at="2026-12-01T15:59:59Z", first_prospective_session="2026-12-02")
        return record_precommitment(path, **{**data, **extra})
    with pytest.raises(ValueError, match="strictly precede"):
        commit(1, committed_at="2026-12-01T16:00:00Z")
    with ThreadPoolExecutor(6) as pool:
        repeated = list(pool.map(commit, [0]*12))
    assert repeated == [repeated[0]]*12
    for i in range(1, 50):
        commit(i)
    rows = json.loads(path.read_bytes())
    assert len(rows) == rows[-1]["total_prospective_commitments"] == 50
    assert commit(0) == rows[0]
    summary = evaluate_prospective_cohort(rows, {"2": dict(backtest_excess_return=.2,
                                                          prospective_excess_return=.05, p_value=.01)})
    assert summary["observed_count"] == 1 and summary["c7"]["shrinkage_ratio"] == .25
    assert summary["candidates"][2]["adjusted_pvalue"] == .5
    assert summary["total_prospective_commitments"] == 50
    sessions = pd.bdate_range("2026-12-02", periods=80)
    base = pd.Series(np.tile([-.01, .01], 40), index=sessions)
    tracks = {"0": dict(candidate_returns=base+.001, benchmark_returns=base, backtest_excess_return=.2)}
    live = evaluate_prospective_cohort(path, tracks, lane="trend")
    assert live["total_prospective_commitments"] == 50 and live["candidates"][0]["adjusted_pvalue"] < .05
    assert live["c7"]["shrinkage_ratio"] == pytest.approx((metrics(base+.001)["total_return"]-metrics(base)["total_return"])/.2)
    early = base.shift(-1, freq="B")
    with pytest.raises(ValueError, match="before the prospective window"):
        evaluate_prospective_cohort(path, {"0": dict(candidate_returns=early, benchmark_returns=early)})


def test_stress_and_shortlist_pair_binding_window_badges_and_full_nomination(tmp_path):
    dates = pd.bdate_range("2020-01-02", "2026-01-05")
    base = pd.Series(np.random.default_rng(4).normal(0, .002, len(dates)), index=dates)
    cand = base+.0004
    window = dict(start="2020-01-02", end="2026-01-05")
    scenarios = dict(candidate=metrics(cand), control=metrics(base))
    stress = dict(cost_2x=scenarios, delay_1d=scenarios)
    inputs = dict(C1=dict(candidate_returns=cand, baseline_returns=base, triggers=base*0+1),
                  C2=dict(instrument_pnl={"X": 1}, year_pnl={2022: 1}),
                  C3=dict(candidate_returns=cand, incumbent_returns=base, **stress),
                  C4=dict(candidate=metrics(cand), controls={"symmetric": metrics(base)}),
                  C5=dict(daily_returns_matrix=pd.DataFrame({"a": cand, "b": base}), target_key="a"),
                  C6=dict(lineage=[{"affected_instruments": ["X"]}]), C7=dict(records=[]),
                  C8=dict(parent_returns=base, candidate_returns=cand, avg_exp_cand=1, avg_exp_parent=1),
                  C9=dict(rows=[dict(prior_wealth=10, ending_wealth=11, price_pnl=1)]),
                  C10=dict(adjudications=[], role_books=[]))
    full = evaluate_diagnostics_2020(inputs, **window, sessions=len(dates))
    assert full["full_window"] and len(full["flags"]) == 10
    args = ("trend", "t", "c", "p", window, 100., scenarios, "service", {"sha256": "ref"})
    row = comparison(*args, evidence=dict(diagnostics_2020=full, formation_authenticated=True))
    badges = row["diagnostic_badges"]
    assert row["qualified"] and badges["margin_se_ratio"] > 1
    assert badges["patch_depth"] == 1 and badges["top_asset_share"] == 1
    assert badges["derisk_equivalent"] is False and set(badges["stress_status"].values()) == {"passed"}
    for role, series in [("candidate", cand), ("control", base)]:
        scenarios[role] = {**scenarios[role], "daily_returns": series, "average_gross_risk_exposure": 1}
    partial = comparison(*args, evidence={"parent_strategy": "p"})
    assert not partial["qualified"] and partial["diagnostic_badges"]["margin_se_ratio"] > 1
    assert partial["diagnostic_badges"]["derisk_equivalent"] is False
    with pytest.raises(ValueError, match="window"):
        evaluate_diagnostics_2020(inputs, **{**window, "start": "2021-01-04"}, sessions=len(dates))
    rows = [dict(role=r, cohort="continuous", scenario="normal") for r in ("candidate", "base:candidate")]
    ref = Reference(rows)
    for row, returns in zip(rows, (cand, base)):
        ref.record((row["role"], "continuous", "normal"), pd.DataFrame(dict(trade_date=dates, daily_return=returns)))
    signed = dict(stress_reference=ref.report(tmp_path, {"evaluation": {}, "accounts": rows}))
    pair = nomination_evidence(signed, candidate_role="candidate", control_role="base:candidate")
    assert pair["diagnostics_2020"]["flags"]["C3"]["bootstrap_se"] == full["flags"]["C3"]["bootstrap_se"]
    assert not nomination_evidence(signed, candidate_role="other", control_role="base:candidate")
    json.dumps(full, allow_nan=False)

def test_round_review_flags_and_qualifies_same_calendar_accounts():
    from quant_research.core.lookahead_diagnostics import run_round_lookahead_diagnostics
    rng = np.random.default_rng(17)
    days = pd.bdate_range("2020-01-02", periods=180)
    base = pd.Series(rng.normal(0, .004, len(days)), index=days)
    candidate = base*.8 + .001
    values = dict(clean=candidate, noise=base, inverted=candidate, concentrated=candidate)
    controls = dict(cost_2x=dict(candidate=metrics(candidate), control=metrics(base)),
                    delay_1d=dict(candidate=metrics(candidate), control=metrics(base)))
    inputs = dict(C1=dict(triggers=base.lt(0)), C2=dict(instrument_pnl=dict.fromkeys("ABCD", 1),
                  year_pnl=dict.fromkeys(range(2020, 2024), 1)), C4=dict(controls={"cash": metrics(base)}),
                  C6=dict(lineage=[]), C7=dict(records=[]),
                  C8=dict(parent_returns=base, avg_exp_cand=.8, avg_exp_parent=1),
                  C9=dict(rows=[dict(trade_date=date, prior_wealth=100, ending_wealth=100, price_pnl=0) for date in days]),
                  C10=dict(adjudications=[], role_books=[]))
    records = {name: dict(inputs=inputs, formation_authenticated=True, hard_lookahead_contaminated=False,
                          stress_checks=controls) for name in values}
    records["concentrated"]["inputs"] = {**inputs, "C2": dict(instrument_pnl={"A": 20}, year_pnl={2020: 20})}
    records["inverted"]["stress_checks"] = {**controls, "delay_1d": dict(candidate=metrics(base), control=metrics(candidate))}
    # Include a nonconstant independent excess series for the noise candidate.
    values["noise"] = base - .0001 + rng.normal(0, .00001, len(base))
    results = run_round_lookahead_diagnostics(values, base, evidence_by_candidate=records,
        trial_returns=pd.DataFrame(values), start="2020-01-02", end=str(days[-1].date()), sessions=len(days))
    assert results["clean"]["decision"]["qualified"]
    assert "within_noise_margin" in results["noise"]["decision"]["reasons"]
    assert "delay_1d_inverted" in results["inverted"]["decision"]["reasons"]
    assert results["concentrated"]["diagnostics_2020"]["flags"]["C2"]["high_concentration"]
    records["clean"]["inputs"] = {**inputs, "C9": dict(rows=inputs["C9"]["rows"][:1])}
    flagged = run_round_lookahead_diagnostics({"clean": candidate}, base,
        evidence_by_candidate={"clean": records["clean"]}, start="2020-01-02",
        end=str(days[-1].date()), sessions=len(days))["clean"]
    assert not flagged["decision"]["qualified"] and flagged["diagnostics_2020"]["flags"]["C9"]["status"] == "unverified"

def test_columnar_wealth_uses_exact_sums_and_preserves_row_failure_details():
    from quant_research.core.wealth import decompose_wealth_identity
    rows = [dict(prior_wealth=20., ending_wealth=21., price_pnl=1e16,
                 direct_stock_dividend=1., fees=1e16),
            dict(prior_wealth=21., ending_wealth=25., price_pnl=3.,
                 direct_stock_dividend=2., fees=1.)]
    assert decompose_wealth_identity(pd.DataFrame(rows)) == decompose_wealth_identity(rows)
    for field, value in (("fees", -1.), ("prior_wealth", 22.), ("price_pnl", np.nan)):
        invalid = [rows[0], {**rows[1], field: value}]
        with pytest.raises(EvidenceError) as scalar:
            decompose_wealth_identity(invalid)
        with pytest.raises(EvidenceError) as columnar:
            decompose_wealth_identity(pd.DataFrame(invalid))
        assert str(columnar.value) == str(scalar.value)
