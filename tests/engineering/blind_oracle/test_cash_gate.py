"""R106: opt-in construction, privacy and default Rust liquidation counterexamples."""
import json
import os
import sqlite3

import numpy as np
import pytest

from quant_research_blind_oracle import Ledger, Registry, OracleError
from quant_research_blind_oracle.schema import ConstructionMenu, SubmissionSpec, VaultSpec
from quant_research_blind_oracle.ledger import identity
from quant_research_blind_oracle.feedback import feedback, threshold_report, IC, LEAK, public_report
from quant_research_blind_oracle.evaluator import RustEvaluator, observations, verified_table
from ops.blind_oracle.cli import make_oracle
from ops.blind_oracle.mcp_server import submit_wave
from test_cross_lane_adapters import fixture_lane, TrendMainboard, TrendETF, AERETF, CONSTRUCTION
from test_sandbox_and_budget import observations as fixture_observations


def service_probe(label, targets, vault=None):
    # A readback map resumes assertions after a test/report failure without new accounts.
    from ops.backtest_service.service_client import ServiceClient
    readback = json.loads(os.getenv("BLIND_CASH_READBACK", "{}"))
    if label in readback:
        with ServiceClient() as client:
            state = client.status(readback[label])
            receipt = client.verify(state["run_id"], state["trial_id"], state["definition_sha256"], tables=True)
    else:
        receipt = RustEvaluator().run("r106-cash-engineering-"+label, targets, vault=vault)
    print("CASH_PROBE", label, json.dumps({k: receipt[k] for k in
          ("run_id", "trial_id", "artifact", "build_sha256", "verified_accounts")}, default=str))
    return receipt


def target(lane, entities=None, scores=None, construction=None):
    vault = VaultSpec("V1", "contaminated_retest")
    entities = entities or lane.symbols(vault)
    raw = lane.features("cash-engineering", vault, entities, b"r106" * 8)
    if scores is None:
        scores = raw["return_rank"]
    return lane.target_weights("cash-engineering", vault, entities, scores,
                               construction or dict(CONSTRUCTION, cash_gate="positive_score"),
                               base_policy="broad_liquid_20")


def test_gate_filter_ties_seat_cash_and_half_isolation():
    lane = fixture_lane(TrendETF)
    entities = lane.symbols(None)[:6]
    t = target(lane, entities)
    scores = np.broadcast_to([2., 1., 0., -1., -999., np.nan], t.scores.shape).copy()
    construction = dict(CONSTRUCTION, volatility_target=1., cash_gate="positive_score")
    t = target(lane, entities, scores, construction)
    assert any(t.grid.values())
    assert all(set(w) <= set(entities[:2]) and sum(w.values()) <= 2/5 for w in t.grid.values())
    assert all(sum(w.values()) <= 2/6 for w in t.neighbor.values())
    for n in (4, 5, 6):
        for score in (-999., -1., 0.):
            cash = target(lane, entities[:n], np.full((len(t.returns), n), score), construction)
            assert cash.grid and not any(cash.grid.values()) and not any(cash.neighbor.values())
    tied = target(lane, entities, np.ones(t.scores.shape), construction)
    for day, weights in tied.grid.items():
        i = tied.returns.index.get_loc(day)
        valid = tied.features["can_buy"][i] & lane._session.last[1].iloc[i].gt(0).to_numpy()
        if valid.sum() > 5:
            assert weights == {}  # tie crosses k=5; never select by real code
        else:
            assert set(weights) <= set(np.asarray(entities)[valid])
    half = entities[:3]
    a = target(lane, half, scores[:, :3], construction)
    b = target(lane, entities, scores, construction)
    c = target(lane, half, scores[:, :3], construction)
    assert a.grid == c.grid and all(set(w) <= set(half) for w in a.grid.values())
    assert a.returns.shape[1] == 3 and b.returns.shape[1] == 6


@pytest.mark.parametrize("cls", [TrendMainboard, TrendETF, AERETF])
def test_off_identity_targets_base_and_top_one(cls):
    lane = fixture_lane(cls)
    old = target(lane, construction=CONSTRUCTION)
    off = target(lane, construction=dict(CONSTRUCTION, cash_gate="off"))
    assert (old.grid, old.base, old.neighbor, old.construction) == (off.grid, off.base, off.neighbor, off.construction)
    args = dict(signal_code="def f(X): return X['return_rank']", hypothesis="test", regime_prediction="dispersion:high>low")
    assert identity(SubmissionSpec(construction=CONSTRUCTION, **args).record()) == identity(
        SubmissionSpec(construction=dict(CONSTRUCTION, cash_gate="off"), **args).record())
    one = dict(CONSTRUCTION, top_k=1, weight_cap=1., volatility_target=1., cash_gate="positive_score")
    ConstructionMenu(**{k: [v] for k, v in one.items()}).validate(one)
    t = target(lane, construction=one)
    assert t.base == old.base and max(map(len, t.grid.values())) == 1
    assert any(sum(w.values()) > .2 for w in t.grid.values())


