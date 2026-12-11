"""FIRE73 source-only inventory; no rankings, targets or returns."""
from common import *
import pandas as pd
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.adapters.storage import write_json
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6))
ev=old.actions(a.market);f=old.source_frame(a,ev)
f.to_parquet(OUT/'source-frame-v1.parquet',index=False)
ev.to_parquet(OUT/'source-actions-v1.parquet',index=False)
days=a.evaluation_sessions[::60];rows=[]
for day in days:
    p=old.prior._base_pool(f,day,ev)
    rows.append({'formation':str(day.date()),'base_pool':len(p),'capacity':int(p.groupby('industry').size().clip(upper=2).sum()),'nonnull':{c:int(p[c].notna().sum()) for c in p.columns}})
    print(day.date(),len(p),flush=True)
snap=a.context.snapshot('stocks')
inventory={n:{'columns':list(snap.table(n).columns),'rows':len(snap.table(n))} for n in ('balance_detail','income_detail','cashflow','quotes')}
write_json(OUT/'source-inventory.json',{'run_id':RUN,'targets_generated':False,'returns_observed':False,'rows':rows,'source_columns':list(f.columns),'raw_tables':inventory,'source_identities':a.sources})
print(inventory,flush=True)
