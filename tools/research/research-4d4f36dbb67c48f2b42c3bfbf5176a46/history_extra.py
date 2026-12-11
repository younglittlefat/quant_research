from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.session import reference
from quant_research.adapters.storage_cli import dispatch
from types import SimpleNamespace
s=CentralStore();refs=[]
h=read_json(OUT/'history.json')['previous_completed_task']
def fetch(ref,label):
    p=verify_ref(ref,ROOT);sha=ref['sha256'];dest=OUT/'history/predecessor'/sha/Path(ref['path']).name
    dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes());assert file_hash(dest)==sha
    refs.append({'label':label,'ref':ref,'readback':reference(dest)})
for d in h['deliveries']:
    for field in ('result_ref','economic_review_ref'):
        if field in d:fetch(d[field],d['item_id']+':'+field)
for field in ('closeout_ref',):
    if field in h:fetch(h[field],field)
queries=('FIRE67','FIRE51-01','FIRE70-04','融资余额下降','付款延迟','派息延迟','到账延迟','最长负','credit_decline_duration','margin_veto')
originals=[];summary=[]
for i,q in enumerate(queries):
    path=OUT/f'history/extra-{i:02}.json';dispatch(SimpleNamespace(action='search',query=q,lane='bank_fire_cashflow',run=None,limit=50,out=path));r=read_json(path)
    summary.append({'query':q,'search_ref':reference(path),'matches':len(r['documents']['matches']),'legacy':len(r['legacy']['matches']),'truncated':r['documents']['truncated']})
    for m in r['documents']['matches']:
        if not any(x in m['path'] for x in ('review','plan.md')):continue
        sha=m['sha256'];p=s.object_path(sha);assert file_hash(p)==sha;dest=OUT/'history/extra-readback'/sha/Path(m['path']).name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes())
        if not any(x['sha256']==sha for x in originals):originals.append({**m,'readback':str(dest)})
    print(q,summary[-1]['matches'],summary[-1]['legacy'],flush=True)
write_json(OUT/'history-extra-originals.json',{'queries':summary,'references':originals,'predecessor_refs':refs,'limitation':'bounded lexical queries, incompleteness/nonhits retained; no novelty proof'})