def test_version_admission_and_v2_off_duplicate():
    lane = fixture_lane(AERETF)
    def evaluate(cid, vault, t):
        if vault.name == "V2":
            return dict(net=np.arange(len(t.returns))*.00001, receipt="private")
        data = fixture_observations()
        for k, v in data.items():
            if isinstance(v, np.ndarray):
                data[k] = np.resize(v, (len(t.returns), *v.shape[1:]))
        return dict(data, asset_returns=t.returns, private_exposure={"dates": ["2025-01-02"], "actual_gross": [0.]})
    oracle = make_oracle(ledger=Ledger(sqlite3.connect(":memory:")), adapters=Registry({lane.name: lane}),
                         evaluator=evaluate, master_key=b"c"*32)
    cfg = lane.config(budgets=dict(V1=2, V2=2), finalist_limit=1, threshold=0., noise_scale=.1, c5_baseline=7)
    oracle.init_campaign("old", **cfg)
    assert "cash_gate" not in oracle.ledger.state("old")["config"]["menu"]
    assert "construction_version" not in oracle.ledger.state("old")["config"]
    cfg["menu"]["cash_gate"] = ["off", "positive_score"]
    with pytest.raises(OracleError, match="INVALID_CONSTRUCTION"):
        oracle.init_campaign("new", **cfg)
    cfg.update(construction_version="cash_gate_v1", base_policy="broad_liquid_20")
    oracle.init_campaign("new", **cfg)
    correlation_cfg = lane.config(budgets=dict(V1=1, V2=1), finalist_limit=1, threshold=0.,
                                  noise_scale=.1, c5_baseline=7, base_policy="broad_liquid_20")
    correlation_cfg["menu"]["correlation_limit"] = ("off", 0.50, 0.60, 0.70, 0.80, 0.90)
    with pytest.raises(OracleError, match="INVALID_CONSTRUCTION"):
        oracle.init_campaign("correlation-unversioned", **correlation_cfg)
    correlation_cfg["construction_version"] = "correlation_v1"
    oracle.init_campaign("correlation", **correlation_cfg)
    correlation_construction = dict(CONSTRUCTION, correlation_limit=0.70)
    ConstructionMenu(**{k: (v,) for k, v in correlation_construction.items()}).validate(
        correlation_construction)
    args = dict(signal_code="def f(X): return fillna(X['return_rank'], 0)", construction=CONSTRUCTION,
                hypothesis="test", regime_prediction="dispersion:high>low")
    results = submit_wave(oracle, "new", [args, dict(args, construction=dict(CONSTRUCTION, cash_gate="off"))], "V2")
    assert results["results"][1] == dict(index=1, error="DUPLICATE_IN_WAVE")
    assert oracle.budget_status("new")["remaining"]["V2"] == 1
    trial = oracle.submit("new", **dict(args, construction=dict(CONSTRUCTION, cash_gate="positive_score")))
    private = oracle.ledger.get("new", trial["trial_id"])
    assert private["private_exposure"]["dates"] == ["2025-01-02"]
    report = oracle.get_feedback("new", trial["trial_id"])
    assert set(report) == {"metrics", "prediction_hit"} and "private_exposure" not in json.dumps(report)
    for bad in (True, 1, "positive", "score>0"):
        with pytest.raises(OracleError):
            ConstructionMenu(cash_gate=[bad])
    with pytest.raises(OracleError):
        ConstructionMenu(cash_gate=["positive_score"], mode=["long_short"])
    oracle.ledger.store.close()


