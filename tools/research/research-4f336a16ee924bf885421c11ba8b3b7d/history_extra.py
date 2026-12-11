from common import *
from types import SimpleNamespace
from quant_research.adapters.storage_cli import dispatch
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json,read_json,file_hash
s=CentralStore();refs=[]
queries=('transition_entropy','条件熵','行业敏感','行业beta','价格陈旧','零收益','折旧摊销','现金利润差','调节残差')
for i,q in enumerate(queries):
    path=OUT/f'history/extra-search-{i:02}.json';dispatch(SimpleNamespace(action='search',query=q,lane=None,run=None,limit=75,out=path));r=read_json(path)
    print('extra',q,len(r['documents']['matches']),len(r['legacy']['matches']),r['documents']['truncated'],flush=True)
paths=[
 'reports/research-0938b891320f4b1d9956864889b27917/candidates/FIRE67-05/review.md',
 'reports/research-38381bda386d486ba71bc6c91848bf38/candidates/FIRE65-04/review.md',
 'reports/research-0c4ab69b1e1c4eb988c76472f858487f/candidates/FIRE70-04/review.md',
 'reports/research-7144178bc9e640c881c0cd5beac48f7d/candidates/FIRE51-03/review.md',
 'reports/research-c5ede6d6e26342ce89d883fe4368189f/candidates/FIRE68-04/review.md',
 'reports/research-0d4f356739444377a9715bd929d3f4c9/candidates/FIRE49-05/review.md',
 'reports/research-b57aa1af112048ba8b0798143f370c4f/candidates/FIRE48-03/review.md',
 'reports/research-f48dd1bfd38549578a63e1fe48607831/candidates/FIRE45-03/review.md',
 'tools/research/research-7ec7c15ba1d446e998a0b04316d757be/study.py',
 'reports/research-b053e93cc52a436382eaa3b7f227258c/candidates/return_skew/review.md',
 *[f'reports/research-7afc15b58d80462b8ad047f3257504db/candidates/FIRE74-{i:02}/review'+('-vote-v4.md' if i==4 else '-classification-v3.md' if i in (2,3) else '-company-action-v2.md' if i==1 else '.md') for i in range(1,6)]]
for rel in paths:
    p=ROOT/rel
    if not p.exists():
        # Resolve the actual final filename from the task projection, preserve old files too.
        choices=sorted(p.parent.glob('review*.md'));p=choices[-1] if choices else p
    if not p.exists():raise FileNotFoundError(p)
    sha=file_hash(p);original=s.resolve(sha);assert file_hash(original)==sha
    dest=OUT/'history/precise-readback'/sha/p.name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(original.read_bytes());assert file_hash(dest)==sha
    refs.append({'path':str(p),'sha256':sha,'NAS_original':str(original),'readback':str(dest)})
write_json(OUT/'history-extra-originals.json',{'queries':queries,'references':refs,'coverage':'Specific preserved historical definitions and reviewed final boundaries, read via registered NAS SHA. Missing/lexicalsearch nohit do not prove novelty.'})
print('specific NAS originals',len(refs),flush=True)
