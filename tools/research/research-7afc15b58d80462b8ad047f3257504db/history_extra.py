from common import *
from quant_research.adapters.central import CentralStore,published_memory
from quant_research.core.knowledge import search_memory
from quant_research.adapters.storage import write_json,file_hash
s=CentralStore();memory=published_memory(offline=False);refs=[];searches=[]
queries=('recp_tax_rends','税费返还','现金等价物','c_cash_equ_end_period','money_cap','吸收投资','c_recp_cap_contrib','downside_sector_beta','FIRE73-05','FIRE65-03','FIRE59-04','FIRE64-05')
for i,q in enumerate(queries):
    path=OUT/f'history/extra-search-{i:02}.json'
    result={'source':'shared_mysql','current':search_memory(memory,query=q,lane=None,limit=50),'legacy':s.legacy_search(query=q,lane=None,limit=50),'documents':s.search_documents(query=q,lane=None,run_id=None,limit=50),'memory_revision':memory['source_sha256'],'coverage':'exact native storage search APIs with one read-only published-memory snapshot; bounded search, no-hit notnovelty'}
    write_json(path,result);searches.append({'query':q,'ref':{'path':str(path),'sha256':file_hash(path)}})
    for m in result['documents']['matches']:
        if not any(t in m['path'] for t in ('plan','review','items')):continue
        sha=m['sha256'];orig=s.resolve(sha);assert file_hash(orig)==sha
        dest=OUT/'history/extra-readback'/sha/Path(m['path']).name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(orig.read_bytes())
        if not any(z['sha256']==sha for z in refs):refs.append({**m,'readback':str(dest)})
    print(q,'docs',len(result['documents']['matches']),'legacy',len(result['legacy']['matches']),'truncated',result['documents']['truncated'],flush=True)
for rel in ('reports/research-8ef0d833e7d749808dce7ce10e0007a9/candidates/FSTA05-04/review.md','reports/research-b5a04c47f3e54551abb98245e3d6d0d1/plan.md','reports/research-38381bda386d486ba71bc6c91848bf38/plan.md','reports/research-4d4f36dbb67c48f2b42c3bfbf5176a46/candidates/FIRE73-05/review.md'):
    path=ROOT/rel
    if not path.exists():print('exactlocalpath_missing',rel,flush=True);continue
    sha=file_hash(path);original=s.resolve(sha);assert file_hash(original)==sha
    dest=OUT/'history/extra-readback'/sha/path.name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(original.read_bytes())
    if not any(z['sha256']==sha for z in refs):refs.append({'path':str(path),'sha256':sha,'readback':str(dest),'exact_path':True})
write_json(OUT/'history-extra-originals.json',{'searches':searches,'references':refs,'coverage':'alllane bounded lexical and exact local SHA validated NAS original reads; notcomplete history'})
print('extra NAS originals',len(refs),flush=True)
