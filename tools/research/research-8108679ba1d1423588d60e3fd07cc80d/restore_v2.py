from common import *
import json,shutil
from quant_research.adapters.central import CentralStore
l=MySQLResearchLedger(LANE,workspace=ROOT);store=CentralStore()
a=read_json(ROOT/'reports/research-2850aedcad2d402aae2c9a8010c9a75d/receipts/support-archive.json')
rows=[]
for row in a['dependencies_verified']:
 r=row['original_ref'];name=Path(r['path']).name;dest=ART/'prior-dependencies'/r['sha256']/name;dest.parent.mkdir(parents=True,exist_ok=True)
 if dest.exists():assert file_hash(dest)==r['sha256']
 else:shutil.copyfile(store.resolve(r['sha256']),dest)
 assert file_hash(dest)==r['sha256'];rows.append({'old_ref':r,'restored_ref':ref(dest)})
write_json(ART/'source-restoration-v2.json',{'rows':rows,'nas_sha_verified':True,'failure_ref':ref(ART/'bootstrap.command.json'),'reason':'v1 shortened prior reports/tools paths and collided on different plan.md; no originals overwritten, all failed preserved; v2 uses SHA directory','candidate_targets_or_returns_computed':False})
h=read_json(ART/'history.json');p=h['previous_completed_task'];write_json(ART/'predecessor-links.json',p)
print(json.dumps({'history_keys':list(h),'previous_keys':list(p),'prior_restored':len(rows),'sources':read_json(ART/'current-nonprice-sources.json')},ensure_ascii=False))