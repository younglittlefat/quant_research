from copy import deepcopy
import numpy as np
import pandas as pd
from aer_treasury_auction_provider import generate,BOND


def inputs():
    dates=pd.bdate_range('2023-01-02',periods=100);columns=[BOND,'510300.SH']
    base=pd.DataFrame(np.tile([.6,.4],(100,1)),index=dates,columns=columns)
    phase=np.arange(100);r=np.sin(phase*.4)*.008
    returns=pd.DataFrame(np.c_[r,-r*.9+np.cos(phase*.3)*.001],index=dates,columns=columns)
    observed=pd.DataFrame(True,index=dates,columns=columns)
    queries=pd.DataFrame([{'formation_date':d,'known':i+2<100,'reason':'published_initial_schedule' if i+2<100 else 'source_calendar_horizon_end',
        'event_date':dates[i+2].strftime('%Y-%m-%d') if i+2<100 else None,'event_ids':['event'] if i%4==0 else []} for i,d in enumerate(dates)]).set_index('formation_date')
    return base,returns,observed,queries


def test_future_prices_and_publications_do_not_change_earlier_targets_and_risk_is_capped():
    b,r,o,q=inputs();a,receipt=generate(b,r,o,q)
    changed=r.copy();changed.iloc[90:]*=1000
    future=q.copy(deep=True);future.loc[future.index[90:],'known']=False
    later,_=generate(b,changed,o,future)
    for role in a:
        pd.testing.assert_frame_equal(a[role].iloc[:90],later[role].iloc[:90])
        pd.testing.assert_frame_equal(a[role].iloc[:62],b.iloc[:62])
        valid=receipt[role+'_exante_vol'].notna()
        assert (receipt.loc[valid,role+'_exante_vol']<=receipt.loc[valid,'base_exante_vol']+1e-12).all()
        assert (a[role].sum(axis=1)<=b.sum(axis=1)+1e-12).all()


def test_unknown_source_forces_both_roles_to_base_and_control_keeps_its_own_exposure():
    b,r,o,q=inputs();q.loc[q.index[70],'known']=False
    a,receipt=generate(b,r,o,q)
    for role in a:pd.testing.assert_series_equal(a[role].loc[b.index[70]],b.loc[b.index[70]])
    # With an all-bond Base, distinct date signals must remain distinct under
    # a shared upper risk limit. A minimum-of-both-volatilities cap erases them.
    b.loc[:,:]=[1.,0.];a,receipt=generate(b,r,o,q)
    different=receipt.information_reduction.ne(receipt.fixed_weekday_reduction)&~receipt.warmup_base_fallback
    assert different.any()
    for i in receipt.index[different]:
        d=receipt.loc[i,'formation_date'];assert {a[role].loc[d,BOND] for role in a}=={.5,1.}
