import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_path_risk as path
from quant_research_signals.trend_spiral import SYMBOLS


def test_distance_window_endpoints_and_covariance_match_hand_loops():
    ticks = np.arange(146)
    matrix = np.column_stack([100. + 2.*np.sin(ticks/5), 100. + np.cos(ticks/9)])
    sample = np.array([[.004, -.0004], [-.0004, .002]])
    down, up = [], []
    for end in range(20, 146):
        window = matrix[end-20:end+1]
        down.append(np.log(np.max(window, axis=0)/window[-1]))
        up.append(np.log(window[-1]/np.min(window, axis=0)))
    for rule, distances in [(path._underwater, down), (path._above_low, up)]:
        expected = sum(np.outer(x,x) for x in distances)/126.
        result = path._path_matrix(matrix, sample, rule, path._second_moment)
        np.testing.assert_allclose(result, .5*(expected + 20.*np.diag(np.diag(sample))), atol=1e-15)
        diagonal = path._path_matrix(matrix, sample, rule, path._diagonal_moment)
        np.testing.assert_allclose(np.diag(diagonal), np.diag(result), atol=1e-15)
        assert diagonal[0,1] == 0 and result[0,1] > 0


def case():
    t = np.arange(201)
    dates = pd.bdate_range('2019-01-01', periods=len(t))
    prices = pd.DataFrame({s:100. * np.exp(.0003*t + .009*np.sin(t/(4+i))) for i,s in enumerate(SYMBOLS)},index=dates)
    sessions = dates[163:]
    return dict(prices=prices, amount=prices*1000., observed=prices.notna(),
                sessions=sessions, decision_dates=sessions[:-1:20])


@pytest.mark.parametrize('fn',path.PATH_RULES)
def test_missing_history_parent_budget_and_no_future(fn,monkeypatch):
    vals=case()
    p=pd.Series([.10,.18,.08,0,0,0,0],index=SYMBOLS)
    monkeypatch.setattr(path,'_trend58_parent',lambda view,day:(p.copy(),None,None,None))
    day=vals['decision_dates'][0]
    role='x'
    target=fn(vals,role=role).targets[role].loc[day]
    assert target.sum()==pytest.approx(p.sum())
    assert target.min()>=0 and target.max()<=.1875+1e-12
    assert (target[p==0]==0.).all()
    r=vals['prices'].pct_change(fill_method=None).loc[:day].tail(63)
    assert (252. * target @ r.cov() @ target)<=.045**2+1e-12
    later=dict(vals,prices=vals['prices'].copy())
    later['prices'].loc[later['prices'].index>day]*=1.70
    # Only the first decision is at issue. The deliberately large future shock
    # would make the injected fixed parent infeasible at later decisions.
    later['sessions'] = vals['sessions'][:2]
    later['decision_dates'] = later['sessions'][:-1:20]
    pd.testing.assert_series_equal(target,fn(later,role=role).targets[role].loc[day])
    missing=dict(vals,prices=vals['prices'].copy())
    missing['prices'].loc[vals['prices'].index[35],SYMBOLS[0]]=np.nan
    missing['observed']=missing['prices'].notna()
    result=fn(missing,role=role)
    assert np.array_equal(result.targets[role].loc[day],p)
    assert result.details[role]['formation_trace'].iloc[0]['endpoints_used']==0


def test_strictly_rising_leg_has_zero_underwater_distance():
    hist=np.arange(1,147.)[:,None]
    sample=np.array([[.0004]])
    down=path._path_matrix(hist,sample,path._underwater,path._second_moment)
    up=path._path_matrix(hist,sample,path._above_low,path._second_moment)
    np.testing.assert_allclose(down,10.*sample)
    assert up[0,0]>down[0,0]
