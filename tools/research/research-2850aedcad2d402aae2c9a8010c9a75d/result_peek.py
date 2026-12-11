from common import *
import json
rows=[]
for d in read_json(ART/'frozen-designs.json')['definitions']:
 f=ART/'candidates'/d['item_id']/'evaluation'
 if not (f/'result.json').exists():continue
 r=read_json(f/'result.json');v=read_json(f/'development-review.json');rows.append({'item':d['item_id'],'complete':r.get('descriptive_comparison_complete'),'annual_returns':{role:{s:v['roles'][role+':'+s]['metrics']['annual_return'] for s in ('normal','cost','delay')} for role in ('information','deployed','matched','ten')},'scientific_full_allowed':r['full_candidate_replay_allowed'],'events':{k:{x:g['evidence'][x] for x in ('interventions','effective_interventions','active_days')} for k,g in r['gates'].items()},'all_native_paths':r['development_accounts']})
print(json.dumps(rows,ensure_ascii=False))
