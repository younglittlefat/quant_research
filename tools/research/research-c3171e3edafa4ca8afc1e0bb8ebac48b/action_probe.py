"""Read native corporate action timing fields before candidate design."""
from pathlib import Path
import importlib.util
import pandas as pd
import json

ROOT=Path(__file__).resolve().parents[3]
src=ROOT/'tools/research/research-a2b3ce51afa64d5fb07862f1c71af783/study.py'
spec=importlib.util.spec_from_file_location('fire55_study',src)
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
a=p.FIRERound6(p.Context(p.SNAPSHOTS,initial_cash=1e6))
acts=pd.DataFrame(a.market.actions).drop_duplicates('event_id').copy()
for c in acts.columns:
    if 'date' in c: acts[c]=pd.to_datetime(acts[c],errors='coerce')
days=pd.DatetimeIndex(a.market.calendar[(a.market.calendar>='2022-01-04')&(a.market.calendar<='2025-12-31')][::60])
out={'columns':acts.columns.tolist(),'events':len(acts),'samples':{},'formation_days':[str(x.date()) for x in days]}
for day in days:
    known=acts.copy()
    if 'ann_date' in known: known=known[known.ann_date.lt(day)]
    future=known[known.pay_date.ge(day)&known.pay_date.lt(day+pd.Timedelta(days=90))&known.cash_per_share.gt(0)]
    out['samples'][str(day.date())]={'known_future_paid_count':len(future),'known_future_codes':int(future.ts_code.nunique())}
path=ROOT/'artifacts/research-sessions/research-c3171e3edafa4ca8afc1e0bb8ebac48b/action-probe.json'
path.write_text(json.dumps(out,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
print(out)
