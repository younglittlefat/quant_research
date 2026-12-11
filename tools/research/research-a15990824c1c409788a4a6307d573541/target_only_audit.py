from common import *
from study_v2 import make_adapter,CANDIDATES
from quant_research.runner import frame_identity
import pandas as pd
# No central writes, no account returns or replay. Definitions already frozen.
a=make_adapter();rows=[]
for r in CANDIDATES:
 for role,direction in a.target_directions.items():
  t,d=a.targets(r['key'],direction);check=a.preflight(t,d)
  assert len(t)==1250 and t.groupby('formation_date').size().eq(50).all()
  assert not (pd.to_datetime(t.available_at)>pd.to_datetime(t.formation_date)).any()
  rows.append({'item_id':r['item_id'],'role':role,'target_hash':frame_identity(t),'rows':len(t),'assets':int(t.ts_code.nunique()),'formations':int(t.formation_date.nunique()),'first_signal':str(t.formation_date.min()),'last_signal':str(t.formation_date.max()),'source_min':int(d['receipt'].source_qualified.min()),'actual_preflight':check,'implementation_declaration':d['implementation']})
freeze(REPORT/'receipts/target-only-audit.json',{'returns_observed':False,'account_replays':0,'provider_ref':session.reference(Path(__file__).with_name('study_v2.py')),'rows':rows})
print([{k:v for k,v in r.items() if k not in ['actual_preflight','implementation_declaration']} for r in rows])
