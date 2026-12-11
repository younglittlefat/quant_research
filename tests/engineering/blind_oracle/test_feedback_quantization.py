import json
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from quant_research_blind_oracle import OracleError
from quant_research_blind_oracle.feedback import LEAK, feedback, public_report, rank_ic, threshold_report
from test_sandbox_and_budget import CAMPAIGN, SUBMIT, config, factory, observations, oracle_scratch


def test_rank_ic_pairs_each_horizon_with_subsequent_real_sessions():
    from scipy.stats import spearmanr
    rng = np.random.default_rng(83)
    x = rng.normal(size=(90, 7))
    r = rng.normal(0, .03, size=x.shape)
    r[8, 1], r[9, 2] = -1., np.nan
    entities = tuple("abcdefg")
    ic = rank_ic(x, dict(zip(entities[::-1], r.T[::-1])), entities)
    for h in (1, 5, 10, 20, 60):
        expected = spearmanr(x[4], np.prod(1+r[5:5+h], axis=0), nan_policy="omit").statistic
        assert ic[f"rank_ic_{h}"][4] == pytest.approx(expected)
        assert np.isnan(ic[f"rank_ic_{h}"][-h:]).all()


def test_feedback_only_quantized_aggregate_diagnostics():
    data = observations()
    report = feedback(data, SUBMIT["regime_prediction"], 57)
    assert not LEAK.search(report.serialized)
    assert all(private not in report.serialized for private in ("fixture://", "600000", "2018-01-02", "N(t)"))
    body = report.public()
    assert "value_rank" not in body["metrics"]
    assert "value_rank" in feedback(data, SUBMIT["regime_prediction"], 57, value_certified=True).public()["metrics"]
    for name, metric in (("net", "excess_sharpe"), ("gross", "excess_gross_sharpe")):
        r = data[name] - data["base"]
        expected = round(float(np.mean(r)/np.std(r, ddof=1)*np.sqrt(252)), 1)
        assert body["metrics"][metric][0] == expected
        assert all(v == round(v, 1) for v in body["metrics"][metric])
    excess = data["net"]-data["base"]
    high = body["metrics"]["dispersion_high"][0]
    low = body["metrics"]["dispersion_low"][0]
    assert body["prediction_hit"] == bool(high > low)
    assert set(body["metrics"]) >= {f"rank_ic_{h}" for h in (1, 5, 10, 20, 60)}
    assert report == feedback(data, SUBMIT["regime_prediction"], 57)
    assert body["metrics"]["double_cost_delta"][0] == -.05
    assert body["metrics"]["delay_delta"][0] == -.03
    lo, hi, *_ = body["metrics"]["excess_cagr_band"]
    assert lo <= np.expm1(252*np.log1p(excess).mean()) < hi
    body["metrics"]["excess_sharpe"][0] = .234567
    with pytest.raises(OracleError, match="^FEEDBACK_LEAK$"):
        public_report(body)


@pytest.mark.parametrize("seed,expected", [
    (0, "61a3a76cb027b687241bd75c862bbf2d7aabf066af57c56225576e7e73f4b67c"),
    (57, "4274742a1ccd60acabbfaf1fed1ead5ceee1e283ca5113dd4e4b9bad1f9b047f"),
    (211, "5a5aba27d534f916b0157bb5a30930941ca5c289753e5dfd2b1693a98ea9da07"),
])
def test_vectorized_feedback_matches_reference_loop_bytes(seed, expected):
    # Entire serialized outputs of the scalar 128-draw loop at 232bc4752.
    report = feedback(observations(), SUBMIT["regime_prediction"], seed)
    assert sha256(report.serialized.encode()).hexdigest() == expected


