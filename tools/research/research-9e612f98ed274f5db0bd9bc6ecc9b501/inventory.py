from common import *
import pandas as pd
from quant_research.adapters.storage import write_json,file_hash,read_json
from quant_research.adapters.central import CentralStore
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
s=CentralStore();prior=Path('D:/quant-research-cleanup/20261002/fire-ten-rounds/quant-research-fire-ten-20261002-09/artifacts/research-sessions/research-8f71cf0e948e4323b0b41952c98a1ba6');refs=[]
for name in ['source-frame-v4.parquet','source-actions-v1.parquet','cash76-annual.parquet','source-reuse.json','source-components.json','source-semantics.json','source-detail-audit.json','provider-cashcomponents-manifest-v2.json','documentation/cashflow44.html']:
    hint=prior/name;sha=file_hash(hint);p=s.resolve(sha);assert file_hash(p)==sha
    d=OUT/name;d.parent.mkdir(parents=True,exist_ok=True);d.write_bytes(p.read_bytes());refs.append({'name':name,'sha256':sha,'NAS':str(p),'preserved':str(hint)})
f=pd.read_parquet(OUT/'source-frame-v4.parquet');annual=pd.read_parquet(OUT/'cash76-annual.parquet');a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));snap=a.context.snapshot('stocks')
print('FRAME',list(f.columns),flush=True);print('ANNUAL',list(annual.columns),flush=True)
for n in ['balance_detail','income_detail','cashflow','quotes','margin']:
    q=snap.table(n);print(n,list(q.columns),len(q),flush=True)
write_json(OUT/'source-inventory.json',{'run':RUN,'refs':refs,'source_calls':0,'targets_generated':False,'returns_observed':False,'frame_columns':list(f.columns),'source_identities':a.sources})
h=read_json(OUT/'history.json');seen=set();originals=[]
def walk(x):
    if isinstance(x,dict):
        if x.get('sha256') and x.get('path'):
            sha=x['sha256']
            if sha not in seen:
                seen.add(sha);p=s.resolve(sha);assert file_hash(p)==sha;d=OUT/'history/previous/refs'/sha/Path(x['path']).name;d.parent.mkdir(parents=True,exist_ok=True);d.write_bytes(p.read_bytes());originals.append({'original':x,'restored':str(d)})
        else:
            for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(h['previous_completed_task']['comparisons'])
write_json(OUT/'history-previous-campaign-originals.json',{'refs':originals,'previous_comparisons':h['previous_completed_task']['comparisons'],'scope':'native campaign plan/result origins; no separate trials'})
print('previous campaigns refs',len(originals),flush=True)
