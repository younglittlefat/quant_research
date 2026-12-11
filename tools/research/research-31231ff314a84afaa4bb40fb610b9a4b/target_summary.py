from common import *
from quant_research.adapters.storage import read_json,write_json
p=read_json(OUT/'target-preflight.json');rows={}
for item,z in p.items():
    rows[item]={'interventions':z['target_interventions'],'positive_target_slots':{r:sorted(set(a.values()))for r,a in z['positive_target_slot_counts'].items()},'preflight':z['preflight'],'implementation_roles':list(z['implementation']),'signal_starts':{r:c['declaration']['signal_start']for r,c in z['implementation'].items()},'formation_common_pools':{r:[s['source_pool']for s in a]for r,a in z['formation_states'].items()},'boundary_ties':{r:[t for t in z['boundary_ties']if t['role']==r and t['unselected_at_score']>0]for r in z['formation_states']},'returns_observed':False}
write_json(OUT/'target-summary.json',{'run_id':RUN,'rows':rows,'scope':'Read frozen preflight only; boundary ties can be constrained by industry2 as well as codeascending. No targets or accounts regenerated.'})
for item,z in rows.items():print(item,{k:v for k,v in z.items()if k in('interventions','positive_target_slots','signal_starts')},'boundary tie affected formations',{r:len(t)for r,t in z['boundary_ties'].items()},flush=True)
