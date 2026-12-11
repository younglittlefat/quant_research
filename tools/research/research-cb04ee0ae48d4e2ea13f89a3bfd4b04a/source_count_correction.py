from common import *
from copy import deepcopy
import json
P=provider();codes=sorted(set(c for values in P.SOURCE_CODES.values() for c in values));assert len(codes)==13
rows=[]
for d in read_json(ART/'frozen-designs.json')['definitions']:
 f=ART/'candidates'/d['item_id'];p=read_json(f/'probe-plan.json');v=read_json(f/'direction-input.json')
 for x in (p,v):x['feasibility']['coverage']=x['feasibility']['coverage'].replace('14 direct mechanism carriers','13 direct mechanism carriers')
 write_json(f/'probe-plan-source-count-v2.json',p);write_json(f/'direction-input-source-count-v2.json',v)
 rows.append({'item':d['item_id'],'old':ref(f/'probe-plan.json'),'new':ref(f/'probe-plan-source-count-v2.json')})
note={'original_freeze_ref':ref(CODE/'freeze-before-source-count.py'),'frozen_designs_ref':ref(ART/'frozen-designs.json'),'actual_source_codes':codes,'actual_source_count':len(codes),'old_erroneous_source_count':14,'511010_scope':'source/history prechecked, not a direct input of these5 rules','timing':'after local definition freeze but before first candidate target/account/registered trial','economic_provider_unchanged':ref(CODE/'provider.py'),'cards':rows}
write_json(REPORT/'receipts/source-count-correction.json',note)
print(json.dumps({'direct_inputs':len(codes),'ref':ref(REPORT/'receipts/source-count-correction.json')},ensure_ascii=False))