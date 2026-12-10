import numpy as np
import pytest

from quant_research_blind_oracle import BlindTensor, OracleError
from quant_research_blind_oracle.anonymizer import (
    asset_halves, blind, real_scores, regime_percentile, return_features, trailing_clusters)
from quant_research_blind_oracle.sandbox import run_signal


def test_coordinates_and_real_weights():
    assets = [f"real-{i}" for i in range(17)]
    x = np.random.default_rng(5).uniform(size=(30, len(assets)))
    keys = [b"first", b"second", b"first"]
    runs = []
    for key in keys:
        tensor, order = blind({"return_rank": x}, assets, key)
        scores = run_signal("def f(X):\n return X['return_rank'] * 2", tensor, 49)
        selected = real_scores(scores, order).argmax(axis=1)
        rows = np.eye(len(assets))[selected]
        runs.append((order, tensor.sessions, scores, rows))
        assert np.array_equal(rows, np.eye(len(assets))[x.argmax(axis=1)])
    assert not np.array_equal(runs[0][0], runs[1][0])
    assert runs[0][1].start != runs[1][1].start and runs[0][1].step == 1
    assert runs[0][2].tobytes() == runs[2][2].tobytes()
    halves = asset_halves(assets, keys[0])
    assert halves == asset_halves(assets[::-1], keys[0])
    assert not halves[0] & halves[1] and halves[0] | halves[1] == set(assets)
    assert abs(len(halves[0])-len(halves[1])) == 1


@pytest.mark.parametrize("key", ["ticker", "trade_date", "date", "price", "raw_market_cap",
                                  "industry_name", "N(t)", "nav", "nas_uri", "arbitrary"])
def test_forbidden_fields(key):
    with pytest.raises(OracleError, match="FORBIDDEN_FIELD"):
        BlindTensor(3, {key: np.ones((3, 2))})


def test_feature_transforms_and_clusters_are_prefix_causal():
    rng = np.random.default_rng(54)
    returns = rng.normal(0, .01, (80, 8))
    returns[:, 4:] = returns[:, :4] + rng.normal(0, .0001, (80, 4))
    prices = 20*np.exp(np.cumsum(returns, axis=0))
    data = return_features(prices)
    for k, prefix in return_features(prices[:40]).items():
        np.testing.assert_allclose(data[k][:40], prefix, equal_nan=True)
        np.testing.assert_allclose(data[k], return_features(prices*3)[k], atol=1e-10, equal_nan=True)
    np.testing.assert_allclose(regime_percentile(returns[:, 1])[:40], regime_percentile(returns[:40, 1]))
    assets = list("abcdefgh")
    labels = trailing_clusters(returns, assets, b"one")
    np.testing.assert_equal(labels[:40], trailing_clusters(returns[:40], assets, b"one"))
    assert len(set(labels[-1])) > 1
    rotated = trailing_clusters(returns, assets, b"two")
    assert np.any(labels != rotated)
    np.testing.assert_equal(labels[:, :, None] == labels[:, None, :], rotated[:, :, None] == rotated[:, None, :])
    later = returns.copy()
    later[:40, 2:] = np.nan
    narrow = trailing_clusters(later[:40, :2], assets[:2], b"one", groups=3)
    wide = trailing_clusters(later, assets, b"one", groups=3)
    np.testing.assert_equal(wide[:40, :2], narrow)


@pytest.mark.parametrize("formula", ["x.shift(-1)", "(x - x.mean()) / x.std()"])
def test_future_poisoning(formula):
    x = np.random.default_rng(6).uniform(size=(32, 3))
    t = BlindTensor(500, {"return_rank": x})
    with pytest.raises(OracleError, match="^FUTURE_DEPENDENCE$"):
        run_signal("def f(X):\n x = X['return_rank']\n return "+formula, t, 8)


def test_causal_rolling_function_and_immutable_contract():
    x = np.arange(24.).reshape(8, 3)
    t = BlindTensor(111, {"turnover_z": x})
    x[:] = 0
    with pytest.raises(ValueError):
        t.features["turnover_z"].setflags(write=True)
    out = run_signal("def f(T):\n return fillna(rolling_mean(T['turnover_z'], 3), 0).shift(1)", t, 2)
    np.testing.assert_equal(out[3], [3, 4, 5])
