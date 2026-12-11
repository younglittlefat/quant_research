import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import numpy as np
import pandas as pd
from study_v3 import usable_financial_mask,price_statistics,pool_for,targets

def test_financial_age_announcement_boundary():
    day=pd.Timestamp('2025-07-03')
    f=pd.DataFrame({'formation_date':[day]*5,'end_date':[day-pd.Timedelta(days=n) for n in [550,551,0,-1,100]],'available_at':[day,day,day,day,day+pd.Timedelta(days=1)]})
    assert usable_financial_mask(f).tolist()==[True,False,True,False,False]

def test_price_window_excludes_recent_twenty_sessions():
    idx=pd.date_range('2020-01-01',periods=150);prev=pd.DataFrame(100.,index=idx,columns=['x']);opening=prev.copy();close=prev*1.01
    x=price_statistics(close,prev,opening)
    assert np.isclose(x['parent_persistent_momentum'].iloc[-1,0],1.01**100-1)
    changed=close.copy();changed.iloc[-20:]=prev.iloc[-20:]*2
    y=price_statistics(changed,prev,opening)
    assert np.isclose(x['persistent_momentum'].iloc[-1,0],y['persistent_momentum'].iloc[-1,0])

def test_price_future_suffix_cannot_affect_earlier_signal():
    idx=pd.date_range('2020-01-01',periods=180);p=pd.DataFrame(100.,index=idx,columns=['x']);c=p*1.01;o=p*.999
    x=price_statistics(c,p,o);c.iloc[150:]*=2;o.iloc[150:]*=1.5;y=price_statistics(c,p,o)
    for k in x:pd.testing.assert_frame_equal(x[k].iloc[:150],y[k].iloc[:150])

def test_price_missing_window_never_zero_filled():
    idx=pd.date_range('2020-01-01',periods=150);p=pd.DataFrame(100.,index=idx,columns=['x']);c=p*1.01;o=p.copy();c.iloc[-40]=np.nan
    x=price_statistics(c,p,o)
    assert np.isnan(x['persistent_momentum'].iloc[-1,0])
    assert np.isfinite(x['overnight_absorption'].iloc[-1,0])

def _pool(key):
    n=240
    return pd.DataFrame({'ts_code':[str(i) for i in range(n)],'industry':[str(i//30) for i in range(n)],key:np.arange(n,dtype=float),'parent_'+key:np.arange(n,dtype=float),'circ_mv':1e6,'adv20':2e7,'beta120':1.,'vol120':.2,'n_income':[1.]*120+[-1.]*120,'n_cashflow_act':1.,'intraday20':[1.]*120+[-1.]*120})

def test_financial_gate_removed_only_for_parent():
    f=_pool('solvent_tangible');f.loc[0,'solvent_tangible']=np.nan
    for direction in [1,0,-1]:
        p=pool_for(f,'solvent_tangible',direction);assert p.n_income.gt(0).all();assert '0' not in set(p.ts_code)
    p=pool_for(f,'solvent_tangible',2);assert p.n_income.lt(0).any();assert '0' not in set(p.ts_code)

def test_intraday_gate_controls_share_sources():
    f=_pool('overnight_absorption');f.loc[1,'parent_overnight_absorption']=np.nan
    for direction in [1,0,-1]:
        p=pool_for(f,'overnight_absorption',direction);assert p.intraday20.gt(0).all();assert '1' not in set(p.ts_code)
    p=pool_for(f,'overnight_absorption',2);assert p.intraday20.lt(0).any();assert '1' not in set(p.ts_code)


def test_small_industry_allows_full_independent_matching():
    from types import SimpleNamespace
    key='net_cash_yield'; day=pd.Timestamp('2024-03-25')
    f=_pool(key).iloc[:100].copy()
    f['industry']=[str(i//14) for i in range(98)]+['small','small']
    f['formation_date']=day;f['source_ann_date']=day-pd.Timedelta(days=5);f['available_at']=day
    a=SimpleNamespace(features=f)
    selected={}
    for role,direction in [('candidate',1),('matched',0),('reverse',-1),('parent',2)]:
        t,d=targets(a,key,direction)
        assert len(t)==50 and np.isclose(t.target_weight.sum(),1.)
        assert t.groupby('industry').size().max()<=7
        assert t[t.industry.eq('small')].shape[0]==1
        selected[role]=set(t.ts_code)
    assert selected['candidate'].isdisjoint(selected['matched'])
    assert len(selected['candidate']|selected['matched'])==100


def test_singleton_industry_cannot_claim_independent_match():
    key='net_cash_yield'; f=_pool(key)
    f.loc[0,'industry']='singleton'
    for direction in [1,0,-1,2]:
        p=pool_for(f,key,direction)
        assert '0' not in set(p.ts_code)
        assert p.groupby('industry').size().min()>=2