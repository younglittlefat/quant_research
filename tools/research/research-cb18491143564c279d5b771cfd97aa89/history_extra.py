from common import *
from types import SimpleNamespace
from quant_research.adapters.storage_cli import dispatch
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json,read_json,file_hash
queries=('FIRE59-05','FIRE64-03','FIRE67-01','FIRE58-04','FIRE69-05','融资','margin','劳动','职工','隔夜')
s=CentralStore();refs=[];summary=[]
for i,q in enumerate(queries):
    path=OUT/f'history/extra-{i:02}.json';dispatch(SimpleNamespace(action='search',query=q,lane='bank_fire_cashflow',run=None,limit=30,out=path));r=read_json(path)
    summary.append({'query':q,'result_ref':{'path':str(path),'sha256':file_hash(path)},'document_count':len(r['documents']['matches']),'truncated':r['documents']['truncated'],'legacy_count':len(r['legacy']['matches'])})
    for m in r['documents']['matches']:
        if not any(k in m['path'] for k in ('review','plan.md')):continue
        sha=m['sha256'];orig=s.object_path(sha);assert file_hash(orig)==sha
        dest=OUT/'history/readback'/sha/Path(m['path']).name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(orig.read_bytes());assert file_hash(dest)==sha
        if not any(z['sha256']==sha for z in refs):refs.append({**m,'readback':str(dest)})
    print(q,len(r['documents']['matches']),len(r['legacy']['matches']),flush=True)
write_json(OUT/'history-extra-originals.json',{'queries':summary,'references':refs,'scope':'Bounded exact history and mechanism terms; nonhits not novelty proof, cross-lane prior kernels retained.'})
