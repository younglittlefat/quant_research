import numpy as np
import pandas as pd
import pytest
from provider import generate

@pytest.mark.parametrize('kind',['diversify_lowvol','target_ensemble','constant_mix','absolute_trend','class_budget'])
def test_prefix_and_risk_boundary(kind):
    dates=pd.bdate_range('2020-01-01',periods=120);columns=['159915.SZ','159919.SZ','511260.SH','518880.SH','510300.SH']
    rng=np.random.default_rng(218)
    returns=pd.DataFrame(rng.normal(.0002,.01,(len(dates),len(columns))),index=dates,columns=columns)
    base=pd.DataFrame(rng.uniform(.01,1,(len(dates),len(columns))),index=dates,columns=columns)
    base=base.div(base.sum(axis=1),axis=0);seen=returns*0+True
    prices=(1+returns).cumprod()*10
    quotes={'raw_open':prices*(1+returns*.1),'raw_close':prices,'raw_pre_close':prices/(1+returns),'raw_amount':prices*1e6}
    original,receipt=generate(base,returns,seen,quotes,kind)
    changed=returns.copy();changed.iloc[90:]*=-3
    changed_quotes={k:v.copy() for k,v in quotes.items()}
    for frame in changed_quotes.values():frame.iloc[90:]*=1.25
    altered,alt_receipt=generate(base,changed,seen,changed_quotes,kind)
    for role,target in original.items():
        pd.testing.assert_frame_equal(target.iloc[:90],altered[role].iloc[:90],check_exact=True)
        assert (target.sum(axis=1)<=1+1e-12).all() and target.ge(0).all().all()
        valid=receipt.dropna(subset=[role+'_variance'])
        assert (valid[role+'_variance']<=valid.base_variance+1e-12).all()
    pd.testing.assert_frame_equal(receipt.iloc[:90],alt_receipt.iloc[:90],check_exact=True)

def test_ensemble_configuration_and_two_session_age():
    dates=pd.bdate_range('2020-01-01',periods=90);columns=['159915.SZ','159919.SZ','511260.SH','518880.SH']
    rng=np.random.default_rng(220);r=pd.DataFrame(rng.normal(0,.01,(90,4)),index=dates,columns=columns)
    b=pd.DataFrame(rng.uniform(.01,1,(90,4)),index=dates,columns=columns);b=b.div(b.sum(axis=1),axis=0)
    target,receipt=generate(b,r,r*0+True,{},'target_ensemble')
    for role,raw in [('information',b.iloc[76:81].mean()),('matched',b.iloc[78])]:
        actual=target[role].iloc[80];np.testing.assert_allclose(actual/actual.sum(),raw/raw.sum(),rtol=1e-12)

def test_constant_mix_reset_and_drift_are_actual_rules():
    dates=pd.bdate_range('2020-01-01',periods=100);columns=['159915.SZ','159919.SZ','511260.SH','518880.SH']
    rng=np.random.default_rng(221);r=pd.DataFrame(rng.normal(.001,.01,(100,4)),index=dates,columns=columns)
    b=r*0+.25;target,receipt=generate(b,r,r*0+True,{},'constant_mix')
    a=target['information'].iloc[80];np.testing.assert_allclose(a/a.sum(),np.ones(4)/4)
    for role in target:
        previous=target[role].iloc[80];expected=(previous/previous.sum())*(1+r.iloc[81]);expected/=expected.sum()
        actual=target[role].iloc[81];np.testing.assert_allclose(actual/actual.sum(),expected)