@pytest.mark.parametrize("direction", ["high>low", "low>high"])
def test_active_window_seal_applies_to_estimate_and_interval(direction):
    data = observations()
    n = len(data["base"])
    # The account rises absolutely, but underperforms Base every session.
    excess = -.001 - data["dispersion"] * .000001
    data.update(base=np.full(n, .004), net=.004 + excess, gross=.0041 + excess,
                holding_age=np.full((n, 5), 400.),
                limit_rejection=np.full(n, .02), halt_fraction=np.full(n, .02),
                t1_retention=np.full(n, .051), neighbor_delta=np.full(n, -.00001))
    report = feedback(data, "dispersion:" + direction, 31)
    body = report.public()
    metrics = body["metrics"]
    assert metrics["dispersion_high"][0] == metrics["dispersion_low"][0]
    assert body["prediction_hit"] is False
    assert metrics["excess_dd_duration_frac"] == metrics["underwater_21_plus"] == [.9]*3
    assert metrics["holding_p25"] == metrics["holding_p50"] == metrics["holding_p75"] == [120.]*3
    assert metrics["excess_max_dd"][0] == round(1 - np.prod(1 + excess), 2)
    assert metrics["limit_rejection"] == metrics["halt_fraction"] == metrics["neighbor_delta"] == [0.]*3
    assert metrics["t1_retention"] == [.05]*3
    assert all(not np.signbit(v) for values in metrics.values() for v in values if v == 0)
    for key, invalid in (("excess_dd_duration_frac", 1.), ("underwater_21_plus", 1.),
                         ("holding_p75", 121.), ("neighbor_delta", -0.0)):
        valid = metrics[key][2]
        metrics[key][2] = invalid
        with pytest.raises(OracleError, match="FEEDBACK_LEAK"):
            public_report(body)
        metrics[key][2] = valid


def test_matching_base_and_compounding_floor():
    data = observations()
    data["net"] = data["gross"] = data["base"].copy()
    metrics = feedback(data, "breadth:high>low", 31).public()["metrics"]
    assert metrics["excess_dd_duration_frac"] == [.05]*3
    assert metrics["excess_sharpe"] == metrics["excess_max_dd"] == [0.]*3
    data["net"][0] = -.9
    data["base"][0] = .2
    metrics = feedback(data, "breadth:high>low", 31).public()["metrics"]
    growth = np.expm1(252*np.log1p(-.9999)/len(data["net"]))
    lo, hi, *_ = metrics["excess_cagr_band"]
    assert lo <= growth < hi and metrics["excess_max_dd"][0] == 1.


def test_sparse_ages_preserve_bootstrap_and_draw_order():
    data = observations()
    ages = data["holding_age"].astype(float)
    ages[::3, :2] = np.nan
    ages[::7] = np.nan
    sparse = np.full((len(ages), 1600), np.nan)
    sparse[:, ::320] = ages
    assert feedback(data | {"holding_age": ages}, SUBMIT["regime_prediction"], 92) == feedback(
        data | {"holding_age": sparse}, SUBMIT["regime_prediction"], 92)


def test_cached_ic_exact_with_ties_missing_prices_and_replaced_inputs():
    rng = np.random.default_rng(19)
    scores = rng.integers(0, 4, (100, 17)).astype(float)
    daily = pd.DataFrame(rng.normal(0, .02, scores.shape))
    cache = {}
    for change in (np.nan, -1.0):
        daily.iloc[::12, ::3] = change
        observed = rank_ic(scores, daily, tuple(daily), cache=cache)
        for h in (1, 5, 10, 20, 60):
            wiped = daily.eq(-1)
            growth = np.log1p(daily.mask(wiped, 0)).rolling(h).sum()
            future = growth.mask(growth.notna() & wiped.rolling(h).max().eq(1), -np.inf).shift(-h)
            expected = pd.DataFrame(scores).where(future.notna()).rank(axis=1).corrwith(future.rank(axis=1), axis=1)
            np.testing.assert_array_equal(observed[f"rank_ic_{h}"], expected)


@pytest.mark.parametrize("value", ["2025-03-04", "600000.SH", "AAPL", "N(t)", [1, 2, 3]])
def test_serialization_rejects_unknown_fields_and_strings(value):
    with pytest.raises(OracleError, match="^FEEDBACK_LEAK$"):
        public_report({"status": "valid", "extra": value})
    with pytest.raises(OracleError, match="^FEEDBACK_LEAK$"):
        public_report({"threshold": value})


