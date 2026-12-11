from pathlib import Path
import json
from quant_research.adapters.storage import RunStore,Snapshot,read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.execution import prepare,account_request,variants,request_for
from quant_research.continuity.implementation import prepare_check
from quant_research.continuity import session
from quant_research.core.experiment import canonical_hash
ROOT=Path.cwd();RUN='research-3ca2a28961a14363ab020bab0fbc892d';ART=ROOT/'artifacts/research-sessions'/RUN
old=ART/'candidates/AER226-06/evaluation';folder=ART/'candidates/AER226-06-R1';out=folder/'evaluation';out.mkdir(parents=True,exist_ok=True)
plan=read_json(folder/'registered-plan.json');providers=read_json(folder/'providers-final.json')
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);state=l.status()['state'];m=l.mandate(state)
request=request_for(state,plan['trial_id'],ROOT)
with session.session_scope(l) as timer,timer.stage('repair_account_identity_reuse'),Snapshot.reuse_scope():
 prepared={r:prepare(p,request,ROOT,role=r) for r,p in providers.items()}
 for role,p in prepared.items():
  if role!='deployed':p['details']['_implementation_check']=prepare_check(p['adapter'],p['targets'],p['details'],p['sessions'],request['constraints'])
 ids={role+':'+v:{'identity':identity,'account_id':canonical_hash(identity)} for role,p in prepared.items() for v,(cost,delay) in variants(m['execution']).items() for identity in [account_request(request,providers[role],p,cost,delay)]}
 spec=session.register_comparison(l,trial_id=plan['trial_id'],account_root=out/'run',accounts=ids,candidate_role='information')
 oldrefs=read_json(old/'accounts.json');source=RunStore(old/'run');dest=RunStore(out/'run');rows=[]
 for role in [r+':'+v for r in ('deployed','information') for v in ('normal','cost','delay')]:
  previous=oldrefs[role];current=ids[role]
  assert previous['account_id']==current['account_id'] and previous['identity']==current['identity'],role
  manifest=dest.copy_account_from(source,current['account_id'],current['identity'])
  assert file_hash(dest.root/'accounts'/current['account_id']/'manifest.json')==previous['manifest_sha256']
  rows.append({'role':role,'account_id':current['account_id'],'manifest_sha256':previous['manifest_sha256'],'reused_exact_identity':True})
 write_json(folder/'exact-account-reuse.json',{'registered_comparison':spec['comparison_id'],'rows':rows,'old_root':str(source.root),'new_root':str(dest.root)})
 print(json.dumps({'registered':spec['comparison_id'],'exact_reuse':len(rows)},ensure_ascii=False))
