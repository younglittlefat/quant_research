import numpy as np
import pandas as pd
import pytest

from ops.backtest_service.dynamic_etf_round import variant_grid
from quant_research_signal_runtime.dynamic_etf_round import _formation
from quant_research_signals import dynamic_etf_continuation as signals


def market():
    rng = np.random.default_rng(1827)
    days = pd.bdate_range('2010-01-01', periods=150)
    raw = rng.normal(.004,.01,(150,5))
    price = pd.DataFrame(np.exp(raw.cumsum(axis=0)),index=days,columns=list('ABCDE'))
    price.iloc[140] = price.iloc[:140].max()*np.linspace(1.08,1.12,5)
    return dict(price=price, close=price, open=price*np.exp(-abs(raw)),
                amount=price*10000,eligible=price.gt(0))


@pytest.mark.parametrize('function,param,history', [
    (signals.pressure_rank_buffer,dict(b=20),20),
    (signals.volume_balance_hold,dict(h=60),66),
    (signals.weakest_trend_block,dict(h=40),132),
    (signals.post_decline_response,dict(h=5),126),
    (signals.high_breakout_channel,dict(d=40),120)])
@pytest.mark.parametrize('control',[True,False])
def test_formation_invariants(function,param,history,control):
    panels = market()
    rule = dict(parameters=param,lookback=history)
    prior = frozenset('A')
    def select(frames, previous=prior):
        return _formation(frames,140,rule,function,previous,control)
    chosen = select(panels)
    assert chosen
    changed = {k:v.copy() for k,v in panels.items()}
    for k,v in changed.items():
        v.iloc[141:] = False if k=='eligible' else 0.
    assert select(changed)==chosen
    # The current listing mask applies even to earlier targets.
    panels['eligible'].iloc[140] = False
    assert not select(panels)
    panels['eligible'].iloc[140] = panels['eligible'].columns.isin(chosen)
    assert select(panels)==chosen
    for k in ('price','open','close','amount'):
        panels[k].loc[:,~panels[k].columns.isin(chosen)] *= 1000
    assert select(panels)==chosen
    rename = dict(zip('ABCDE','rqpts'))
    blind = {k:v.iloc[:,::-1].rename(columns=rename) for k,v in panels.items()}
    assert select(blind,{rename[s] for s in prior})=={rename[s] for s in chosen}
    translated = {k:v.set_axis(v.index+pd.Timedelta(days=863)) for k,v in panels.items()}
    assert select(translated)==chosen


def test_exclusion_refills_seat_and_propagates_new_state():
    panels = market()
    dates = panels['price'].index[132:136]
    observed = []
    def choose(*,price,eligible,prior,**kwargs):
        assert 'A' not in price and 'A' not in eligible
        observed.append(prior)
        return prior or frozenset('B')
    grid = variant_grid(panels,dates,dict(step=1,lookback=20,changes_only=True),
                        choose,{},excluded_symbol='A')
    assert observed==[frozenset(),frozenset('B'),frozenset('B')]
    assert grid=={str(dates[0].date()):{'B':1.}}