def test_noisy_threshold_is_one_bit_and_repeatable():
    net = np.array([-.01, .01]*6)
    def call(seed):
        return threshold_report(net, 0, 1, np.random.default_rng(seed)).public()
    assert call(1) == call(1) == {"threshold": "fail"}
    assert call(2) == {"threshold": "pass"}


def test_mechanical_finalists_ties_and_holm_failure(oracle_scratch):
    oracle = factory(oracle_scratch / "family.sqlite")
    c = config()
    c["budgets"] = {"V1": 6, "V2": 5}
    oracle.init_campaign(CAMPAIGN, **c)
    ledger = oracle.ledger
    for n, (score, passed) in enumerate(((9, False), (.5, True), (2, True), (1, True))):
        spec = dict(SUBMIT, hypothesis=f"Dispersion prediction {n}")
        tid = ledger.reserve(CAMPAIGN, "V1", spec)
        ledger.finish(CAMPAIGN, tid, status="done", feedback={"metrics": {"excess_sharpe": [score, 0, 0]}})
        if score == 2:
            first = tid
        if score == 1:
            second = tid
        tid = ledger.reserve(CAMPAIGN, "V2", spec)
        ledger.finish(CAMPAIGN, tid, status="done", feedback={"threshold": "pass" if passed else "fail"})
    assert oracle.seal_finalists(CAMPAIGN) == [first, second]
    values = iter([.01, .03, None, .02])
    def evaluator(cid, vault, weights):
        p = next(values)
        if p is None:
            raise RuntimeError("private evaluator evidence")
        return {"receipt": "verified-fixture", "p_value": p}
    oracle.evaluate = evaluator
    result = oracle.unseal_v3(CAMPAIGN)
    assert list(result.values()) == [.04, .06, 1., .06]
    assert ledger.audit(CAMPAIGN)["campaign"]["holm"] == result
    ledger.store.close()


@pytest.mark.parametrize("rank_by,expected", [
    ("excess_cagr_band", [1, 2]), ("excess_sharpe", [0, 1]), (None, [0, 1]),
])
def test_campaign_rank_precedence_and_historical_default(oracle_scratch, rank_by, expected):
    oracle = factory(oracle_scratch / "rank.sqlite")
    cfg = config() | {"budgets": {"V1": 4, "V2": 4}}
    with pytest.raises(OracleError):
        oracle.init_campaign(CAMPAIGN, **cfg, finalist_rank_by="raw_returns")
    oracle.init_campaign(CAMPAIGN, **cfg, finalist_rank_by=rank_by or "excess_sharpe")
    ledger = oracle.ledger
    if rank_by is None:
        with ledger.locked(CAMPAIGN) as (state, _):
            del state["config"]["finalist_rank_by"]
    ids = []
    for i, (sharpe, cagr) in enumerate(((3, 0), (2, .1), (1, .1), (4, 1.))):
        spec = dict(SUBMIT, hypothesis=f"Different hypothesis {i}")
        tid = ledger.reserve(CAMPAIGN, "V1", spec)
        ids.append(tid)
        metrics = dict(excess_sharpe=[sharpe, 0, 0], excess_cagr_band=[cagr, cagr+.05, 0, 0])
        ledger.finish(CAMPAIGN, tid, status="done", feedback={"metrics": metrics})
        tid = ledger.reserve(CAMPAIGN, "V2", spec)
        ledger.finish(CAMPAIGN, tid, status="done", feedback={"threshold": "pass" if i < 3 else "fail"})
    assert oracle.seal_finalists(CAMPAIGN) == [ids[i] for i in expected]
    ledger.store.close()


