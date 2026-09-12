from copy import deepcopy
import importlib.util
from pathlib import Path

import pandas as pd
import pytest

spec=importlib.util.spec_from_file_location('trend_open_test',Path(__file__).resolve().parents[1]/'tools/trend_account.py')
engine=importlib.util.module_from_spec(spec);spec.loader.exec_module(engine)


def market():
    days=pd.bdate_range('2024-03-01',periods=5).strftime('%Y-%m-%d').tolist()
    q=pd.DataFrame([{'trade_date':d,'ts_code':s,'open':10.05 if d==days[1] else 10.,
        'close':10.,'pre_close':10.,'high':10.2,'low':9.8,'volume_shares':1e6}
        for d in days for s in ['B.SH','A.SH']])
    return days,q


def test_known_weight_is_sized_at_actual_delayed_open_with_native_minimum_ticket():
    days,q=market()
    def decide(day,portfolio):
        return {'orders':[],'rebalance':day==days[0],
            'target_portfolio':{'target_positions':{'B.SH':{'target_weight':.5},'A.SH':{'target_weight':.005}}}}
    policy={'minimum_order_notional':1000.,'symbol_order':['B.SH','A.SH'],'preserve_odd_lot_residue':True}
    one,_=engine.replay(q,[],days,decide,initial_cash=100000.,open_target_policy=policy)
    two,_=engine.replay(q,[],days,decide,initial_cash=100000.,delay=2,open_target_policy=policy)
    assert one['fills'].requested_quantity.tolist()==[4900]
    assert two['fills'].requested_quantity.tolist()==[5000]
    assert one['fills'].trade_date.tolist()==[days[1]]
    assert two['fills'].trade_date.tolist()==[days[2]]
    # Changing the known weight must be detected even if fills and NAV balance.
    import json
    damaged=deepcopy(one);core=json.loads(damaged['decisions'].loc[0,'result_json'])
    core['target_portfolio']['target_positions']['B.SH']['target_weight']=.6
    damaged['decisions'].loc[0,'result_json']=json.dumps(core)
    with pytest.raises(AssertionError):engine.audit(damaged,q,[],cost=1.,initial_cash=100000.)


def test_open_targets_preserve_split_residue_and_allow_complete_odd_lot_exit():
    days,q=market()
    event={'symbol':'B.SH','kind':'split','ex_date':days[2],'share_ratio':'1.117385865','rounding':'floor_integer'}
    def decide(day,portfolio):
        weight=0. if day>=days[2] else .5
        return {'orders':[],'rebalance':True,'target_portfolio':{'target_positions':{'B.SH':{'target_weight':weight}}}}
    policy={'minimum_order_notional':1000.,'symbol_order':['B.SH','A.SH'],'preserve_odd_lot_residue':True}
    tables,_=engine.replay(q,[event],days,decide,initial_cash=100000.,open_target_policy=policy)
    after_split=tables['positions'].query('trade_date == @days[2] and ts_code == "B.SH"').iloc[0].position_after
    exit_quantity=tables['fills'].query('trade_date == @days[3]').iloc[0].fill_quantity
    assert int(after_split)%100==int(4900*1.117385865)%100
    assert exit_quantity==-after_split
    assert tables['daily_account'].iloc[-1].position_count==0


def test_native_symbol_priority_is_preserved_under_shared_cash_limit():
    days,q=market()
    def decide(day,portfolio):
        return {'orders':[],'rebalance':day==days[0],
            'target_portfolio':{'target_positions':{s:{'target_weight':.5} for s in ['B.SH','A.SH']}}}
    policy={'minimum_order_notional':1000.,'symbol_order':['B.SH','A.SH'],'preserve_odd_lot_residue':True}
    tables,_=engine.replay(q,[],days,decide,initial_cash=10000.,open_target_policy=policy)
    assert tables['fills'].ts_code.tolist()==['B.SH','A.SH']
