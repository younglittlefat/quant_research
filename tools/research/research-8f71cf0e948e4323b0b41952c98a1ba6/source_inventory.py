from common import *
import pandas as pd
from quant_research.adapters.storage import write_json,file_hash
from quant_research.adapters.central import CentralStore
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
s=CentralStore();prior=Path('D:/quant-research-cleanup/20261002/fire-ten-rounds/quant-research-fire-ten-20261002-08/artifacts/research-sessions/research-31231ff314a84afaa4bb40fb610b9a4b')
refs=[]
for name in ['source-frame-v3.parquet','source-actions-v1.parquet','source-reuse.json','source-components.json','source-semantics.json','source-detail-audit.json','provider-cashcomponents-manifest-v2.json']:
    hint=prior/name;sha=file_hash(hint);p=s.resolve(sha);assert file_hash(p)==sha
    d=OUT/name;d.write_bytes(p.read_bytes());refs.append({'name':name,'sha256':sha,'NAS':str(p),'preserved':str(hint)})
f=pd.read_parquet(OUT/'source-frame-v3.parquet');ev=pd.read_parquet(OUT/'source-actions-v1.parquet')
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));snap=a.context.snapshot('stocks')
print('FRAME COLUMNS',list(f.columns),flush=True)
for n in ['balance_detail','income_detail','cashflow','quotes','margin']:
    q=snap.table(n);print(n,list(q.columns),len(q),flush=True)
write_json(OUT/'source-inventory.json',{'run':RUN,'refs':refs,'source_calls':0,'targets_generated':False,'returns_observed':False,'frame_columns':list(f.columns),'source_identities':a.sources})
