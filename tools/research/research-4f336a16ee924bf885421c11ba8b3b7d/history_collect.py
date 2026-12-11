from common import *
from types import SimpleNamespace
from quant_research.adapters.storage_cli import dispatch
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json,read_json,file_hash
queries=('FIRE74','下行半方差','收益符号','偏度','负收益','极端成交','价格冲击','融资利息','利息现金','股息承诺','未分配利润','现金波动','折旧','资本消耗','自筹','研发','客户预付')
s=CentralStore();refs=[];summary=[]
for i,q in enumerate(queries):
    path=OUT/f'history/search-{i:02}.json'
    dispatch(SimpleNamespace(action='search',query=q,lane=None if i else 'bank_fire_cashflow',run=None,limit=75,out=path))
    r=read_json(path)
    summary.append({'query':q,'result_ref':{'path':str(path),'sha256':file_hash(path)},'document_count':len(r['documents']['matches']),'documents_truncated':r['documents']['truncated'],'legacy_count':len(r['legacy']['matches'])})
    for m in r['documents']['matches']:
        if not any(k in m['path'] for k in ('review','plan.md','items/')):continue
        sha=m['sha256'];orig=s.object_path(sha);assert file_hash(orig)==sha
        dest=OUT/'history/readback'/sha/Path(m['path']).name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(orig.read_bytes());assert file_hash(dest)==sha
        if not any(z['sha256']==sha for z in refs):refs.append({**m,'readback':str(dest)})
    print(q,'documents',len(r['documents']['matches']),'legacy',len(r['legacy']['matches']),'truncated',r['documents']['truncated'],flush=True)
write_json(OUT/'history-originals.json',{'queries':summary,'references':refs,'coverage':'Exact bounded central lexical search across lanes and SHA checked NAS originals; no-hit never proves novelty.'})
print('NAS original readbacks',len(refs),flush=True)
