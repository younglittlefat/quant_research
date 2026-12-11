from common import *
from types import SimpleNamespace
from quant_research.adapters.storage_cli import dispatch
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json,read_json,file_hash
s=CentralStore();queries=['FIRE76','st_borr','non_cur_liab_due_1y','一年内到期','债务到期','路径效率','efficiency_ratio','c_recp_borrow','c_prepay_amt','存货周转','利息保障','投资现金回收','营运周期','现金流利息'];refs=[];summary=[]
for i,q in enumerate(queries):
    path=OUT/f'history/search-{i:02}.json';dispatch(SimpleNamespace(action='search',query=q,lane='bank_fire_cashflow' if i==0 else None,run=None,limit=80,out=path));r=read_json(path)
    summary.append({'query':q,'result_ref':{'path':str(path),'sha256':file_hash(path)},'documents':len(r['documents']['matches']),'documents_truncated':r['documents']['truncated'],'legacy':len(r['legacy']['matches'])})
    for m in r['documents']['matches']:
        if not any(k in m['path'] for k in ('review','plan','items/')):continue
        sha=m['sha256'];p=s.resolve(sha);assert file_hash(p)==sha;d=OUT/'history/readback'/sha/Path(m['path']).name;d.parent.mkdir(parents=True,exist_ok=True);d.write_bytes(p.read_bytes())
        if not any(x['sha256']==sha for x in refs):refs.append({**m,'readback':str(d)})
    print(q,summary[-1],flush=True)
write_json(OUT/'history-originals.json',{'queries':summary,'references':refs,'coverage':'bounded central lexical across lanes plus local exact text; no novelty inference from no-hit'})
h=read_json(OUT/'history.json');previous=h['previous_completed_task'];seen=set();originals=[]
def walk(x):
    if isinstance(x,dict):
        if x.get('sha256') and x.get('path'):
            sha=x['sha256']
            if sha not in seen:
                seen.add(sha);p=s.resolve(sha);assert file_hash(p)==sha;d=OUT/'history/previous/refs'/sha/Path(x['path']).name;d.parent.mkdir(parents=True,exist_ok=True);d.write_bytes(p.read_bytes());originals.append({'original':x,'restored':str(d)})
                if d.suffix in ['.json','.md']:print('PREVIOUS RAW',d.name,p.read_text(encoding='utf-8'),flush=True)
        else:
            for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(previous['comparisons'])
write_json(OUT/'history-exact-originals.json',{'refs':originals,'previous_comparisons':previous['comparisons'],'scope':'full native campaign/comparison refs from latest central task; no separatelyregistered trials'})