def test_mcp_four_tools_across_real_stdio(oracle_scratch):
    root = Path(__file__).resolve().parents[3]
    db = oracle_scratch / "mcp.sqlite"
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(map(str, (root/"src", Path(__file__).parent))),
               BLIND_TEST_DATABASE=str(db), PYTHONDONTWRITEBYTECODE="1")
    entry = ["--factory", "test_sandbox_and_budget:factory", "--campaign", CAMPAIGN]
    def cli(*args):
        return subprocess.run([sys.executable, "-m", "ops.blind_oracle.cli", *entry, *args],
                              env=env, cwd=root, capture_output=True, text=True, check=True)
    frozen = oracle_scratch/"frozen.json"
    frozen.write_text(json.dumps(config()), encoding="utf8")
    cli("init-campaign", str(frozen))
    args = [sys.executable, "-m", "ops.blind_oracle.mcp_server", *entry]
    with subprocess.Popen(args, cwd=root, env=dict(env, BLIND_TEST_NOISY="1"), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, stderr=subprocess.PIPE) as p:
        def rpc(method, params, rid=1):
            p.stdin.write(json.dumps(dict(jsonrpc="2.0", id=rid, method=method, params=params))+"\n")
            p.stdin.flush()
            reply = json.loads(p.stdout.readline())
            assert (reply["jsonrpc"], reply["id"]) == ("2.0", rid)
            return reply
        def call(tool, **kw):
            return rpc("tools/call", {"name": "oracle_"+tool, "arguments": dict(campaign_id=CAMPAIGN, **kw)})
        try:
            assert rpc("initialize", {"protocolVersion": "2025-06-18"})["result"]["capabilities"] == {"tools": {}}
            tools = rpc("tools/list", {})["result"]["tools"]
            assert [t["name"] for t in tools] == ["oracle_"+n for n in (
                "describe_schema", "submit", "get_feedback", "budget_status", "submit_wave")]
            def value(response):
                return json.loads(response["result"]["content"][0]["text"])
            schema = value(call("describe_schema"))
            assert schema["features"] == ["return_rank"]
            assert "cs_mean" in schema["signal_operators"] and "Rejected" in schema["signal_operators"]["mean/std"]
            assert schema["feedback_schema"]["excess_cagr_band"] == [
                "point_estimate_bin_lower", "point_estimate_bin_upper", "interval_lower", "interval_upper"]
            assert schema["feedback_schema"]["excess_cagr_band_rank_index"] == 0
            assert call("disqualify_definition")["error"]["code"] == -32602
            rejected = call("submit", **(SUBMIT | {"signal_code": "def f(X):\n return X['return_rank'] + mean(X['return_rank'])"}))
            assert rejected["result"]["isError"]
            assert rejected["result"]["content"][0]["text"] == "SIGNAL_PermissionError:2"
            tid = value(call("submit", **SUBMIT))["trial_id"]
            assert "metrics" in value(call("get_feedback", trial_id=tid))
            assert value(call("budget_status"))["C5"] == 20
            wave = value(call("submit_wave", submissions=[{}, SUBMIT, SUBMIT]))["results"]
            assert wave[0] == {"index": 0, "error": "INVALID_SUBMISSION"}
            assert wave[1]["index"] == 1
            assert wave[1]["feedback"] == value(call("get_feedback", trial_id=wave[1]["trial_id"]))
            assert wave[2] == {"index": 2, "error": "BUDGET_EXHAUSTED"}
            assert call("submit_wave", submissions=[SUBMIT] * 6)["result"]["isError"]
            assert value(call("budget_status"))["C5"] == 21
            assert call("unseal_v3")["error"]["code"] == -32602
            assert call("submit", **SUBMIT, vault="V3-Early")["result"]["isError"]
            assert "error" in rpc("tools/call", {"name": "oracle_budget_status", "arguments": {"campaign_id": "other"}})
        finally:
            p.stdin.close()
            p.wait(timeout=10)
        assert p.returncode == 0 and not p.stderr.read()
    assert json.loads(cli("budget-status").stdout)["C5"] == 21
    assert "fixture://secret" in cli("audit-export").stdout


