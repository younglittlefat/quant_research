from pathlib import Path
from types import SimpleNamespace
import json, shutil
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.adapters.storage_cli import dispatch
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
ROOT=Path.cwd().resolve(); RUN='research-3ca2a28961a14363ab020bab0fbc892d'; ART=ROOT/'artifacts/research-sessions'/RUN; REPORT=ROOT/'reports'/RUN
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
scope='AER226 central round_scope, five prespecified mechanisms and full native economic delivery'
assert session.load_session(l)[0]["round_number"]==226
with session.session_scope(l) as timer,timer.stage('central_history_search'):
 for i,q in enumerate([]):
  out=ART/f'history-search-{i:02d}.json'
  dispatch(SimpleNamespace(action='search',lane=l.central_lane,query=q,limit=12,run=None,out=out))
  data=read_json(out)
  print(json.dumps({'query':q,'trials':[(v['trial_id'],v.get('mechanism')) for v in (data['continuous'] or {}).get('matches',[])],'documents':str(data.get('documents'))[:1200]},ensure_ascii=False),flush=True)
 history=read_json(ART/'history.json')['previous_completed_task']; old=read_json(l.store.resolve(history['closeout_ref']['sha256']))
 refs=[('closeout.json',history['closeout_ref'])]
 for d in old['documents']:
  name=d['path']
  if name.endswith('/README.md') or name.endswith('/plan.md') or name.endswith('/review.md'):
   refs.append((name.replace('/','__'),{'path':name,'sha256':d['sha256']}))
 rows=[]
 for name,r in refs:
  p=ART/'history-originals'/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(l.store.resolve(r['sha256']),p)
  assert file_hash(p)==r['sha256'];rows.append({'name':name,'original':r,'restored':session.reference(p)})
 for p in [ROOT/'reports/three-lane-research-20260925/historical-correction.md',ROOT/'reports/three-lane-research-20260925/receipts/historical-cash-text-correction.json']:
  r=session.reference(p);l.store.register_objects([l.store.stage_object(p,r['sha256'])]);assert file_hash(l.store.resolve(r['sha256']))==r['sha256'];rows.append({'name':p.name,'original':r,'restored':r})
 write_json(ART/'history-original-readback.json',{'previous_completed_run':history['run_id'],'rows':rows})
 write_json(ART/'history-readback.json',{'previous_completed_run':history['run_id'],'closeout_ref':history['closeout_ref'],'searches':[session.reference(p) for p in ART.glob('history-*.json')],'originals_ref':session.reference(ART/'history-original-readback.json'),'note':'Exact prior central/NAS original bytes plus separate AER222 cash correction; bounded lexical coverage does not establish novelty.'})
 write_json(ART/'contract.json',l.mandate(l.status()['state']))
 print(json.dumps({'run_id':RUN,'scope':scope,'restored_originals':len(rows)},ensure_ascii=False))
