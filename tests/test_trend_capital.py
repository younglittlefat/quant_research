"""Capital changes must reach execution, audit, attribution and cache identity."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quant_research.lanes.adapters import Context
from quant_research.lanes.capital import initial_cash_for, trend_backtest_settings


def module(name):
    path=Path(__file__).resolve().parents[1]/'tools'/(name+'.py')
    spec=importlib.util.spec_from_file_location(name,path)
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result)
    return result


def make_adapter(capital):
    bridge,engine=module('trend_provider'),module('trend_account')
    adapter=bridge.TrendAccount.__new__(bridge.TrendAccount)
    adapter.mode='weights';adapter.engine=engine;adapter.initial_cash=capital
    adapter.sessions=pd.bdate_range('2025-01-06',periods=4)
    adapter.assets=['A'];adapter.events=[]
    adapter.quotes=pd.DataFrame({'trade_date':adapter.sessions,'ts_code':'A',
        'open':10.,'high':11.,'low':9.,'close':10.,'pre_close':10.,'volume_shares':100000.})
    return adapter


def test_trend_default_is_lane_specific_and_historical_cash_is_explicit():
    context=Context('.')
    assert trend_backtest_settings()['initial_cash']==100000.
    assert context.capital_for('trend_following')==100000.
    assert context.capital_for('adaptive_etf_rotation')==50000.
    assert Context('.',initial_cash=10000.).capital_for('trend_following')==10000.
    for invalid in [0,-1,float('nan'),float('inf')]:
        with pytest.raises(ValueError):initial_cash_for('trend_following',invalid)


def test_capital_reaches_lots_minimum_fees_and_independent_audit():
    books={}
    for capital in [10000.,100000.]:
        adapter=make_adapter(capital)
        targets=pd.DataFrame(.5,index=adapter.sessions,columns=adapter.assets)
        books[capital],audit=adapter.replay(targets,{'decisions':adapter.sessions[:1]},cost=1.,delay=1,
            withdrawal=False,account_id='test')
        assert audit['status']=='passed'
        assert books[capital]['execution_contract'].iloc[0].initial_cash==capital
    small,large=books[10000.],books[100000.]
    assert small['fills'].iloc[0].fill_quantity==500
    assert large['fills'].iloc[0].fill_quantity==5000
    assert small['fills'].iloc[0].cost==5.
    assert large['fills'].iloc[0].cost==pytest.approx(5000*10.005*.0003)
    assert not np.isclose(large['daily_account'].iloc[-1].reported_nav,10*small['daily_account'].iloc[-1].reported_nav)
    large['execution_contract'].loc[0,'initial_cash']=10000.
    with pytest.raises(AssertionError):
        make_adapter(100000.).audit(large,pd.DataFrame(.5,index=make_adapter(100000.).sessions,columns=['A']))


def test_higher_capital_changes_executable_targets_without_changing_weights():
    quantities=[]
    for capital in [10000.,100000.]:
        adapter=make_adapter(capital)
        targets=pd.DataFrame(.05,index=adapter.sessions,columns=adapter.assets)
        tables,_=adapter.replay(targets,{'decisions':adapter.sessions[:1]},cost=1.,delay=2,
            withdrawal=False,account_id='test')
        quantities.append(tables['fills'].fill_quantity.sum())
    assert quantities==[0,500]


def test_pnl_attribution_starts_from_the_frozen_account_capital():
    adapter=make_adapter(100000.)
    targets=pd.DataFrame(.5,index=adapter.sessions,columns=adapter.assets)
    tables,_=adapter.replay(targets,{'decisions':adapter.sessions[:1]},cost=1.,delay=1,
        withdrawal=False,account_id='test')
    review=module('trend_review')
    details,_=review.attribute(tables)
    assert details['total_pnl_cny']==pytest.approx(tables['daily_account'].iloc[-1].reported_nav-100000.)
