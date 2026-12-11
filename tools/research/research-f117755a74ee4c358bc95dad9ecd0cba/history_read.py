from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
s=CentralStore();refs=[]
hist=read_json(OUT/'history.json')
print('previous_completed_task',hist['previous_completed_task']['run_id'],flush=True)
for key in ('search-fire70.json','search-amount.json','search-accrual.json'):
    matches=read_json(OUT/key)['documents']['matches']
    for m in matches:
        if m['path'].endswith('review.md') and any(x['path']==m['path'].replace('review.md','review-corrected.md') for x in matches):continue
        sha=m['sha256'];origin=s.object_path(sha);assert file_hash(origin)==sha
        dest=OUT/'history-readback'/sha/(Path(m['path']).name);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(origin.read_bytes());assert file_hash(dest)==sha
        refs.append({**m,'readback':str(dest)})
        print(m['path'],sha,flush=True)
        print(dest.read_text(encoding='utf8'),flush=True)
write_json(OUT/'history-originals-v1.json',{'run_id':RUN,'previous':hist['previous_completed_task']['run_id'],'references':refs,'coverage':'Exact predecessor and amount/accrual queries; bounded lexical and current-vintage historical originals, not exhaustive history or novelty proof.'})
