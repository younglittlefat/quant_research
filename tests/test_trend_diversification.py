import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_diversification as div
from quant_research_signals.trend_spiral import SYMBOLS


@pytest.mark.parametrize('correlation', [-.65, 0., .75])
@pytest.mark.parametrize('gross', [.25, .36])
def test_two_asset_ratio_uses_inverse_volatility_with_leg_cap(correlation, gross):
    sigma = np.array([.02, .04])
    matrix = np.outer(sigma, sigma) * [[1., correlation], [correlation, 1.]]
    expected = min(.1875, gross * 2./3.)
    got = div._diversified_weights(matrix, sigma, np.array([gross/2., gross/2.]), .1875)
    np.testing.assert_allclose(got, [expected, gross-expected], rtol=0., atol=2e-7)


def test_three_asset_solution_beats_feasible_grid_and_respects_units():
    sigma = np.array([.021, .015, .036])
    sample = np.outer(sigma, sigma)*[[1., .76, -.4], [.76, 1., -.15], [-.4, -.15, 1.]]
    cov = div._full_risk(sample)
    parent = np.array([.13, .11, .06])
    w = div._diversified_weights(cov, sigma, parent, .1875)
    for first in np.linspace(0., .1875, 47):
        for second in np.linspace(0., .1875, 47):
            third = parent.sum()-first-second
            if 0. <= third <= .1875:
                sub = np.array([first, second, third])
                assert (sigma@sub)**2/(sub@cov@sub) <= (sigma@w)**2/(w@cov@w) + 1e-8
    np.testing.assert_allclose(div._diversified_weights(25.*cov, 5.*sigma, parent, .1875),
                               w, rtol=0., atol=1e-10)
    order = [1, 2, 0]
    perm = div._diversified_weights(cov[np.ix_(order, order)], sigma[order], parent[order], .1875)
    np.testing.assert_allclose(perm, w[order], rtol=0., atol=1e-8)


def test_unique_parent_and_rejection_of_infeasible_budget():
    np.testing.assert_equal(div._diversified_weights(np.eye(1), np.array([1.]), np.array([.13]), .1875), [.13])
    p = np.full(3, .1875)
    np.testing.assert_equal(div._diversified_weights(np.eye(3), np.ones(3), p, .1875), p)
    with pytest.raises(Exception, match='budget or volatility invalid'):
        div._diversified_weights(np.eye(2),np.ones(2),np.full(2,.25),.1875)


@pytest.mark.parametrize('rule', div.DIVERSIFICATION_RULES)
def test_original_support_risk_budget_and_future_perturbation(rule,monkeypatch):
    dates = pd.bdate_range('2019-01-01',periods=180)
    t = np.arange(len(dates))
    p = pd.Series([.13,.11,.06,0.,0.,0.,0.], index=SYMBOLS)
    monkeypatch.setattr(div, '_trend58_parent', lambda view,day:(p.copy(),None,None,None))
    prices = pd.DataFrame({s:100.*np.exp(.0002*t+.006*np.sin(t/(3+i))) for i,s in enumerate(SYMBOLS)},index=dates)
    day = dates[-19]
    sessions = dates[-19:-17]
    values=dict(prices=prices,observed=prices.notna(),amount=prices*10.,sessions=sessions,decision_dates=sessions[:-1:20])
    got = rule(values,role='test').targets['test'].loc[day]
    assert got.sum()==pytest.approx(p.sum()) and got.max()<=.1875+1e-10 and got.min()>=0.
    assert got[p==0.].eq(0.).all()
    sample=prices.pct_change(fill_method=None).loc[:day].tail(63).cov()
    assert 252.*got@sample@got <= .045**2 + 1e-12
    altered=dict(values,prices=prices.copy())
    altered['prices'].loc[dates>day]*=1.3
    pd.testing.assert_series_equal(got,rule(altered,role='test').targets['test'].loc[day])

def test_interior_solution_with_unequal_daily_volatility_matches_linear_solve():
    # On an interior face the optimum is proportional to C^{-1} sigma.
    # This case exposed a spurious improvement after the initial numerical solve.
    matrix = np.array([
        [1.6174727604248005e-5, -1.0501351601551273e-5, 3.1981208504901093e-6, -8.131371866344028e-5],
        [-1.0501351601551273e-5, 4.484746978082588e-5, -5.755050190312646e-6, .00016218983346212405],
        [3.1981208504901093e-6, -5.755050190312646e-6, 5.42947293840557e-5, 3.900446956449275e-5],
        [-8.131371866344028e-5, .00016218983346212405, 3.900446956449275e-5, .003130539476721327],
    ])
    sigma = np.sqrt(np.diag(matrix))
    parent = np.array([.005390049459612726, .12817577400545782, .020358993864651096, .06899405299233442])
    expected = np.linalg.solve(matrix, sigma)
    expected *= parent.sum() / expected.sum()
    assert np.all((expected > 0.) & (expected < .1875))
    np.testing.assert_allclose(div._diversified_weights(matrix, sigma, parent, .1875),
                               expected, rtol=0., atol=1e-9)
