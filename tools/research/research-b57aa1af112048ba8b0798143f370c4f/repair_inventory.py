"""Preserve failed exporter and append native all-role participation verification."""
from pathlib import Path
from quant_research.adapters.storage import write_json
ROOT=Path(__file__).resolve().parents[3];RUN='research-b57aa1af112048ba8b0798143f370c4f';CODE=ROOT/'tools/research'/RUN
p=CODE/'finish.py';old=p.read_text(encoding='utf-8-sig')
a="  audits[rp.parent.name]={r:result['accounts'][r]['audit']['implementation'] for r in result['accounts']}"
b="""  from quant_research.continuity.implementation import inspect_participation
  from study import JOBS
  frozen_checks=read_json(OUT/'target-preflight.json')[rp.parent.name]['implementation']
  role_checks={}
  for role,target_key,cost,delay,withdrawal in JOBS:
   ref=result['accounts'][role]
   book,_=cache.load_account(ref['account_id'],ref['identity'],required=True)
   check=ref['identity'].get('implementation_check',frozen_checks[target_key])
   actual=inspect_participation(book,check,delay)
   assert actual['status']=='passed',(rp.parent.name,role,actual)
   if role.startswith('candidate'):
    assert ref['audit']['implementation']==actual
    actual['validation_origin']='original candidate audit, independently repeated read-only'
   else:
    actual['validation_origin']='supplementary read-only native book check against preregistered prepare_check; original audit had no implementation field'
   role_checks[role]=actual
  audits[rp.parent.name]=role_checks"""
assert old.count(a)==1
new=old.replace(a,b).replace("OUT/'efficiency-before-close'","OUT/'efficiency-inventory-repaired'")
out=CODE/'finish_verified.py';assert not out.exists();out.write_text(new,encoding='utf-8')
receipt=ROOT/'reports'/RUN/'receipts/inventory-export-incident.json';assert not receipt.exists()
write_json(receipt,{'original_script':'finish.py','first_error':"KeyError: implementation at all-role audit extraction",'second_error':"FileNotFoundError: account-inventory.json in dependent summary",'artifacts_written':['efficiency-before-close auxiliary only'],'inventory_or_readme_written':False,'account_changes':0,'account_replays':0,'repair':'finish_verified.py; all80 native roles inspect_participation against frozen checks;25 candidate original audit equality plus55 supplementary actual book checks; Base uses original native role exception','public_runtime_changes':0})
print('old exporter retained; new read-only verification exporter created')
