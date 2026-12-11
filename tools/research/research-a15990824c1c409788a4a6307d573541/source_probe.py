from common import *
import pandas as pd
from quant_research.adapters.storage import Snapshot
s=Snapshot(read_json(OUT/'mandate.json')['benchmarks']['research_base']['config']['snapshot_root']+'/stocks')
print('entries',list(s.manifest['entries']))
for n in ['quotes','quote_supplement']:
 if n not in s.manifest['entries']:continue
 t=s.table(n);print(n,len(t),list(t.columns),str(t.trade_date.min()),str(t.trade_date.max()),t.head(1).to_dict('records'))
f=s.table('formation_features');print('formed ranges',f.formation_date.min(),f.formation_date.max())
p=SETUP/'history/EMN51-research-item-contracts.json';o=read_json(p)
print('EMN51-formulas',[(i['item_id'],i['formula']) for i in o['body']['items']])
print('sourceRef',session.reference(p))
for n in ['cashflow','income_detail','balance_detail']:
 t=s.table(n);an=t[t.end_date.astype(str).str.endswith('1231')];print(n,'annual',len(an),'min/max',an.end_date.min(),an.end_date.max(),'nulls',an.isna().mean().to_dict())
freeze(OUT/'source-probe.json',{'snapshot_identity':s.identity,'entries':s.manifest['entries'],'history_source_ref':session.reference(p),'returns_inspected':False})
