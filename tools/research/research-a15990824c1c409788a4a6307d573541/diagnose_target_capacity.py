from common import *
from study_v2 import make_adapter,CANDIDATES,pool_for
import pandas as pd
from quant_research.runner import frame_identity
rows=[];a=make_adapter()
for r in CANDIDATES:
 for role,d in a.target_directions.items():
  try:
   t,detail=a.targets(r['key'],d);rows.append({'item':r['item_id'],'role':role,'passed':True,'hash':frame_identity(t)})
  except Exception as e:
   bad=[]
   for day,g in a.features.groupby('formation_date'):
    p=pool_for(g,r['key'],d);capacity=int(p.industry.nunique()*7)
    if capacity<50:bad.append({'day':str(day.date()),'industries':int(p.industry.nunique()),'eligible_stocks':len(p),'maximum_slots':capacity,'industry_counts':p.groupby('industry').size().to_dict()})
   rows.append({'item':r['item_id'],'role':role,'passed':False,'error':str(e),'bad_formations':bad})
freeze(REPORT/'receipts/target-capacity-diagnosis.json',{'zero_accounts':True,'rows':rows})
print(rows)
