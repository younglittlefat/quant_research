from pathlib import Path
import json
import pandas as pd
from quant_research.adapters.storage import read_json,write_json,Snapshot
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN='research-a106f68803e04539a94e9e67f2021f95';ART=ROOT/'artifacts/research-sessions'/RUN
s=read_json(ART/'source-check.json');m=read_json(ART/'contract.json')
r=pd.read_parquet(s['returns']['path']).set_index('trade_date');o=pd.read_parquet(s['observed']['path']).set_index('trade_date')
q=Snapshot(m['benchmarks']['deployed']['config']['snapshot_root']).table('etf_quotes')
rows={}
for code in ['159980.SZ','515210.SH','515220.SH','511260.SH','511010.SH','159919.SZ','510880.SH','512200.SH','512800.SH','512480.SH','512170.SH','159928.SZ']:
 x=r.loc['2021-07-01':'2023-12-29',code];px=q[(q.ts_code==code)&(q.trade_date>='2021-07-01')&(q.trade_date<='2023-12-29')]
 print(code, int(x.isna().sum()), len(px), int((px.raw_open<=0).sum()), int((px.raw_close<=0).sum()))
 assert x.notna().all() and x.gt(-1).all() and px.raw_open.gt(0).all() and px.raw_close.gt(0).all()
 rows[code]={'returns_min':float(x.min()),'returns_max':float(x.max()),'raw_open_min_cny':float(px.raw_open.min()),'raw_open_max_cny':float(px.raw_open.max()),'raw_close_min_cny':float(px.raw_close.min()),'return_sessions':len(x),'risk63_first_possible':str(x.index[62].date()),'raw_quotes':len(px)}
write_json(ART/'source-units-window.json',{'source_ref':session.reference(ART/'source-check.json'),'rows':rows,'returns_unit':'daily decimal total returns from retained corporate-action-aware library, not percent','quotes_unit':'CNY per share; raw open for T+1/T+2 execution and 100-share lot','missing_policy':'never fill selected missing observations; require full 63 valid rows and all active Base carriers observed; otherwise actual Base warmup','clock':'formation T close with prefix <=T; no candidate target or account has been computed','vintage':'retained revised source, first publication vintage and precise opening depth uncertified'})
print(json.dumps(rows))
