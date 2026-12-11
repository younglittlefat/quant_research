from common import *
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json,file_hash
s=CentralStore();refs=[]
for p in (Path(__file__).with_name('sources.py'),Path(__file__).with_name('source_audit.py'),Path(__file__).with_name('policy.py'),OUT/'source-audit.json',REPORT/'direction-draft-v1.md'):
    digest=file_hash(p);dest=OUT/'direction-v1-preserved'/digest/p.name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes());assert file_hash(dest)==digest
    s.stage_object(p,expected=digest);refs.append({'path':str(p),'sha256':digest,'preserved':str(dest)})
write_json(OUT/'direction-v1-preservation.json',{'references':refs,'zero_targets':True,'zero_candidate_accounts':True,'reason':'Margin postcondition pair count correction and parent pre-return direction review; original bytes kept.'})
t=Path(__file__).with_name('sources.py').read_text(encoding='utf8').replace("keep&=(v.sum(0)>=90)&(negative.sum(0)>=15)","pairs=v[1:]&v[:-1];keep&=(v.sum(0)>=90)&(pairs.sum(0)>=60)&(negative.sum(0)>=15);fields['pairs']=pairs")
Path(__file__).with_name('sources_v2.py').write_text(t,encoding='utf8')
t=Path(__file__).with_name('source_audit.py').read_text(encoding='utf8').replace('from sources import','from sources_v2 import').replace("OUT/'source-audit.json'","OUT/'source-audit-v2.json'").replace("with_name('sources.py')","with_name('sources_v2.py')")
Path(__file__).with_name('source_audit_v2.py').write_text(t,encoding='utf8')
print('Five v1 originals NAS preserved; sources_v2 recomputes all-margin true pairs before60 check',flush=True)
