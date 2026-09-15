"""Temporal noninterference, information deletion and independent risk constraints."""
from copy import deepcopy
import numpy as np
import pandas as pd
import pytest
from quant_research.core.experiment import EvidenceError
from aer_household_budget_provider import EQUITY,BOND,signal,generate


def fixture():
    dates=pd.bdate_range('2021-01-01','2021-11-30');base=pd.DataFrame({EQUITY:0.,BOND:.7,'510300.SH':.3},index=dates)
    random=np.random.default_rng(215);returns=pd.DataFrame(random.normal(0.,[.02,.002,.013],(len(dates),3)),index=dates,columns=base.columns)
    observed=pd.DataFrame(True,index=dates,columns=base.columns);rows=[]
    for i,period in enumerate(pd.period_range('2020Q3','2021Q3',freq='Q')):
        release=(period.end_time.normalize()+pd.Timedelta(days=16,hours=10)).tz_localize('Asia/Shanghai')
        rows.append({'period':str(period),'release_at':release,'available_at':release,'version_available_at':release+pd.Timedelta(days=500),
            'primary_sha256':'synthetic-'+str(period),'clock_sha256':'synthetic-'+str(period),'period_basis':'annual_with_self_consumption' if period.quarter==4 else 'YTD_without_self_consumption',
            'row_01_yuan':100.,'row_11_yuan':60.+i*5.})
    return base,returns,observed,rows


def test_original_clock_budget_fraction_and_invalid_values():
    _,_,_,rows=fixture();r=deepcopy(rows[1]);clock=r['available_at']
    assert signal(rows,clock-pd.Timedelta(nanoseconds=1))['source_period']==rows[0]['period']
    assert signal(rows[::-1],clock)['source_period']==r['period'] and signal([r],clock)['information_fraction']==.65
    assert signal([r],clock+pd.Timedelta(days=120)) is not None and signal([r],clock+pd.Timedelta(days=121)) is None
    r['row_01_yuan']*=10000;r['row_11_yuan']*=10000;assert signal([r],clock)['information_fraction']==.65
    r['row_11_yuan']=2*r['row_01_yuan'];assert signal([r],clock)['information_fraction']==1.
    r['row_11_yuan']=0.;assert signal([r],clock)['information_fraction']==0.
    for key,value in [('row_01_yuan',0.),('row_01_yuan',-1.),('row_11_yuan',-1.),('row_11_yuan',float('nan')),('row_01_yuan',float('inf'))]:
        bad=deepcopy(r);bad[key]=value
        with pytest.raises(EvidenceError):signal([bad],clock)


def test_deleting_information_and_future_noninterference():
    base,returns,observed,rows=fixture();targets,_=generate(base,returns,observed,rows);altered=deepcopy(rows)
    for r in altered:r['row_11_yuan']=20.
    changed,_=generate(base,returns,observed,altered)
    pd.testing.assert_frame_equal(targets['fixed_consumption'],changed['fixed_consumption'],check_exact=True)
    assert abs((targets['information']-changed['information']).to_numpy()).max()>.01
    future=deepcopy(rows);cutoff=pd.Timestamp('2021-08-01',tz='Asia/Shanghai')
    for r in future:
        if r['available_at']>=cutoff:r['row_11_yuan']*=10
    later=returns.copy();later.loc['2021-08-01':]*=10;changed,_=generate(base,later,observed,future)
    for role in targets:pd.testing.assert_frame_equal(targets[role].loc[:'2021-07-31'],changed[role].loc[:'2021-07-31'],check_exact=True)


def test_risk_cap_missing_market_and_scope_rejection():
    base,returns,observed,rows=fixture();targets,_=generate(base,returns,observed,rows)
    for weights in targets.values():
        pd.testing.assert_frame_equal(weights.iloc[:62],base.iloc[:62],check_exact=True)
        assert weights.min().min()>=0 and weights.sum(axis=1).le(base.sum(axis=1)+1e-10).all()
        for date in base.index[62:]:
            covariance=np.cov(returns.loc[:date].tail(63).to_numpy(),rowvar=False,ddof=1);a=weights.loc[date].to_numpy();b=base.loc[date].to_numpy();assert a@covariance@a<=b@covariance@b+1e-12
    absent=observed.copy();absent.loc[base.index[80],EQUITY]=False;fallback,_=generate(base,returns,absent,rows)
    for weights in fallback.values():pd.testing.assert_frame_equal(weights.iloc[80:143],base.iloc[80:143],check_exact=True)
    for key,value in [('available_at',rows[0]['available_at']-pd.Timedelta(days=1)),('period_basis','annual_with_self_consumption')]:
        bad=deepcopy(rows);bad[0][key]=value
        with pytest.raises(EvidenceError):generate(base,returns,observed,bad)
