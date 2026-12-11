from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
from quant_research.continuity.session import reference
from quant_research.adapters.storage_cli import dispatch
from types import SimpleNamespace
s=CentralStore();refs=[];queries=('FIRE58-05','FIRE59-02','FIRE57-03','市场下行','累计余额','连续融资')
for i,q in enumerate(queries):
    path=OUT/f'history/final-{i:02}.json';dispatch(SimpleNamespace(action='search',query=q,lane='bank_fire_cashflow',run=None,limit=50,out=path));r=read_json(path)
    for m in r['documents']['matches']:
        if not any(x in m['path'] for x in ('review','plan.md')):continue
        sha=m['sha256'];p=s.object_path(sha);assert file_hash(p)==sha;dest=OUT/'history/final-readback'/sha/Path(m['path']).name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes())
        if not any(x.get('sha256')==sha for x in refs):refs.append({**m,'readback':str(dest)})
    print(q,len(r['documents']['matches']),len(r['legacy']['matches']),flush=True)
# Read predecessor's exact vendor-credit historical formulas; their SQL original
# body is preserved as a separate response, not claimed serialized old SHA.
archive=read_json(REPORT.parent/'research-cb18491143564c279d5b771cfd97aa89/receipts/archive.json')['bundles']['artifacts'];manifest=read_json(s.resolve(archive['sha256']))
for n in ('history-loan-formulas.json','margin-origin-audit.json','history-loan-legacy-readback.json'):
    sha=manifest['files'][n]['sha256'];p=s.resolve(sha);dest=OUT/'history/prior-credit'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes());refs.append({'path':n,'sha256':sha,'readback':str(dest)})
write_json(OUT/'history-final-originals.json',{'references':refs,'queries':queries,'all_originals_SHA_checked':True,'incomplete_bound':'No nonhit or lexical search proves all history novelty.'})
print('exact financial and earlier vendor-credit originals read',len(refs),flush=True)
