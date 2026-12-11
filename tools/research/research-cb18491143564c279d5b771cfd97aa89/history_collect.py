from common import *
from types import SimpleNamespace
from quant_research.adapters.storage_cli import dispatch
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json,read_json,file_hash
queries=('FIRE71','金额','Amihud','冲击','税收返还','c_recp_tax_rends','其他应收','c_pay_mn_int','投资收益')
s=CentralStore();refs=[];summaries=[]
for i,q in enumerate(queries):
    path=OUT/f'history/search-{i:02}.json'
    dispatch(SimpleNamespace(action='search',query=q,lane='bank_fire_cashflow',run=None,limit=50,out=path))
    r=read_json(path)
    summaries.append({'query':q,'result_ref':{'path':str(path),'sha256':file_hash(path)},'document_count':len(r['documents']['matches']),'documents_truncated':r['documents']['truncated'],'legacy_count':len(r['legacy']['matches'])})
    for m in r['documents']['matches']:
        if not any(k in m['path'] for k in ('review','plan.md')):continue
        sha=m['sha256'];orig=s.object_path(sha);assert file_hash(orig)==sha
        dest=OUT/'history/readback'/sha/Path(m['path']).name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(orig.read_bytes());assert file_hash(dest)==sha
        if not any(z['sha256']==sha for z in refs):refs.append({**m,'readback':str(dest)})
    print(q,'documents',len(r['documents']['matches']),'legacy',len(r['legacy']['matches']),'truncated',r['documents']['truncated'],flush=True)
write_json(OUT/'history-originals.json',{'queries':summaries,'references':refs,'coverage':'Bounded central lexical queries and SHA checked NAS originals; no-hit does not prove novelty. Local code/report search supplements.'})
print('NAS original readbacks',len(refs),flush=True)