def test_cash_feedback_is_versioned_bounded_and_private():
    data = fixture_observations()
    n = len(data["net"])
    for k in ("net", "gross", "double_cost", "delayed", "base"):
        data[k] = np.zeros(n)
    data["holding_age"] = np.full((n, 1), np.nan)
    for k in (*IC, "monotonicity"):
        data[k] = np.full(n, np.nan)
    data["private_exposure"] = {"dates": ["2025-01-02"], "actual_gross": [0.], "source": "600000.SH"}
    with pytest.raises(OracleError, match="INSUFFICIENT_DIAGNOSTIC"):
        feedback(data, "dispersion:high>low", 1)
    report = feedback(data, "dispersion:high>low", 1, cash_gate=True)
    for k in (*IC, "monotonicity"):
        assert report.public()["metrics"][k] == [0., 0., 0.]
    assert report.public()["metrics"]["holding_p50"] == [1., 1., 1.]
    assert not LEAK.search(report.serialized) and "private_exposure" not in report.serialized
    with pytest.raises(OracleError, match="FEEDBACK_LEAK"):
        public_report(dict(report.public(), private_exposure=data["private_exposure"]))
    rng = np.random.default_rng(1)
    assert threshold_report(np.zeros(n), -100., .1, rng, cash_gate=True).public() == {"threshold": "fail"}
    with pytest.raises(OracleError, match="UNDEFINED_SHARPE"):
        threshold_report(np.zeros(n), 0., .1, rng)
    for invalid in (np.full(n, .01), np.full(n, np.nan)):
        with pytest.raises(OracleError):
            threshold_report(invalid, 0., .1, rng, cash_gate=True)
    data["rank_ic_1"][0] = np.inf
    with pytest.raises(OracleError, match="INVALID_DIAGNOSTIC"):
        feedback(data, "dispersion:high>low", 1, cash_gate=True)


@pytest.mark.skipif(not os.getenv("BT_ARCHIVE_ROOT"), reason="live NAS archive not configured")
@pytest.mark.parametrize("cls", [TrendMainboard, TrendETF, AERETF])
def test_real_cash_gate_liquidation(cls):
    # Fixed execution probe: one eligible asset, buy then withdraw target. No return optimization.
    class Slice(cls):
        def window(self, vault):
            return "2025-01-02", "2025-01-24"
    lane = Slice()
    entities = ("600000.SH",) if cls == TrendMainboard else ("510050.SH",)
    t = target(lane, entities)
    scores = np.ones(t.scores.shape)
    scores[5:] = -1.
    construction = dict(top_k=1, volatility_target=1., rebalance_step=1, weight_cap=1.,
                        mode="long_only", cash_gate="positive_score")
    t = target(lane, entities, scores, construction)
    assert t.grid[t.returns.index[5]] == {}
    receipt = service_probe(lane.name, t)
    assert receipt["verified_accounts"] == 9
    data = observations(receipt, t)
    private = data["private_exposure"]
    assert private["actual_gross"][5] > 0 and private["actual_gross"][6] == 0
    assert all(x == 0 for x in private["actual_gross"][6:])
    assert all(x == 1 for x in private["cash_fraction"][6:])
    for scenario, sell_index in (("normal", 6), ("cost", 6), ("delay", 7)):
        row = next(r for r in receipt["accounts"] if (r["role"], r["scenario"]) == ("candidate", scenario))
        name = "orders" if cls == TrendMainboard else "order_ledger" if cls == AERETF else "fills"
        orders = verified_table(row, name)
        qty = orders.fill_quantity if cls == TrendMainboard else orders.filled_shares if cls == AERETF else orders.fill_quantity
        sold = orders.loc[qty < 0]
        assert len(sold) == 1
        import pandas as pd
        assert pd.Timestamp(sold.iloc[0].trade_date).strftime("%Y-%m-%d") == t.returns.index[sell_index]
        if cls == TrendMainboard:
            assert (qty % 100 == 0).all()
    # The existing neighbor has denominator k+1, so its unfunded seat remains cash.
    neighbor = next(r for r in receipt["accounts"] if (r["role"], r["scenario"]) == ("neighbor", "normal"))
    positions = verified_table(neighbor, "holding_ledger" if cls == AERETF else "positions")
    if cls == TrendETF:
        daily = verified_table(neighbor, "daily_account").set_index("trade_date")
        gross = daily.market_value / daily.reported_nav
    else:
        gross = positions.groupby("trade_date").weight.sum()
    assert .4 < gross.max() < .6

    cash = target(lane, entities, np.full(scores.shape, -1.), construction)
    empty = service_probe(lane.name+"-empty", cash, vault="V1")
    cash_data = observations(empty, cash)
    assert cash_data["private_exposure"]["actual_gross"] == [0.] * len(scores)
    assert cash_data["private_exposure"]["cash_fraction"] == [1.] * len(scores)
    assert (cash_data["net"] == 0).all()

    if cls == TrendETF:
        plain = {k: v for k, v in construction.items() if k != "cash_gate"}
        old = target(lane, entities, scores, plain)
        off = target(lane, entities, scores, dict(plain, cash_gate="off"))
        a = service_probe("etf-legacy", old)
        b = service_probe("etf-off", off)
        def hashes(r):
            return {(a["role"], a["scenario"], t["name"]): t["sha256"] for a in r["accounts"] for t in a["tables"]}
        assert hashes(a) == hashes(b)
