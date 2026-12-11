from common import *
from types import SimpleNamespace
from quant_research.adapters.storage_cli import dispatch
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json,read_json,file_hash
s=CentralStore();queries=['FIRE75','共偏度','coskew','偏度','少数股东','minority','递延所得税','deferred_tax','投资收益','投资现金','股份支付','债务转资本','资产报废','股票股利','存货减少','经营性应收','经营性应付'];refs=[];summary=[]
for i,q in enumerate(queries):
    path=OUT/f'history/search-{i:02}.json';dispatch(SimpleNamespace(action='search',query=q,lane='bank_fire_cashflow' if i==0 else None,run=None,limit=80,out=path));r=read_json(path)
    summary.append({'query':q,'result_ref':{'path':str(path),'sha256':file_hash(path)},'documents':len(r['documents']['matches']),'documents_truncated':r['documents']['truncated'],'legacy':len(r['legacy']['matches'])})
    for m in r['documents']['matches']:
        if not any(k in m['path'] for k in ('review','plan.md','items/')):continue
        sha=m['sha256'];p=s.resolve(sha);assert file_hash(p)==sha;d=OUT/'history/readback'/sha/Path(m['path']).name;d.parent.mkdir(parents=True,exist_ok=True);d.write_bytes(p.read_bytes())
        if not any(x['sha256']==sha for x in refs):refs.append({**m,'readback':str(d)})
    print(q,summary[-1],flush=True)
write_json(OUT/'history-originals.json',{'queries':summary,'references':refs,'coverage':'bounded central lexical across lanes plus local exact text; no novelty inference from no-hit'})
# Previous task comparisons each carry native frozen campaign source, result and review references.
h=read_json(OUT/'history.json');previous=h['previous_completed_task'];print('PREVIOUS COMPARISON KEYS',[(x.get('item_id'),list(x)) for x in previous['comparisons']],flush=True)
for i,x in enumerate(previous['comparisons']):
    for name in ['plan_ref','result_ref','design_ref','source_ref','campaign_ref']:
        ref=x.get(name)
        if isinstance(ref,dict) and 'sha256'in ref:
            p=s.resolve(ref['sha256']);assert file_hash(p)==ref['sha256'];d=OUT/'history/previous/campaigns'/f'{i}-{name}.json';d.parent.mkdir(parents=True,exist_ok=True);d.write_bytes(p.read_bytes());print('PREVIOUS ORIGINAL',i,name,d.read_text(encoding='utf-8'),flush=True)
write_json(OUT/'history-previous-comparisons.json',previous['comparisons'])
