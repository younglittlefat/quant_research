"""Runs only the new installed framework, comparing every native account table."""
from pathlib import Path
import time
import numpy as np
import pandas as pd
from quant_research.adapters.storage import Snapshot,RunStore,read_json,write_json
from quant_research.adapters.market_inputs import load_fire_market
from quant_research.lanes.etf import actions
from quant_research.markets import cash_account,etf_account
from quant_research.markets.book import TargetPolicy
from quant_research.core.audit import audit_cash_account,audit_etf_account
from quant_research.core.source_audit import cash_sources,etf_sources

root=Path(__file__).resolve().parents[1];references=root/'artifacts/legacy/references'
old=read_json(references/'manifest.json');store=RunStore(root/'artifacts/verification/native_parity')
receipts=[]
def compare(name,result):
    checked=[]
    for key,entry in old['accounts'][name].items():
        a=pd.read_parquet(references/entry['file']);b=result[key].copy()
        # Labels differ by design; economic columns must remain identical.
        ignored={'item_id','reason','target_id'}
        columns=[c for c in a if c not in ignored]
        if 'split_ratio' in b:b['split_ratio']=b.split_ratio.astype('string')
        sort=[c for c in ['trade_date','formation','ts_code','event_id','phase','acquired'] if c in columns]
        left=a[columns].sort_values(sort,kind='stable').reset_index(drop=True) if sort else a[columns]
        right=b[columns].sort_values(sort,kind='stable').reset_index(drop=True) if sort else b[columns]
        pd.testing.assert_frame_equal(left,right,check_dtype=False,check_exact=False,atol=1e-8,rtol=1e-12)
        checked.append({'table':key,'rows':len(a),'columns':columns})
    receipts.append({'account':name,'status':'passed','tolerance_cny':1e-8,'relative_tolerance':1e-12,'tables':checked})
    print(name,'native parity passed',flush=True)
    write_json(store.root/'parity.json',receipts)
s=Snapshot(root/'artifacts/snapshots/etf')
t=s.table('base_targets').set_index('trade_date');t.index=pd.to_datetime(t.index)
q=s.table('base_quotes').copy();q.trade_date=pd.to_datetime(q.trade_date)
quotes={n:q.pivot(index='trade_date',columns='ts_code',values=n).reindex(index=t.index,columns=t.columns) for n in ['open','close','pre_close','volume']}
div,split,basis=actions(s,list(t.columns),base=True)
div=div[pd.to_datetime(div.record_date,format='mixed').isin(t.index)];split=[e for e in split if pd.Timestamp(e['record_date']) in t.index and pd.Timestamp(e['effective_date']) in t.index]
for cost in [5,20]:
    r=etf_account.replay_account(t,quotes,dividends=div,split_events=split,dividend_share_actions=basis,item_id='BASE',cost_bps=cost,target_event_dates=t.index)
    compare('aer_base_cost'+str(cost),r)
    audit=audit_etf_account(r,t,quotes,initial_cash=50000.);audit['sources']=etf_sources(r,div,split,basis)
    for f in r.values():
        if isinstance(f,pd.DataFrame) and 'split_ratio' in f:f['split_ratio']=f.split_ratio.astype('string')
    if not store.load_account('aer_base_cost'+str(cost)):store.save_account('aer_base_cost'+str(cost),r,{'snapshot':s.identity},audit)
s=Snapshot(root/'artifacts/snapshots/fire');market=load_fire_market(s)
base=s.table('base_targets.parquet').rename(columns={'formation':'formation_date'})
base.formation_date=pd.to_datetime(base.formation_date)
class DeployedBasePolicy:
    slot_limit=100000
    def __init__(self,base):
        self.groups={d:g.set_index('ts_code').target_weight.to_dict() for d,g in base.groupby('formation_date')}
        self.dates=sorted(self.groups)
    def requests(self,formation,day,quantities):
        date=max(d for d in self.dates if d<=formation)
        targets=self.groups[date]
        return {c:{'target_weight':targets.get(c,0.),'reason':'exact_base_daily_target','priority':-targets.get(c,0.)} for c in set(quantities)|set(targets)}
    def on_fill(self,code,day,filled,quantity):pass
for start,label in [('20190102','full'),('20220104','study')]:
    for withdrawal in [False,True]:
        name=f'fire_base_{label}_'+('withdrawal' if withdrawal else 'investment')
        r=cash_account.replay(market,DeployedBasePolicy(base),start=start,end='20251231',withdrawal=withdrawal)
        compare(name,r)
        audit=audit_cash_account(r,initial_cash=50000.);audit['sources']=cash_sources(r,market)
        if not store.load_account(name):store.save_account(name,r,{'snapshot':s.identity},audit)
