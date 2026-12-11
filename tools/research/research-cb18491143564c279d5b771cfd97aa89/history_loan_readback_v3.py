from common import *
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
s=CentralStore();refs=[]
old=Path(__file__).with_name('history_loan_readback_v2.py');sha=file_hash(old);s.stage_object(old,expected=sha)
dest=OUT/'failed-source-helpers-v2'/sha/old.name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(old.read_bytes())
for p in sorted((OUT/'history').glob('loan-*.json')):
    for m in read_json(p)['legacy']['matches']:
        for e in m.get('evidence',[]):
            sha=e.get('sha256')
            if not sha or any(z['declared_original_sha256']==sha for z in refs):continue
            d=s.legacy_document(m['run_id'],e['logical_name'])
            dest=OUT/'history/loan-legacy-readback'/sha/'central-document-response.json';write_json(dest,d)
            # Inline SQL original body is returned by the owning central API.
            # Serialization of this new receipt need not equal historical file SHA.
            refs.append({'run_id':m['run_id'],'document':e['document'],'declared_original_sha256':sha,'response_ref':{'path':str(dest),'sha256':file_hash(dest)},'original_bytes_verified':False,'source':d['source'],'limitation':'Owning MySQL inline body obtained; original file hash was not registered in qr_object. Exact historical serialized bytes not inferred.'})
write_json(OUT/'history-loan-legacy-readback.json',{'references':refs,'nonhits_not_novelty':True,'source_helper_v2_failure':'KeyError verified_path; API returns inline body or path. v2 bytes/log retained, v3 owns truthfully distinct receipt serialization.'})
print('central legacy inline contracts read',len(refs),flush=True)
