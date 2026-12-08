import numpy as np
import pandas as pd
import pytest

from quant_research_signal_runtime.dynamic_etf_round import _formation
from quant_research_signals import dynamic_etf_leaders as rules


@pytest.mark.parametrize('function,params', [
    (rules.leader_noise_gate, {'z': 2}), (rules.strong_entry_balance_hold, {'h': 60}),
    (rules.persistent_leader_breadth, {'b': .5}), (rules.interval_sigma_exit, {'k': 2.5}),
    (rules.linear_path_leaders, {'h': 120})])
@pytest.mark.parametrize('control', [True, False])
def test_formation_causality_universe_and_blinds(function, params, control):
    rng = np.random.default_rng(1994)
    dates = pd.bdate_range('2000-01-03', periods=150)
    price = pd.DataFrame(np.exp(rng.normal(.006, .009, (150, 5)).cumsum(0)),
                         index=dates, columns=list('ABCDE'))
    panels = dict(price=price.copy(), open=price.copy(), close=price.copy(),
                  amount=price*10000, eligible=price.gt(0))
    def form(data):
        return _formation(data, 135, dict(lookback=132, parameters=params), function, frozenset(), control)
    chosen = form(panels)
    assert chosen
    for name, frame in panels.items():
        frame.iloc[136:] = False if name == 'eligible' else np.nan
    assert form(panels) == chosen
    rename = dict(zip(price.columns, 'xzypq'))
    assert form({k:v.iloc[:, ::-1].rename(columns=rename) for k,v in panels.items()}) == {rename[s] for s in chosen}
    assert form({k:v.set_axis(dates+pd.Timedelta(days=740)) for k,v in panels.items()}) == chosen
    panels['eligible'].loc[dates[135], list(chosen)] = False
    assert not (form(panels) & chosen)
    panels['eligible'].iloc[135] = True
    panels['price'].iloc[135] *= .01
    assert not form(panels)


def test_breadth_denominator_excludes_future_listings_but_includes_eligible_losers():
    price = pd.DataFrame({'leader':np.exp(.01*np.arange(121)), 'declining':np.exp(-.02*np.arange(121))})
    for i in range(5):
        price[str(i)] = price['declining']
    eligible = price.columns.to_series().isin(['leader','declining'])
    def select():
        return rules.persistent_leader_breadth(price=price, opens=None, closes=None, amount=None,
            eligible=eligible, prior=frozenset(), control=False, b=.5)
    assert select() == {'leader'}
    eligible['0'] = True
    assert not select()


def test_noise_gate_does_not_refill_with_quieter_second_place():
    x = np.arange(121)
    price = pd.DataFrame({'first':np.exp(.006*x+.3*(x%2)), 'second':np.exp(.004*x+.001*np.sin(x))})
    args = dict(price=price, eligible=price.iloc[-1].gt(0), prior=set(), opens=None, closes=None, amount=None, z=2)
    assert rules.leader_noise_gate(control=True, **args) == {'first'}
    assert not rules.leader_noise_gate(control=False, **args)


def test_exit_uses_last_target_and_pre_interval_volatility():
    x = np.arange(121)
    price = pd.DataFrame({'old':np.exp(.003*x+.004*np.sin(x)), 'leader':np.exp(.006*x)})
    price.loc[117,'old'] *= 1.2
    args = dict(price=price, eligible=price.iloc[-1].gt(0), opens=None, closes=None, amount=None, k=2.5)
    assert not rules.interval_sigma_exit(prior={'old'},control=False,**args)
    assert rules.interval_sigma_exit(prior={'old'},control=True,**args) == {'leader'}
    assert rules.interval_sigma_exit(prior=set(),control=False,**args) == {'leader'}


def test_positive_balance_retains_old_seat_below_fresh_entry_floor():
    rng = np.random.default_rng(634)
    price = pd.DataFrame(np.exp(rng.normal([.0007,.004,.005,.006], .002, (121,4)).cumsum(0)),
                         columns=['retained','x','y','z'])
    moves = price['retained'].diff().gt(0)
    amount = price*0+1
    amount['retained'] = np.where(moves,10.,1.)
    args = dict(price=price,eligible=price.iloc[-1].gt(0),opens=None,closes=None,amount=amount,
                prior={'retained'},h=60)
    assert 1 < price.retained.iloc[-1]/price.retained.iloc[0] < 1.15
    assert rules.strong_entry_balance_hold(control=True,**args) == {'x','y','z'}
    assert rules.strong_entry_balance_hold(control=False,**args) == {'retained','y','z'}


def test_linear_fit_penalizes_volatile_positive_endpoint_on_identical_universe():
    rng = np.random.default_rng(312)
    x = np.arange(121)
    price = pd.DataFrame(np.exp(x[:,None]*np.array([.005,.004,.0035])+
        np.sin(x[:,None]*np.array([np.pi/4,np.pi/6,np.pi/3]))*np.array([.6,.005,.005])+
        rng.normal(0,.0001,(121,3))),columns=['noisy','smooth','other'])
    args = dict(price=price,eligible=price.iloc[-1].gt(0),prior=set(),h=120,opens=None,closes=None,amount=None)
    assert rules.linear_path_leaders(control=True,**args) == {'noisy','smooth'}
    assert rules.linear_path_leaders(control=False,**args) == {'smooth','other'}
