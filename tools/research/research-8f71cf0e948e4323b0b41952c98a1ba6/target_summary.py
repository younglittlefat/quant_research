from common import *
from quant_research.adapters.storage import read_json,write_json
p=read_json(OUT/'target-preflight.json');rows={}
for item,z in p.items():
 ties={r:[t for t in z['boundary_ties']if t['role']==r and t.get('unselected_at_score',0)>0]for r in z['formation_states']}
 greedy={r:{'slots':sum(len(t.get('greedy_trace',[]))for t in z['boundary_ties']if t['role']==r),'mean_changed_primary_tie':sum(x['mean_changed_primary_tie']for t in z['boundary_ties']if t['role']==r for x in t.get('greedy_trace',[]))}for r in z['formation_states']}
 rows[item]={'interventions':z['target_interventions'],'positive_target_slots':{r:sorted(set(a.values()))for r,a in z['positive_target_slot_counts'].items()},'preflight':z['preflight'],'implementation_roles':list(z['implementation']),'signal_starts':{r:c['declaration']['signal_start']for r,c in z['implementation'].items()},'formation_common_pools':{r:[s['source_pool']for s in a]for r,a in z['formation_states'].items()},'boundary_ties':ties,'greedy_ties':greedy,'returns_observed':False}
write_json(OUT/'target-summary.json',{'run_id':RUN,'rows':rows,'scope':'Read frozen preflight only; equal scores industry2/code ascending. Greedy second mean effect separated; no targets or accounts regenerated.'})
for item,z in rows.items():print(item,{k:v for k,v in z.items()if k in ('interventions','positive_target_slots','signal_starts','greedy_ties')},flush=True)