def test_construction_menu_accepts_json_integer_for_unit_float_and_rejects_bool_and_float_ints():
    from quant_research_blind_oracle.schema import ConstructionMenu
    menu = ConstructionMenu(top_k=(3, 5), volatility_target=(0.5, 1.0), rebalance_step=(5,),
                            weight_cap=(0.5, 1.0), mode=("long_only",))
    base = dict(top_k=3, volatility_target=1, rebalance_step=5, weight_cap=1, mode="long_only")
    menu.validate(base)
    menu.validate({**base, "volatility_target": 1.0, "weight_cap": 0.5})
    for bad in ({"volatility_target": True}, {"weight_cap": True}, {"top_k": 3.0},
                {"rebalance_step": 5.0}, {"top_k": True}):
        with pytest.raises(OracleError, match="INVALID_CONSTRUCTION"):
            menu.validate({**base, **bad})


def test_mcp_preflight_catches_sanitized_env_and_succeeds_when_configured(oracle_scratch):
    root = Path(__file__).resolve().parents[3]
    db = oracle_scratch / "preflight.sqlite"
    fixture_env = dict(os.environ, PYTHONPATH=os.pathsep.join(map(str, (root/"src", Path(__file__).parent))),
                       BLIND_TEST_DATABASE=str(db), PYTHONDONTWRITEBYTECODE="1")
    entry = ["--factory", "test_sandbox_and_budget:factory", "--campaign", CAMPAIGN]
    frozen = oracle_scratch / "frozen.json"
    frozen.write_text(json.dumps(config()), encoding="utf8")
    subprocess.run([sys.executable, "-m", "ops.blind_oracle.cli", *entry, "init-campaign", str(frozen)],
                   env=fixture_env, cwd=root, capture_output=True, text=True, check=True)
    ok = subprocess.run([sys.executable, "-m", "ops.blind_oracle.mcp_server", *entry, "--preflight"],
                        env=fixture_env, cwd=root, capture_output=True, text=True, check=True)
    payload = json.loads(ok.stdout)
    assert payload["campaign_id"] == CAMPAIGN and payload["features"] == 1 and payload["budget"]["C5"] == 19
    key_file = oracle_scratch / "dummy.key"
    key_file.write_bytes(b"k" * 32)
    stripped = {k: os.environ[k] for k in ("SYSTEMROOT", "PATH", "USERPROFILE", "LOCALAPPDATA") if k in os.environ}
    stripped.update(PYTHONPATH=os.pathsep.join(map(str, (root/"src", root))),
                    BT_ARCHIVE_ROOT=str(oracle_scratch), BLIND_ORACLE_KEY_FILE=str(key_file),
                    PYTHONDONTWRITEBYTECODE="1")
    fail = subprocess.run([sys.executable, "-m", "ops.blind_oracle.mcp_server",
                           "--campaign", CAMPAIGN, "--preflight"],
                          env=stripped, cwd=oracle_scratch, capture_output=True, text=True)
    assert fail.returncode == 1
    assert "PREFLIGHT_FAILED:" in fail.stderr and "MYSQL_" in fail.stderr


def test_submit_wave_rejects_duplicate_v2_without_burning_budget(oracle_scratch):
    from contextlib import closing
    from ops.blind_oracle.mcp_server import submit_wave
    from test_sandbox_and_budget import factory

    oracle = factory(oracle_scratch / "v2dup.sqlite")
    cfg = config()
    cfg["budgets"] = {"V1": 2, "V2": 2}
    oracle.init_campaign(CAMPAIGN, **cfg)
    with closing(oracle.ledger.store):
        other = {**SUBMIT, "signal_code": "def f(X):\n return X['return_rank'] * 2.0"}
        res = submit_wave(oracle, CAMPAIGN, [SUBMIT, SUBMIT, other], vault="V2")["results"]
        assert res[0]["index"] == 0 and res[0]["feedback"] == {"threshold": "pass"}
        assert res[1] == {"index": 1, "error": "DUPLICATE_IN_WAVE"}
        assert res[2]["index"] == 2 and res[2]["feedback"] == {"threshold": "pass"}
        assert oracle.budget_status(CAMPAIGN)["remaining"]["V2"] == 0
