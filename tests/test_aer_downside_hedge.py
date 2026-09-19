"""Economic invariants for the one frozen AER217 provider."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd


path = Path(__file__).resolve().parents[1] / "tools/aer_downside_hedge_provider.py"
spec = importlib.util.spec_from_file_location("downside_hedge_test_provider", path)
provider = importlib.util.module_from_spec(spec)
spec.loader.exec_module(provider)


def inputs():
    dates = pd.bdate_range("2020-01-01", periods=140)
    rng = np.random.default_rng(217)
    returns = pd.DataFrame(rng.normal(0, .01, (140, 3)), index=dates,
                           columns=["510300.SH", *provider.HEDGES])
    base = returns * 0
    base["510300.SH"] = .8
    base["511260.SH"] = .2
    observed = returns.notna()
    return base, returns, observed


def test_future_input_changes_cannot_change_any_past_target_or_receipt():
    base, returns, observed = inputs()
    targets, receipt = provider.generate(base, returns, observed)
    cutoff = base.index[99]
    future = returns.copy()
    future.loc[future.index > cutoff] *= -7
    future_base = base.copy()
    future_base.loc[future_base.index > cutoff] = 0
    again, later = provider.generate(future_base, future, observed)
    for role in provider.ROLES:
        pd.testing.assert_frame_equal(targets[role].loc[:cutoff], again[role].loc[:cutoff])
    pd.testing.assert_frame_equal(receipt.iloc[:100], later.iloc[:100])


def test_equal_risk_boundary_and_missing_consumed_observation_fallback():
    base, returns, observed = inputs()
    observed.loc[base.index[80], "518880.SH"] = False
    targets, receipt = provider.generate(base, returns, observed)
    for role in provider.ROLES:
        assert (targets[role] >= 0).all().all()
        assert (targets[role].sum(axis=1) <= base.sum(axis=1) + 1e-12).all()
        for date in base.index[62:80]:
            covariance = returns.loc[:date].tail(63).cov().to_numpy()
            w = targets[role].loc[date].to_numpy()
            b = base.loc[date].to_numpy()
            assert w @ covariance @ w <= b @ covariance @ b + 1e-12
        pd.testing.assert_frame_equal(targets[role].iloc[80:], base.iloc[80:])
    ready = receipt.loc[~receipt.base_fallback]
    np.testing.assert_allclose(ready.information_exante_variance,
                               ready.unconditional_exante_variance, atol=1e-14)
