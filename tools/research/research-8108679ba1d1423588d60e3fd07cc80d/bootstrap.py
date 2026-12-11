from common import *
import json, shutil
from quant_research.adapters.central import CentralStore
l=MySQLResearchLedger(LANE,workspace=ROOT);store=CentralStore()
s=session.prepare_session(l,resume=True,run_id=RUN)
p,rv=store.latest_completed_session(LANE)
assert p['run_id']=='research-2850aedcad2d402aae2c9a8010c9a75d' and p['round_number']==253 and p['status']=='completed'
assert s['round_number']==254 and s['previous_completed_run_id']==p['run_id']
h=l.handoff(compact=True);assert not h['lease'] and not h['pending_trials']
write_json(ART/'reading-span.json',{'span_id':'a9c35af54b0d42dc8706d8b178e18b0a'})
write_json(ART/'contract.json',l.mandate(l.status()['state']))
write_json(REPORT/'receipts/bootstrap.json',{'session':s,'latest_completed':p,'predecessor_revision':rv,'handoff':h,'setup_gap':'正式task之前环境核验/阅读/worktree时间未计时，不回填','environment':'conda mxd_yolo3 with existing quant .venv interpreter','start_commit':'470ba83cf226b07cdd92bb43a9f7545a9fa3f514'})
old=ROOT/'reports'/p['run_id']/'receipts/support-archive.json';a=read_json(old);rows=[]
for row in a['dependencies_verified']:
 r=row['original_ref']; name=r['path'].replace('\\','/').split('/'+p['run_id']+'/')[-1]
 dest=ART/name;dest.parent.mkdir(parents=True,exist_ok=True)
 if dest.exists():assert file_hash(dest)==r['sha256']
 else:shutil.copyfile(store.resolve(r['sha256']),dest)
 assert file_hash(dest)==r['sha256'];rows.append({'old_ref':r,'ref':ref(dest)})
write_json(ART/'source-restoration.json',{'rows':rows,'nas_sha_verified':True,'candidate_targets_or_returns_computed':False})
hist=read_json(ART/'history.json')
print(json.dumps({'run':RUN,'round':254,'history_keys':list(hist),'sources':len(rows),'source_files':[str(x['ref']['path']) for x in rows],'previous_keys':list(hist.get('previous_completed_task',{}))},ensure_ascii=False))