from common import *
import json,pandas as pd,numpy as np

def candidate_group_check(prepared,tables,kind,delay):
 P=provider();rr=prepared['details']['receipt'];t=prepared['targets'];focus=P.FOCUS[kind];ready=rr.loc[rr.risk_ready].copy();dates=pd.DatetimeIndex(ready.formation_date);o=tables['order_ledger'].copy();h=tables['holding_ledger'].copy();o.signal_date=pd.to_datetime(o.signal_date);h.trade_date=pd.to_datetime(h.trade_date)
 if kind==P.KINDS[0]:
  ready=ready.loc[ready.raw_vs_base_l1.fillna(0).gt(1e-12)&ready.domestic_budget.gt(0)];dates=pd.DatetimeIndex(ready.formation_date)
 buys=o.loc[o.signal_date.isin(dates)&o.filled_shares.gt(0)&o.ts_code.isin(focus)];mapped=[t.index[j+delay] for j in t.index.get_indexer(dates) if j>=0 and j+delay<len(t)];held=h.loc[h.trade_date.isin(mapped)&h.ts_code.isin(focus)&h.shares.gt(0)&h.market_value_cny.gt(1e-8)];dominant=held.sort_values(['trade_date','market_value_cny','ts_code'],ascending=[True,False,True]).drop_duplicates('trade_date').ts_code;switches=int(max(0,dominant.ne(dominant.shift()).sum()-1));by={c:{'source_ready_new_buys':int(buys.ts_code.eq(c).sum()),'source_ready_positive_holding_days':int(held.loc[held.ts_code.eq(c),'trade_date'].nunique())} for c in focus};multi=int(held.groupby('trade_date').ts_code.nunique().ge(2).sum());rawbaskets=ready.selected.fillna('').astype(str);rawswitches=int(max(0,rawbaskets.ne(rawbaskets.shift()).sum()-1))
 if kind==P.KINDS[0]:
  maps=[]
  for z in ready.raw_weights:
   w=json.loads(z);budget=sum(w.get(c,0.) for c in focus);maps.append(json.dumps({c:round(w.get(c,0.)/budget,12) for c in focus},sort_keys=True))
  rawchange=len(set(maps));passed=len(dates)>0 and len(buys)>0 and held.trade_date.nunique()>0 and len(held.ts_code.unique())>=2 and multi>0 and rawchange>1
 else:rawchange=rawswitches;passed=all(x['source_ready_new_buys']>0 and x['source_ready_positive_holding_days']>0 for x in by.values()) and switches>0 and rawswitches>0
 return {'passed':bool(passed),'kind':kind,'native_delay':delay,'active_source_ready_formation_days':len(dates),'new_buy_orders':len(buys),'positive_holding_dates':int(held.trade_date.nunique()),'actual_distinct_assets':sorted(held.ts_code.unique()),'multi_asset_holding_dates':multi,'source_ready_dominant_switches':switches,'raw_selection_switches':rawswitches,'domestic_normalized_raw_maps_or_selection_changes':rawchange,'by_asset':by,'scope':'Predeclared candidate economic group only; signed buys>0, ready formation plus native delay mapped holdings. DOM uses only positive budget and raw!=Base. Not an independent intervention/power count.'}
