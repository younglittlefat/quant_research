from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
s=CentralStore();h=read_json(OUT/'history.json');previous=h['previous_completed_task'];rows=[]
for i in range(1,6):
    item=f'FIRE74-{i:02}';ds=[d for d in previous['deliveries'] if item in d['item_id'] and d.get('economic_review_ref')];d=ds[-1];ref=d['economic_review_ref'];path=s.resolve(ref['sha256']);assert file_hash(path)==ref['sha256'];m=read_json(path)
    dest=OUT/'history/latest'/item;dest.mkdir(parents=True,exist_ok=True);(dest/'economic-review.json').write_bytes(path.read_bytes())
    print(item,'LATEST MACHINE',ref['sha256'],'KEYS',list(m),flush=True)
    rr=m.get('report_ref',m.get('report'))
    if isinstance(rr,dict) and 'sha256'in rr:
        p=s.resolve(rr['sha256']);assert file_hash(p)==rr['sha256'];(dest/'review.md').write_bytes(p.read_bytes());body=p.read_text(encoding='utf-8');print(body[body.find('## 机制'):],flush=True)
    else:
        print(m.get('analysis'),flush=True)
    rows.append({'item':item,'delivery':d,'machine':ref,'report':rr,'restored':str(dest)})
write_json(OUT/'history-latest-originals.json',{'previous_completed':previous.get('run_id'),'rows':rows,'selection':'last delivery peritem actual economic_review ref in newtask history original; NAS verified not filename guessed'})
