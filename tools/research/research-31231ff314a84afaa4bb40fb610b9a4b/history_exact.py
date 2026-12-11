from common import *
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
s=CentralStore();refs=[]
paths=['reports/second-pass-v1/items/F40-07.md','reports/research-719e6baea4d447dbbbfcebf603489589/candidates/FIRE-R8-05/review.md','reports/research-b053e93cc52a436382eaa3b7f227258c/plan.md','reports/research-b053e93cc52a436382eaa3b7f227258c/candidates/return_skew/review.md','reports/research-0938b891320f4b1d9956864889b27917/plan-v3.md','reports/research-4f336a16ee924bf885421c11ba8b3b7d/plan.md']
for name in paths:
 hint=ROOT/name;sha=file_hash(hint);p=s.resolve(sha);assert file_hash(p)==sha;d=OUT/'history/exact'/sha/hint.name;d.parent.mkdir(parents=True,exist_ok=True);d.write_bytes(p.read_bytes());refs.append({'original':{'path':str(hint),'sha256':sha},'restored':str(d)})
 print('EXACT',name,p.read_text(encoding='utf-8'),flush=True)
h=read_json(OUT/'history.json');previous=h['previous_completed_task'];seen=set()
def walk(x):
 if isinstance(x,dict):
  if x.get('sha256') and x.get('path'):
   sha=x['sha256']
   if sha not in seen:
    seen.add(sha);p=s.resolve(sha);assert file_hash(p)==sha;d=OUT/'history/previous/refs'/sha/Path(x['path']).name;d.parent.mkdir(parents=True,exist_ok=True);d.write_bytes(p.read_bytes());refs.append({'original':x,'restored':str(d)})
    if d.suffix in ['.json','.md']:print('PREVIOUS RAW',d.name,p.read_text(encoding='utf-8'),flush=True)
  else:
   for v in x.values():walk(v)
 elif isinstance(x,list):
  for v in x:walk(v)
walk(previous['comparisons'])
write_json(OUT/'history-exact-originals.json',{'refs':refs,'previous_comparisons':previous['comparisons'],'previous_trial_count':len(h.get('trials',[])),'scope':'full native campaign/comparison originalrefs via taskhistory;previous has no separatelyregisteredtrials'})
