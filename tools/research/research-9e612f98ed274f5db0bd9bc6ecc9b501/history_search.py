from common import *
from types import SimpleNamespace
from quant_research.adapters.storage_cli import dispatch
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json,read_json,file_hash
s=CentralStore();queries=['FIRE77','c_recp_borrow','c_prepay_amt_borr','借款收到','偿还债务','组合方差','portfolio_variance','条件市值','cash_repay','债务滚续','存货变化','路径效率'];refs=[];summary=[]
for i,q in enumerate(queries):
    path=OUT/f'history/search-{i:02}.json';dispatch(SimpleNamespace(action='search',query=q,lane='bank_fire_cashflow' if i==0 else None,run=None,limit=80,out=path));r=read_json(path)
    summary.append({'query':q,'result_ref':{'path':str(path),'sha256':file_hash(path)},'documents':len(r['documents']['matches']),'documents_truncated':r['documents']['truncated'],'legacy':len(r['legacy']['matches'])})
    for m in r['documents']['matches']:
        if not any(k in m['path'] for k in ('review','plan','items/')):continue
        sha=m['sha256'];p=s.resolve(sha);assert file_hash(p)==sha;d=OUT/'history/readback'/sha/Path(m['path']).name;d.parent.mkdir(parents=True,exist_ok=True);d.write_bytes(p.read_bytes())
        if not any(x['sha256']==sha for x in refs):refs.append({**m,'readback':str(d)})
    print(q,summary[-1],flush=True)
write_json(OUT/'history-originals.json',{'queries':summary,'references':refs,'coverage':'bounded central lexical across lanes plus local exact text; no novelty inference from no-hit'})
