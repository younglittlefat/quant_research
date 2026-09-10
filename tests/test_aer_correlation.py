import numpy as np
import pandas as pd

from quant_research.lanes.aer_correlation import cap_risk


def inputs():
    dates=pd.bdate_range('2020-01-01',periods=100)
    rng=np.random.default_rng(42)
    returns=pd.DataFrame(rng.normal(0,.01,(100,4))*[.5,1.,1.5,2.],index=dates,columns=list('ABCD'))
    base=pd.DataFrame([[1.,0.,0.,0.]]*38,index=dates[62:],columns=returns.columns)
    raw={name:pd.DataFrame([w]*38,index=base.index,columns=base.columns) for name,w in
        [('information',[0.,.5,.5,0.]),('no_information',[0.,0.,.5,.5]),('reverse',[0.,.5,0.,.5])]}
    return base,raw,returns


def test_common_risk_ceiling_with_no_leverage():
    base,raw,returns=inputs()
    capped,receipts=cap_risk(base,raw,returns)
    for day in base.index:
        history=returns.loc[:day].tail(63)
        base_risk=(history*base.loc[day]).sum(axis=1).std()*np.sqrt(252)
        risks=[]
        for target in capped.values():
            weights=target.loc[day]
            assert weights.ge(0).all() and weights.sum()<=1
            risk=(history*weights).sum(axis=1).std()*np.sqrt(252)
            assert risk<=base_risk+1e-12
            risks.append(risk)
        assert max(risks)-min(risks)<1e-12
    assert not receipts.risk_fallback_to_base.any()


def test_future_returns_cannot_change_prior_risk_targets():
    base,raw,returns=inputs()
    first,_=cap_risk(base,raw,returns)
    cutoff=base.index[-10]
    altered=returns.copy(); altered.loc[altered.index>cutoff]*=100
    second,_=cap_risk(base,raw,altered)
    for role in first: pd.testing.assert_frame_equal(first[role].loc[:cutoff],second[role].loc[:cutoff],check_exact=True)


def test_missing_risk_history_falls_back_identically_not_to_zero_covariance():
    base,raw,returns=inputs()
    returns.loc[returns.index[-1],'D']=np.nan
    targets,receipt=cap_risk(base,raw,returns)
    assert receipt.iloc[-1].risk_fallback_to_base
    for target in targets.values(): pd.testing.assert_series_equal(target.iloc[-1],base.iloc[-1])
