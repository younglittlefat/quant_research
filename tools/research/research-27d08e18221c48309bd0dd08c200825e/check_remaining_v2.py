"""Post-freeze target-only audit after 01 source failure; no accounts/returns."""
from pathlib import Path
import importlib.util
import traceback
import json

import pandas as pd

from quant_research.adapters.storage import write_json

ROOT=Path(__file__).resolve().parents[3]
RUN='research-27d08e18221c48309bd0dd08c200825e'
spec=importlib.util.spec_from_file_location('f61_v2',ROOT/'tools/research'/RUN/'study_v2.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
a=m.adapter();out={}
for key in list(m.MODELS)[1:]:
    item={'roles':{}}
    targets={}
    for role,direction in a.target_directions.items():
        try:
            t,details=a.targets(key,direction)
            targets[role]=t
            item['roles'][role]={'status':'target_complete','formations':int(t.formation_date.nunique()),
                                 'rows':len(t),'stock_rows':int((~t.ts_code.isin(m.BONDS)).sum()),
                                 'weight_min':float(t.groupby('formation_date').target_weight.sum().min()),
                                 'weight_max':float(t.groupby('formation_date').target_weight.sum().max())}
        except Exception as exc:
            item['roles'][role]={'status':'source_failure','error':repr(exc),'traceback':traceback.format_exc()[-2500:]}
    if len(targets)==4:
        wide={r:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)
              for r,t in targets.items()}
        item['target_differences']={r:int(wide['candidate'].sub(wide[r],fill_value=0).abs().sum(axis=1).gt(1e-8).sum())
                                    for r in ('control','parent','reverse')}
    out[key]=item
    print(key,json.dumps(item,ensure_ascii=False),flush=True)
write_json(ROOT/'artifacts/research-sessions'/RUN/'remaining-target-audit-v2.json',
           {'results':out,'returns_observed':False,'accounts_created':False})
