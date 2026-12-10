from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

import numpy as np
import pytest

from quant_research_blind_oracle import BlindOracle, BlindTensor, Ledger, OracleError, Registry
from quant_research_blind_oracle.feedback import DIAGNOSTICS, REGIMES
from quant_research_blind_oracle.sandbox import run_signal

CAMPAIGN = "fixture"
CODE = "def f(X):\n return X['return_rank']"
CONSTRUCTION = dict(top_k=5, volatility_target=.1, rebalance_step=1, weight_cap=.2, mode="long_only")
SUBMIT = dict(signal_code=CODE, construction=CONSTRUCTION, hypothesis="High dispersion beats low dispersion.",
              regime_prediction="dispersion:high>low")


def observations():
    rng = np.random.default_rng(405)
    n = 120
    gross = rng.normal(.0005, .01, n)
    net = gross - .0002
    observations = dict(net=net, gross=gross, base=np.full(n, .0002), delayed=net-.0001,
                        double_cost=net-.0002, holding_age=rng.integers(1, 40, size=(n, 5)),
                        p_value=.02, receipt="fixture://secret/2018-01-02/600000.SH")
    observations.update({k: rng.uniform(0, 1, n) for k in DIAGNOSTICS + REGIMES})
    return observations


class FixtureLane:
    def __init__(self):
        self.views = []

    def universe(self, campaign, vault):
        return tuple(f"private-{i}" for i in range(14))

    def features(self, campaign, vault, entities, seed):
        self.views.append((vault.name, tuple(entities)))
        return {"return_rank": np.random.default_rng(47).uniform(size=(120, len(entities)))}

    def target_weights(self, campaign, vault, entities, scores, construction):
        k = construction["top_k"]
        weights = np.zeros_like(scores)
        np.put_along_axis(weights, np.argsort(scores, axis=1)[:, -k:], 1/k, axis=1)
        return dict(zip(entities, weights.T))


def factory(path=None):
    # Subprocess clients only ever see the explicitly supplied disposable test database.
    path = path or os.environ["BLIND_TEST_DATABASE"]
    if os.environ.get("BLIND_TEST_NOISY"):
        os.write(1, b"Private native stdout\n")
        os.write(2, b"Private native stderr\n")
    def evaluate(campaign, vault, weights):
        rng = np.random.default_rng(11)
        returns = {e: rng.normal(0, .01, len(w)) for e, w in weights.items()}
        return dict(observations(), asset_returns=returns)
    return BlindOracle(Ledger(sqlite3.connect(path)), Registry(fixture=FixtureLane()), evaluate, b"k"*32)


def config():
    return dict(adapter="fixture", tags=dict(asset_class="equity", market="cn_a_main", universe_type="cross_sectional"),
                features=["return_rank"], menu={}, vaults=[
                    {"name": v, "exposure_status": e} for v, e in (
                        ("V0", "synthetic"), ("V1", "exploration"), ("V2", "exploration"),
                        ("V3-Early", "clean_lockbox"), ("V3-Recent", "contaminated_retest"))],
                budgets={"V1": 2, "V2": 1}, finalist_limit=2, threshold=-100., noise_scale=.01, c5_baseline=19)


@pytest.fixture
def oracle_scratch(tmp_path):
    with TemporaryDirectory(dir=tmp_path) as scratch:
        yield Path(scratch)


@pytest.fixture
def oracle(oracle_scratch):
    instance = factory(oracle_scratch / "isolated.sqlite")
    instance.init_campaign(CAMPAIGN, **config())
    with closing(instance.ledger.store):
        yield instance


