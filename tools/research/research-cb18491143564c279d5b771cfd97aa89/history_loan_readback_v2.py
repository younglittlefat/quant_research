from common import *
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
s=CentralStore();refs=[]
for p in sorted((OUT/'history').glob('loan-*.json')):
    for m in read_json(p)['legacy']['matches']:
        for e in m.get('evidence',[]):
            sha=e.get('sha256')
            if not sha or any(z['sha256']==sha for z in refs):continue
            d=s.legacy_document(m['run_id'],e['logical_name']);original=Path(d['verified_path']);assert file_hash(original)==sha
            dest=OUT/'history/loan-legacy-readback'/sha/'contract.json';dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(original.read_bytes())
            assert file_hash(dest)==sha;body=read_json(dest)
            refs.append({'run_id':m['run_id'],'document':e['document'],'sha256':sha,'readback':str(dest),'resolved':str(original)})
write_json(OUT/'history-loan-legacy-readback.json',{'references':refs,'nonhits_not_novelty':True});print('legacy exact contracts restored',len(refs),flush=True)
