import numpy as np
import pandas as pd
import pytest

from quant_research_signal_runtime.dynamic_etf_round import _formation
from quant_research_signals import dynamic_etf_event_regime as events


@pytest.mark.parametrize('fn,params,lookback', [
    (events.daily_channel_exit, {'w':40}, 60),
    (events.positive_blocks, {'h':20}, 66),
    (events.quadratic_leader, {'w':120}, 132),
    (events.gain_share_leader, {'w':60}, 66),
    (events.decorrelated_pair, {'c':.50}, 120)])
def test_all_worlds_and_window_equivalence(fn, params, lookback):
    rng = np.random.default_rng(93)
    prices = pd.DataFrame(np.exp(rng.normal(.003,.009,(151,6)).cumsum(axis=0)),
                          index=pd.bdate_range('2002-01-01', periods=151))
    e = prices.gt(0)
    e.iloc[143:, 2] = False
    panels = dict(price=prices, open=prices, close=prices, amount=prices, eligible=e)
    names = {col:f'x{col}' for col in prices}
    blind = {k:v.iloc[:,::-1].rename(columns=names) for k,v in panels.items()}
    shifted = {k:v.set_axis(v.index+pd.Timedelta(days=863)) for k,v in panels.items()}
    rule = dict(parameters=params, lookback=lookback)
    for direct in (True,False):
        prior = frozenset()
        for i in range(138,150):
            main = _formation(panels,i,rule,fn,prior,direct)
            keep = e.iloc[i] | e.columns.isin(prior)
            old = prices.iloc[i-lookback:i+1,keep.to_numpy()]
            assert main == fn(price=old,eligible=e.iloc[i][keep],prior=prior,control=direct,**params)
            past = {k:v.iloc[:i+1] for k,v in panels.items()}
            assert _formation(past,i,rule,fn,prior,direct,truncated=True) == main
            assert _formation(shifted,i,rule,fn,prior,direct) == main
            assert _formation(blind,i,rule,fn,{names[s] for s in prior},direct) == {names[s] for s in main}
            changed = prices.copy()
            changed.iloc[i+1:] *= .001
            assert _formation(dict(panels,price=changed),i,rule,fn,prior,direct) == main
            prior = main
        base = _formation(panels,149,rule,fn,frozenset(),direct)
        changed = prices.copy()
        changed.loc[changed.index[149],list(base)] *= .001
        assert base and _formation(dict(panels,price=changed),149,rule,fn,frozenset(),direct) != base


def test_channel_exit():
    price = pd.DataFrame({'old':np.linspace(1,3,61),'new':np.linspace(1,1.1,61)})
    def select(control=False, departed=False):
        return events.daily_channel_exit(price=price,eligible=pd.Series({'old':not departed,'new':True}),
                                         prior=frozenset(['old']),control=control,w=40)
    price.loc[60,'old'] = price.old.iloc[20:60].min()
    assert select() == {'old'}
    price.loc[60,'old'] -= .001
    assert select() == {'new'} and select(True) == {'old'}
    price.loc[30,'old'] = np.nan
    assert select() == {'old'} and select(departed=True) == {'new'}


def test_flat_block():
    price = pd.DataFrame({'a':np.interp(np.arange(61),[0,20,40,60],[1,2,2,4])})
    def seats(control):
        return events.positive_blocks(price=price, eligible=price.iloc[-1].gt(0), h=20, control=control)
    assert not seats(False) and seats(True) == {'a'}


def test_exact_shapes():
    j = np.arange(121)
    prices = pd.DataFrame({'curve':np.exp(.0001*j*j+.002*j), 'steady':np.exp(.001*j), 'flat':np.ones(121)})
    assert events.curvature(prices)['curve'] == pytest.approx(.0001,abs=1e-16)
    assert abs(events.curvature(prices)['steady']) < 1e-17
    share = events.gain_share(prices)
    assert share['steady'] == 1 and np.isnan(share['flat'])


def test_second_seat_at_boundary_and_single_fallback():
    rng = np.random.default_rng(15)
    x = rng.normal(0,.001,120)
    p = np.exp(pd.DataFrame({'anchor':np.r_[0,(x+.02).cumsum()],
                            'second':np.r_[0,(x*.4+.01+rng.normal(0,.001,120)).cumsum()]}))
    def seats(c):
        return events.decorrelated_pair(price=p,eligible=p.iloc[-1].gt(0),control=False,c=c)
    tail = p.tail(21)
    corr = np.corrcoef(np.log(tail/tail.shift()).iloc[1:].to_numpy().T)[0,1]
    assert seats(corr) == {'anchor','second'}
    assert seats(np.nextafter(corr,-np.inf)) == {'anchor'}
    p['second'] = 1.
    assert seats(.50) == {'anchor'}
