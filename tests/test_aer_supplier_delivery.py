"""Real information clocks and common risk must survive future-vintage changes."""
from pathlib import Path
import importlib.util

import numpy as np
import pandas as pd


def module():
    path=Path(__file__).resolve().parents[1]/'tools/aer_supplier_delivery_provider.py'
    spec=importlib.util.spec_from_file_location('a200_fixture',path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    return m


def vintage(month,current_x=4.,current_y=.3):
    p=pd.Period(month,'M');x=np.r_[np.arange(-6.,6.),current_x]
    y=np.r_[.4+.1*x[:-1],current_y]
    return pd.DataFrame({'release_month':month,
        'observation_month':[str(x) for x in pd.period_range(p-12,p,freq='M')],
        'new_orders':x+50.,'supplier_delivery':50.-y,
        'available_at':p.to_timestamp(how='end').normalize()+pd.Timedelta(hours=20)})


def test_constant_training_demand_uses_mean_not_arbitrary_extrapolation():
    m=module();f=vintage('2021-03')
    f.loc[:11,'new_orders']=52.;f.loc[:11,'supplier_delivery']=49.
    result=m.delivery_signal(f)
    assert result['predicted_delay']==1. and result['regression_rank']==1
    assert not result['information'] and result['raw_delivery']


def test_future_release_revision_cannot_rewrite_past_targets_and_risk_is_capped():
    m=module();dates=pd.bdate_range('2021-01-04',periods=155)
    codes=list(m.DOMESTIC)+[m.GOLD]
    base=pd.DataFrame(0.,index=dates,columns=codes);base['510300.SH']=.25
    rng=np.random.default_rng(200)
    returns=pd.DataFrame(rng.normal(0,.007,(len(dates),len(codes))),index=dates,columns=codes)
    observed=pd.DataFrame(True,index=dates,columns=codes)
    v=pd.concat([vintage('2021-03'),vintage('2021-06',-2.,2.)],ignore_index=True)
    targets,receipt=m.generate(base,returns,observed,v)
    changed=v.copy();changed.loc[changed.release_month=='2021-06','supplier_delivery']-=3.
    future_returns=returns.copy();future_returns.loc[future_returns.index>'2021-06-30']*=4.
    future,_=m.generate(base,future_returns,observed,changed)
    for role in targets:
        pd.testing.assert_frame_equal(targets[role].loc[:'2021-06-30'],future[role].loc[:'2021-06-30'])
        assert targets[role].min().min()>=0
        assert targets[role].sum(axis=1).le(base.sum(axis=1)+1e-10).all()
        for i,date in enumerate(dates):
            if i<62:continue
            cov=returns.loc[:date].tail(63).cov().to_numpy()
            a=targets[role].loc[date].to_numpy();b=base.loc[date].to_numpy()
            assert a@cov@a<=b@cov@b+1e-12
    assert not targets['information'].equals(targets['raw_delivery'])
    pd.testing.assert_frame_equal(targets['information'].loc[:'2021-03-30'],base.loc[:'2021-03-30'])
    active=receipt[~receipt.warmup_base_fallback]
    assert (active.release_available_at<=active.formation_date+pd.Timedelta(hours=23,minutes=59)).all()