def test_sandbox_no_stdout_credentials_or_exception_payload(monkeypatch, capsys):
    monkeypatch.setenv("MYSQL_PASSWORD", "sensitive-value")
    t = BlindTensor(5, {"return_rank": np.ones((8, 4))})
    import subprocess
    popen = subprocess.Popen
    def inspect_env(*args, **kw):
        assert set(kw["env"]) <= {"SystemRoot", "WINDIR", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"}
        assert kw["stderr"] is subprocess.DEVNULL
        return popen(*args, **kw)
    monkeypatch.setattr(subprocess, "Popen", inspect_env)
    out = run_signal("def f(X):\n print(X)\n return X['return_rank']", t, 8)
    np.testing.assert_equal(out, np.ones((8, 4)))
    assert capsys.readouterr() == ("", "")
    with pytest.raises(OracleError, match="^SIGNAL_ValueError:2$"):
        run_signal("def f(X):\n raise ValueError(str(X))", t, 8)


@pytest.mark.parametrize("stmt", ["import socket", "import os", "return open('private')",
                                  "return open('private','w')"])
def test_sandbox_denies_external_capabilities(stmt):
    with pytest.raises(OracleError, match="^SIGNAL_PermissionError:2$"):
        run_signal("def f(X):\n "+stmt, BlindTensor(2, {"return_rank": np.eye(3)}), 6)


def test_budgets_failure_charge_contamination_and_v3(oracle):
    def submit(vault, **overrides):
        return oracle.submit(CAMPAIGN, **(SUBMIT | overrides), vault=vault)["trial_id"]
    for _ in range(3):
        assert oracle.get_feedback(CAMPAIGN, submit("V0")) == {"status": "valid"}
    assert oracle.budget_status(CAMPAIGN)["C5"] == 19
    with pytest.raises(OracleError, match="^VAULT_SEALED$"):
        submit("V3-Recent")
    with pytest.raises(OracleError, match="^V3_UNAUTHORIZED$"):
        oracle.unseal_v3(CAMPAIGN)
    with pytest.raises(OracleError, match="^FUTURE_DEPENDENCE$"):
        submit("V1", signal_code="def f(X):\n return X['return_rank'].shift(-1)")
    winner = submit("V1")
    with pytest.raises(OracleError, match="^BUDGET_EXHAUSTED$"):
        submit("V1")
    assert oracle.get_feedback(CAMPAIGN, submit("V2")) == {"threshold": "pass"}
    with pytest.raises(OracleError, match="^BUDGET_EXHAUSTED$"):
        submit("V2")
    assert oracle.budget_status(CAMPAIGN)["C5"] == 22
    views = dict(oracle.adapters["fixture"].views)
    assert len(views["V1"]) == len(views["V2"]) == 7 and set(views["V1"]).isdisjoint(views["V2"])
    assert oracle.seal_finalists(CAMPAIGN) == [winner]
    adjusted = oracle.unseal_v3(CAMPAIGN)
    assert list(adjusted.values()) == [.04, .04]
    for tid in adjusted:
        with pytest.raises(OracleError, match="^VAULT_SEALED$"):
            oracle.get_feedback(CAMPAIGN, tid)
    with pytest.raises(OracleError, match="^V3_UNAUTHORIZED$"):
        oracle.unseal_v3(CAMPAIGN)
    assert oracle.budget_status(CAMPAIGN)["C5"] == 24
    oracle.ledger.break_glass(CAMPAIGN, "Auditor disclosed a private identifier.")
    audit = oracle.ledger.audit(CAMPAIGN)
    assert audit["campaign"]["contamination"] == ["Auditor disclosed a private identifier."]
    assert len([t for t in audit["trials"] if t["status"] == "failed"]) == 1


def test_concurrent_reservation_is_atomic(oracle_scratch):
    path = oracle_scratch / "races.sqlite"
    oracle = factory(path)
    oracle.init_campaign(CAMPAIGN, **config())
    def reserve(_):
        with closing(sqlite3.connect(path)) as db:
            try:
                Ledger(db).reserve(CAMPAIGN, "V2", SUBMIT)
                return "admitted"
            except OracleError as exc:
                return str(exc)
    with closing(oracle.ledger.store), ThreadPoolExecutor(4) as pool:
        assert sorted(pool.map(reserve, range(4))) == ["BUDGET_EXHAUSTED"]*3 + ["admitted"]
        assert oracle.budget_status(CAMPAIGN)["C5"] == 20


def test_sandbox_score_has_no_closure_reference_cycle():
    import ast
    import gc
    import weakref
    from quant_research_blind_oracle.sandbox import score

    class TrackedDict(dict):
        pass

    tree = ast.parse("def f(X):\n a = X['return_rank'] + 1.0\n return a\n").body[0]
    was_enabled = gc.isenabled()
    gc.disable()
    try:
        tensor = TrackedDict(return_rank=np.ones((8, 4), dtype="<f8"))
        ref = weakref.ref(tensor)
        out = score(tree, tensor, (8, 4))
        del tensor
        assert ref() is None, "score() leaked a reference cycle retaining tensor/intermediates"
        np.testing.assert_equal(out, np.full((8, 4), 2.0))
    finally:
        if was_enabled:
            gc.enable()


def test_sandbox_large_unsplit_v3_panel_fits_memory_limit():
    # Regression for R105-A V3-Early (1944 x 3426): 4 canary passes must fit well inside the 2 GiB guard.
    shape = (1944, 3426)
    base = np.zeros(shape, dtype="<f8")
    features = {k: base for k in ("return_60_rank", "return_20_rank", "cluster_rel_return_rank",
                                  "turnover_rank", "volatility_rank")}
    code = (
        "def f(X):\n"
        "    r = rolling_mean(minimum(X['return_60_rank'], X['return_20_rank']), 10)\n"
        "    c = rolling_mean(X['cluster_rel_return_rank'], 10)\n"
        "    t = rolling_mean(X['turnover_rank'], 10)\n"
        "    v = rolling_mean(X['volatility_rank'], 10)\n"
        "    s = r + 0.75 * c - t - 0.5 * v\n"
        "    return fillna(s, -999.0)\n"
    )
    out = run_signal(code, BlindTensor(0, features), 12345)
    assert out.shape == shape and np.isfinite(out).all()
    assert out[0, 0] == -999.0 and out[-1, 0] == 0.0


def test_injected_central_store_uses_its_namespace_and_transactions(oracle_scratch):
    from quant_research.adapters.central import CentralStore
    path = oracle_scratch / "central.sqlite"
    store = CentralStore(prefix="qr_fixture_", connect=lambda: sqlite3.connect(path), archive_root=oracle_scratch)
    ledger = Ledger(store)
    ledger.initialize(CAMPAIGN, {"budgets": {"V1": 1, "V2": 1}})
    tid = ledger.reserve(CAMPAIGN, "V1", SUBMIT)
    with pytest.raises(OracleError, match="^BUDGET_EXHAUSTED$"):
        ledger.reserve(CAMPAIGN, "V1", SUBMIT)
    assert ledger.get(CAMPAIGN, tid)["status"] == "pending"
    with closing(sqlite3.connect(path)) as db:
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert tables == {"qr_fixture_blind_campaign", "qr_fixture_blind_trial"}
