from common import *
from types import SimpleNamespace
from quant_research.adapters.storage_cli import dispatch
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json,read_json,file_hash
queries=('rzye','rzmre','rzche','借还','新借','偿还联动','provider-financing-manifest-v2.json')
s=CentralStore();refs=[];summary=[]
for i,q in enumerate(queries):
    path=OUT/f'history/loan-{i:02}.json';dispatch(SimpleNamespace(action='search',query=q,lane='bank_fire_cashflow',run=None,limit=100,out=path));r=read_json(path)
    summary.append({'query':q,'result_ref':{'path':str(path),'sha256':file_hash(path)},'document_count':len(r['documents']['matches']),'truncated':r['documents']['truncated'],'legacy_count':len(r['legacy']['matches'])})
    for m in r['documents']['matches']:
        if not any(k in m['path'] for k in ('review','plan.md','manifest-v2')):continue
        sha=m['sha256'];orig=s.object_path(sha);assert file_hash(orig)==sha
        dest=OUT/'history/readback'/sha/Path(m['path']).name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(orig.read_bytes());assert file_hash(dest)==sha
        if not any(z['sha256']==sha for z in refs):refs.append({**m,'readback':str(dest)})
    print(q,len(r['documents']['matches']),len(r['legacy']['matches']),flush=True)
write_json(OUT/'history-loan-originals.json',{'queries':summary,'references':refs,'scope':'Exact raw credit field and question searches. Nonhit does not prove novelty. Corporate annual borrowing/payback family explicitly related.'})
