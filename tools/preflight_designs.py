"""Return-blind source and target admission. Writes no candidate returns."""
from pathlib import Path
import time
import pandas as pd
from quant_research.adapters.storage import Snapshot,write_json
from quant_research.adapters.market_inputs import load_stock_market
from quant_research.lanes import etf,stocks
from quant_research.lanes.definitions import ROUNDS,experiments,keys

root=Path(__file__).resolve().parents[1]
out=root/'artifacts/preparation'
out.mkdir(parents=True,exist_ok=True)
receipts={}
start=time.perf_counter()
etf_inputs=etf.build(Snapshot(root/'artifacts/snapshots/etf'))
for lane in ['adaptive_etf_rotation','trend_following']:
    receipts[lane]={}
    for key in keys(lane):
        try:
            t,d,r=etf.targets(etf_inputs,lane,key)
            c,_,_=etf.targets(etf_inputs,lane,key,direction=0)
            receipts[lane][key]={'status':'ready','source_min':int(r.source_qualified.min()),'interventions':int((t.sub(c).abs().sum(axis=1).loc[d]>1e-8).sum()),'targets':int(t.gt(0).sum().sum())}
        except Exception as e: receipts[lane][key]={'status':'failed','error':str(e)}
        print(lane,key,receipts[lane][key],flush=True)
write_json(out/'etf_target_preflight.json',receipts)
print('ETF preparation seconds',time.perf_counter()-start,flush=True)
snapshot=Snapshot(root/'artifacts/snapshots/stocks')
market=load_stock_market(snapshot)
write_json(out/'stock_action_issues.json',market.action_issues)
print('stock action issues',len(market.action_issues),flush=True)
features=stocks.build(snapshot,market.calendar)
features.to_parquet(out/'stock_features.parquet',index=False)
for lane in ['equity_market_neutral','bank_fire_cashflow']:
    receipts[lane]={}
    for key in keys(lane):
        try:
            t,r=stocks.targets(features,lane,key,end='2025-12-31' if lane=='bank_fire_cashflow' else '2026-09-08')
            receipts[lane][key]={'status':'ready','source_min':int(r.source_qualified.min()),'decisions':len(r),'instruments':int(t.ts_code.nunique())}
        except Exception as e: receipts[lane][key]={'status':'failed','error':str(e)}
        print(lane,key,receipts[lane][key],flush=True)
write_json(out/'target_preflight.json',receipts)
