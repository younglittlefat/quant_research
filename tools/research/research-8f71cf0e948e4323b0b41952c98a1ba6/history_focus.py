from common import *
from types import SimpleNamespace
from quant_research.adapters.storage_cli import dispatch
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json,read_json,file_hash
s=CentralStore();queries=['联合分位','共尾','尾部依赖','co-exceedance','copula','c_recp_return_invest','loss_fv_chg','c_paid_for_taxes','cash_min'];refs=[];summary=[]
for i,q in enumerate(queries):
    path=OUT/f'history/focused-{i:02}.json';dispatch(SimpleNamespace(action='search',query=q,lane='bank_fire_cashflow',run=None,limit=80,out=path));r=read_json(path)
    summary.append({'query':q,'result_ref':{'path':str(path),'sha256':file_hash(path)},'documents':len(r['documents']['matches']),'documents_truncated':r['documents']['truncated'],'legacy':len(r['legacy']['matches'])})
    for m in r['documents']['matches']:
        if not any(k in m['path'] for k in ('review','plan','items/')):continue
        sha=m['sha256'];p=s.resolve(sha);assert file_hash(p)==sha;d=OUT/'history/focused-originals'/sha/Path(m['path']).name;d.parent.mkdir(parents=True,exist_ok=True);d.write_bytes(p.read_bytes())
        if not any(x['sha256']==sha for x in refs):refs.append({**m,'readback':str(d)})
    print(q,summary[-1],flush=True)
names=['reports/research-38381bda386d486ba71bc6c91848bf38/plan-v3.md','reports/research-38381bda386d486ba71bc6c91848bf38/candidates/FIRE65-02/review.md','reports/research-38381bda386d486ba71bc6c91848bf38/candidates/FIRE65-05/review.md','tools/research/research-38381bda386d486ba71bc6c91848bf38/policy_v3.py','reports/research-0938b891320f4b1d9956864889b27917/plan-v3.md','reports/research-0c4ab69b1e1c4eb988c76472f858487f/plan-v2.md','reports/research-4f336a16ee924bf885421c11ba8b3b7d/plan.md','reports/research-31231ff314a84afaa4bb40fb610b9a4b/plan.md']
for name in names:
    hint=ROOT/name;sha=file_hash(hint);p=s.resolve(sha);assert file_hash(p)==sha;d=OUT/'history/exact'/sha/hint.name;d.parent.mkdir(parents=True,exist_ok=True);d.write_bytes(p.read_bytes());refs.append({'path':str(hint),'sha256':sha,'readback':str(d)})
    print('EXACT ORIGINAL',name,sha,flush=True)
write_json(OUT/'history-focused-originals.json',{'queries':summary,'references':refs,'coverage':'bounded same-lanelexical exactsources andtopics; no-hit notnewness; missinglegacySHA notrestoredbycurrentprojections'})
