from pathlib import Path
from types import SimpleNamespace
import json, shutil
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.adapters.storage_cli import dispatch
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
ROOT=Path.cwd().resolve(); RUN='research-aee5a528de5740fd88718f5b67d62df8'; ART=ROOT/'artifacts/research-sessions'/RUN; REPORT=ROOT/'reports'/RUN
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
scope=('AER224: investigate the unresolved quiet-trend and costly relative-leader results with two historically informed substantive improvements, two independent economic mechanisms and one flexible candidate. Source-ready authorized ETF inputs only; exact formulas frozen after source/history audit but before target or return inspection. At least five capital-feasible distinct mechanisms complete the exposed 609-session 50000 CNY normal/cost/delay native comparisons against actual daily deployed Base and prespecified parent/simple control, with all attempted accounts reviewed. Stop after complete evidence/N>=5/R=M/ready and NAS native readback; no replacement is acceptable; no old window OOS or gate relaxation.')
session.prepare_session(l,resume=True,round_scope=scope)
with session.session_scope(l) as timer,timer.stage('central_history_search'):
 for i,q in enumerate(['AER223','quiet','relative_equity','semivariance','hysteresis','gold','reversion']):
  out=ART/f'search-{i:02d}.json'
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
 write_json(ART/'history-readback.json',{'previous_completed_run':history['run_id'],'closeout_ref':history['closeout_ref'],'searches':[session.reference(p) for p in ART.glob('search-*.json')],'originals_ref':session.reference(ART/'history-original-readback.json'),'note':'Exact prior central/NAS original bytes plus separate AER222 cash correction; bounded lexical coverage does not establish novelty.'})
 write_json(ART/'contract.json',l.mandate(l.status()['state']))
 print(json.dumps({'run_id':RUN,'scope':scope,'restored_originals':len(rows)},ensure_ascii=False))
