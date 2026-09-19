from types import SimpleNamespace
import numpy as np
import pandas as pd

from quant_research.lanes.fire_complements import FIRERound6
from quant_research.markets.book import CashMarket


def test_union_adds_all_absent_carriers_without_changing_native_history(monkeypatch):
    days=pd.to_datetime(['2022-01-03','2022-01-04','2022-01-05'])
    fields=('open','close','pre_close','volume','adv20','up_limit','down_limit')
    old=CashMarket(days,['old','511010.SH','511260.SH'],{'old'},
        {f:np.full((3,3),10.) for f in fields},[],[],set(),{}, {})
    new_event={'ts_code':'new','event_id':'actual-new-event'}
    stock=CashMarket(days[1:],['old','new'],{'old','new'},
        {f:np.array([[999.,20.],[999.,21.]]) for f in fields},
        [{'ts_code':'old','event_id':'conflicting-unused-copy'},new_event],[],{(days[1],'new')},{},{})
    monkeypatch.setattr('quant_research.lanes.fire_complements.load_stock_market',lambda _:stock)
    class Context:
        def __init__(self): self.cache={'native_fire_market':old}
        def capital_for(self,_): return 1_000_000.
        def snapshot(self,name): return SimpleNamespace(identity=name)
        def get(self,key,fn):
            if key not in self.cache:self.cache[key]=fn()
            return self.cache[key]
    adapter=FIRERound6(Context(),start='2022-01-04',end='2022-01-05')
    assert adapter.market.codes==['old','511010.SH','511260.SH','new']
    for field in fields:
        np.testing.assert_array_equal(adapter.market.arrays[field][:,:3],old.arrays[field])
    assert np.isnan(adapter.market.quote(days[0],'new')['close'])
    assert adapter.market.quote(days[1],'new')['close']==20.
    assert adapter.market.actions==[new_event]
    assert (days[1],'new') in adapter.market.suspensions
