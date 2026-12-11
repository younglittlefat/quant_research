from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
b=read_json(OUT/'target-preflight.json');rows={}
for item,z in b.items():
    assert len(z['implementation'])==6 and all(c['status']=='passed' for c in z['implementation'].values())
    assert z['target_interventions']['control']>=12
    rows[item]={'target_interventions':z['target_interventions'],'implementation':{r:{'status':c['status'],'declaration':c['declaration']} for r,c in z['implementation'].items()},'positive_target_slots':12,'actual_held_slots_not_assumed':True,'run_boundary_ties':z['run_boundary_ties']}
write_json(REPORT/'target-check-summary.json',{'rows':rows,'full_preflight_ref':reference(OUT/'target-preflight.json'),'returns_observed':False,'freeze_design_ref':reference(OUT/'designs.json')})
print('five candidate target checks and all30 implementation v2 declarations passed',flush=True)
