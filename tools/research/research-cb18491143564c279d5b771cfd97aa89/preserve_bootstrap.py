from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
refs=[]
for p in (ROOT/'artifacts/fire72-bootstrap').rglob('*'):
    if not p.is_file():continue
    dest=OUT/'bootstrap-evidence'/p.relative_to(ROOT/'artifacts/fire72-bootstrap');dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes());assert file_hash(dest)==file_hash(p);refs.append({'original':str(p),'preserved':str(dest),'sha256':file_hash(dest)})
r=read_json(OUT/'history/readback/4b401a60a689c6fa8421bb90d8467ae0983207c51ad87f42bc123fc0ead882ee/economic-review.json')['report_ref'];s=CentralStore();p=s.resolve(r['sha256']);dest=OUT/'history/readback'/r['sha256']/'review.md';dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes());assert file_hash(dest)==r['sha256']
write_json(OUT/'bootstrap-preservation.json',{'references':refs,'F59_04_exact_readable_NAS_ref':{**r,'readback':str(dest)},'no_directory_removed':True});print('bootstrap and exact F59-04 readable review preserved',len(refs),flush=True)
