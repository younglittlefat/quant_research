from pathlib import Path
import pandas as pd
from quant_research.adapters.storage import Snapshot,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
ROOT=Path('D:/git/quant-research-aer-ten-20261001-05'); RUN='research-d7b0812e5f544f8b8b2f8082bfcf3264'; ART=ROOT/'artifacts/research-sessions'/RUN
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);m=l.mandate(l.status()['state'])
market=Path('D:/git/quant-research/artifacts/aer-capacity-input-source-v1/inputs/market150')
r=pd.read_parquet(market/'return-library44.parquet');o=pd.read_parquet(market/'observed-components44.parquet')
r=r[(r.trade_date>='2021-07-01')&(r.trade_date<='2023-12-29')];o=o[(o.trade_date>='2021-07-01')&(o.trade_date<='2023-12-29')]
with Snapshot.reuse_scope():q=Snapshot(m['benchmarks']['deployed']['config']['snapshot_root']).table('etf_quotes')
q=q[(q.trade_date>='2021-07-01')&(q.trade_date<='2023-12-29')]
rows={}
for c in m['constraints']['assets']:
 x=q[q.ts_code==c]
 rows[c]={'returns_missing':int(r[c].isna().sum()),'observed_false':int((~o[c].astype(bool)).sum()),'quotes':int(len(x)),'eligible':int(x.eligible.sum()),'raw_open_missing':int(x.raw_open.isna().sum()),'min_raw_open_cny':float(x.raw_open.min()) if len(x) else None,'family':str(x.family.iloc[-1]) if len(x) else None}
write_json(ART/'source-inventory.json',{'rows':rows,'return_dates':[str(r.trade_date.min()),str(r.trade_date.max())],'sessions':len(r),'source':str(market),'candidate_targets_computed':False,'candidate_returns_computed':False})
for c,v in rows.items():print(c,v)
