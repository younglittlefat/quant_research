from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
p=ROOT/'reports/fire-ten-rounds-20261001-b/receipts/round-01/current-check.json';b=read_json(p);refs=[]
def scan(x):
    if isinstance(x,dict):
        if 'path' in x and 'sha256' in x and 'FIRE59-04' in x['path']:refs.append(x)
        for v in x.values():scan(v)
    elif isinstance(x,list):
        for v in x:scan(v)
scan(b);s=CentralStore();result=[]
for r in refs:
    p=s.resolve(r['sha256']);assert file_hash(p)==r['sha256'];dest=OUT/'history/readback'/r['sha256']/Path(r['path']).name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes());assert file_hash(dest)==r['sha256'];result.append({**r,'readback':str(dest)})
assert result;write_json(OUT/'history-f59-04-original.json',{'refs':result,'reason':'Same min family but companyannual borrower cash versus stockcredit reporteddaily correlation; primary formula not repeated.'});print('F59-04 exact native review NAS SHA readback',result,flush=True)
