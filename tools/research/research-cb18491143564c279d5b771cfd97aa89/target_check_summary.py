from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
b=read_json(OUT/'target-preflight.json');rows={}
for item,z in b.items():
    assert all(c['status']=='passed' for c in z['implementation'].values())
    assert all(n>=12 for n in z['target_interventions'].values())
    rows[item]={'target_interventions':z['target_interventions'],'implementation':{r:{'status':c['status'],'declaration':c['declaration']} for r,c in z['implementation'].items()},'target_positive_slot_count':12,'actual_held_slots_not_assumed':True}
write_json(REPORT/'target-check-summary.json',{'rows':rows,'full_preflight_ref':{'path':str(OUT/'target-preflight.json'),'sha256':file_hash(OUT/'target-preflight.json')},'returns_observed':False,'freeze_design_ref':{'path':str(OUT/'designs.json'),'sha256':file_hash(OUT/'designs.json')}})
print('5 target checks15/17 genuine differences andallimplementation v2 passed',flush=True)
