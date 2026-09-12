"""Synthetic account persistence across cohort-specific capital and delay paths."""
import importlib.util
from pathlib import Path
import sys

import pandas as pd
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from trend_history_worker import HistoricalWeightAccount,pack,central_operation
from quant_research.adapters.storage import RunStore
from quant_research.core.experiment import canonical_hash
from quant_research.runner import account_identity,execute_account


def test_policy_adapter_reopens_same_cash_and_delayed_fills_and_rejects_target_change(tmp_path):
    dates=pd.bdate_range('2024-01-02',periods=6)
    quotes=pd.DataFrame({'trade_date':dates,'ts_code':'TEST.SH','open':10.,'close':10.,
        'high':10.2,'low':9.8,'pre_close':10.,'volume_shares':100000.,'valuation_only':False})
    policy={'minimum_order_notional':1000.,'symbol_order':['TEST.SH'],'preserve_odd_lot_residue':True}
    adapter=HistoricalWeightAccount(quotes,[],dates,policy,{'synthetic':'fixture'})
    weights=pd.DataFrame({'TEST.SH':1.},index=dates)
    details={'decisions':dates[:1],'receipt':pd.DataFrame({'formation_date':dates[:1]})}
    store=RunStore(tmp_path/'accounts');observed=[]
    for delay in [1,2]:
        identity=account_identity(adapter,weights,details,cost=1.,delay=delay,withdrawal=False,computation_files={'fixture':'one'})
        _,first=execute_account(adapter,store,store,canonical_hash(identity),identity,weights,details,cost=1.,delay=delay,withdrawal=False)
        _,second=execute_account(adapter,store,store,canonical_hash(identity),identity,weights,details,cost=1.,delay=delay,withdrawal=False)
        assert not first['reused'] and second['reused']
        tables,_=store.load_account(first['account_id'],identity,required=True)
        assert tables['execution_contract'].iloc[0].initial_cash==100000.
        observed.append(tables['fills'].iloc[0].trade_date)
        changed=weights.copy();changed.iloc[0,0]=.5
        with pytest.raises(AssertionError):adapter.audit(tables,changed)
    assert observed==[str(d.date()) for d in dates[1:3]]
    result=pack(store.root,tmp_path/'fixture.zip',{'fixture':'one'})
    assert Path(result['path']).is_file()


def test_central_retry_only_retries_definitely_aborted_deadlocks(monkeypatch):
    from pymysql.err import OperationalError
    monkeypatch.setattr('trend_history_worker.time.sleep',lambda _:None)
    calls=[]
    def eventual():
        calls.append(1)
        if len(calls)<3:raise OperationalError(1213,'aborted deadlock')
        return 'live central lease'
    assert central_operation(eventual)=='live central lease' and len(calls)==3
    def uncertain():raise OperationalError(2013,'connection lost; outcome uncertain')
    with pytest.raises(OperationalError):central_operation(uncertain)
