from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
s=CentralStore();h=read_json(OUT/'history.json');previous=h['previous_completed_task'];refs=[]
dest=OUT/'history/previous';dest.mkdir(parents=True,exist_ok=True)
def restore(ref,label):
    p=s.resolve(ref['sha256']);assert file_hash(p)==ref['sha256']
    d=dest/label;d.parent.mkdir(parents=True,exist_ok=True);d.write_bytes(p.read_bytes())
    refs.append({'label':label,'original':ref,'restored':str(d)})
    return read_json(p) if d.suffix=='.json' else p.read_text(encoding='utf-8')
for i in range(1,6):
    item=f'FIRE76-{i:02}';ds=[d for d in previous['deliveries'] if item in d['item_id'] and d.get('economic_review_ref')];d=ds[-1]
    m=restore(d['economic_review_ref'],item+'/economic-review.json');report=m.get('report_ref',m.get('report'))
    body=restore(report,item+'/review.md');print(body,flush=True)
for k in ('trials','campaigns'):
    print('PREVIOUS',k,previous.get(k),flush=True)
    for j,x in enumerate(previous.get(k,[])):
        if isinstance(x,dict):
            for z,r in x.items():
                if isinstance(r,dict) and r.get('sha256') and r.get('path'):
                    v=restore(r,f'{k}/{j}-{z}.json');print('ORIGINAL',k,j,z,v,flush=True)
write_json(OUT/'history-entry-originals.json',{'previous_run':previous['run_id'],'refs':refs,'history_ref':h.get('history_ref'),'previous_keys':list(previous),'selected_latest_delivery_per_item':True})
print('previous keys',list(previous),'restored',len(refs),flush=True)

