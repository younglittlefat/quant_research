from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
from study_v2 import policy,directions,jobs
rows={}
for item,z in read_json(OUT/'target-preflight.json').items():
    key=policy.KEYS[int(item[-2:])-1]
    assert len(z['implementation'])==len(directions(key)) and all(c['status']=='passed' for c in z['implementation'].values())
    rows[item]={'target_interventions':z['target_interventions'],'original12_target_gate_passed':z['target_interventions']['control']>=12,'non_base_role_count':len(jobs(key)),'base_roles':5,'implementation':{r:{'status':c['status'],'declaration':c['declaration']} for r,c in z['implementation'].items()},'positive_target_slots':12,'actual_held_slots_not_assumed':True,'boundary_ties':z['boundary_ties']}
write_json(REPORT/'target-check-summary.json',{'rows':rows,'full_preflight_ref':reference(OUT/'target-preflight.json'),'returns_observed':False,'freeze_design_ref':reference(OUT/'designs-v2.json'),'private_assertion_correction_ref':reference(REPORT/'receipts/preflight-correction.json'),'common_statistical_family':list(rows),'qualification_not_relaxed':True})
assert all(r['target_interventions']['control']>0 for r in rows.values())
print('FIRE74 actualtarget differences andallnecessary implementationdecls passed',flush=True)
for item,z in rows.items():print(item,{k:v for k,v in z.items() if k not in ('implementation','boundary_ties')},flush=True)
