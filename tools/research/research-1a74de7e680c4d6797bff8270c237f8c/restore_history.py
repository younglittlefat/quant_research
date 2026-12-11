from pathlib import Path
import shutil
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
root=Path.cwd().resolve();run='research-1a74de7e680c4d6797bff8270c237f8c';art=root/'artifacts/research-sessions'/run
history=read_json(art/'history.json')['previous_completed_task'];l=MySQLResearchLedger('adaptive_etf_rotation',workspace=root)
out=art/'history-originals';out.mkdir(exist_ok=True)
refs=[('closeout.json',history['closeout_ref'])]
old=read_json(l.store.resolve(history['closeout_ref']['sha256']))
for d in old['documents']:
 name=d['path']
 if name.endswith('/README.md') or name.endswith('/plan.md') or name.endswith('/AER222-02/review-correction.md') or name.endswith('/AER222-05/review-correction.md'):
  refs.append((name.replace('/','__'),{'path':name,'sha256':d['sha256']}))
for delivery in history['deliveries']:
 if delivery['item_id'] in ('AER222-02-review-correction','AER222-05-review-correction'):
  refs.append((delivery['item_id']+'-economic.json',delivery['economic_review_ref']))
rows=[]
for name,ref in refs:
 path=out/name;shutil.copyfile(l.store.resolve(ref['sha256']),path)
 assert file_hash(path)==ref['sha256']
 rows.append({'name':name,'original':ref,'restored':session.reference(path)})
write_json(art/'history-original-readback.json',{'previous_completed_run':history['run_id'],'rows':rows,'scope':'Exact central/NAS bytes; source histories cannot be silently rewritten.'})
print(len(rows))