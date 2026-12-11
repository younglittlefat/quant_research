"""Economic invariants: no lookahead, information units, one-day and joint-loss definitions."""
import numpy as np
import pandas as pd
from provider_v2 import features, coloss_score


def sample():
    index=pd.date_range('2020-01-01',periods=150)
    x=np.arange(150)
    price=pd.DataFrame({'a':100*np.exp(.001*x+.008*np.sin(x)), 'b':80*np.exp(.0004*x+.009*np.cos(x))},index=index)
    op=price*(1+.003*np.sin(x)[:,None])
    volume=pd.DataFrame(100000.,index=index,columns=price.columns)
    amount=volume*(price+op)/2
    return price,op,price.copy(),amount,volume


def test_future_rows_do_not_change_past_signals():
    data=sample(); original=features(*data)
    changed=tuple(t.copy() for t in data)
    for t in changed:t.iloc[110:]*=3
    altered=features(*changed)
    for name in original:pd.testing.assert_frame_equal(original[name].iloc[:110],altered[name].iloc[:110])


def test_volume_units_preserve_vwap_and_liquidity_direction():
    p,o,c,a,v=sample(); original=features(p,o,c,a,v); rescaled=features(p,o,c,a*1000,v*1000)
    pd.testing.assert_frame_equal(original['close_vwap'],rescaled['close_vwap'])
    pd.testing.assert_frame_equal(original['liquidity']*1e-3,rescaled['liquidity'])


def test_jackknife_removes_exactly_one_positive_jump():
    p,o,c,a,v=sample();p.loc[:,'a']=100.;p.iloc[100:,0]=120.
    f=features(p,o,c,a,v)
    assert np.isnan(f['jackknife'].iloc[120,0])
    p.iloc[130:,0]=132.;f=features(p,o,c,a,v)
    assert abs(f['jackknife'].iloc[140,0]-1)<1e-12


def test_joint_losses_exclude_self_probability():
    r=pd.DataFrame({'a':[-1,-1,1,1],'b':[-1,1,-1,1],'c':[1,1,-1,-1]})
    got=coloss_score(r)
    assert got.to_dict()=={'a':.125,'b':.25,'c':.125}
