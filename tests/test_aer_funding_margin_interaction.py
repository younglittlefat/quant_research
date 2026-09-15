import numpy as np
import pandas as pd

from aer_funding_margin_interaction_provider import cap_exposed_risk


def test_risk_readiness_uses_only_exposed_union_and_preserves_cap():
    columns = pd.Index(["EQUITY", "511260.SH", "UNUSED"])
    base = np.array([.8, .2, 0.])
    information = np.array([.6, .4, 0.])
    funding_only = np.array([.7, .3, 0.])
    risk = pd.DataFrame({
        "EQUITY": np.linspace(-.02, .02, 63),
        "511260.SH": np.linspace(.005, -.005, 63),
        "UNUSED": np.nan,
    })

    capped, receipt = cap_exposed_risk(
        base, {"information": information, "funding_only": funding_only}, risk, columns)

    assert receipt["risk_ready"] is True
    assert receipt["risk_active_assets"] == ["EQUITY", "511260.SH"]
    covariance = risk[["EQUITY", "511260.SH"]].cov().to_numpy()
    base_variance = base[:2] @ covariance @ base[:2]
    for value in capped.values():
        assert value.min() >= 0
        assert value.sum() <= base.sum() + 1e-12
        assert value[:2] @ covariance @ value[:2] <= base_variance + 1e-12


def test_missing_exposed_bond_history_forces_base_fallback():
    columns = pd.Index(["EQUITY", "511260.SH", "UNUSED"])
    base = np.array([1., 0., 0.])
    information = np.array([.75, .25, 0.])
    risk = pd.DataFrame({
        "EQUITY": np.linspace(-.02, .02, 63),
        "511260.SH": np.nan,
        "UNUSED": np.nan,
    })

    capped, receipt = cap_exposed_risk(base, {"information": information}, risk, columns)

    assert receipt["risk_ready"] is False
    np.testing.assert_array_equal(capped["information"], base)
