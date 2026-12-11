from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
s=CentralStore();rows=[]
for f in sorted((OUT/'history').glob('search-*.json')):
 b=read_json(f);q=b['legacy'].get('query',b['documents']['query'])
 for m in b['legacy']['matches']:
  print('HIT',q,m.get('run_id'),m.get('lane'),flush=True)
  for x in m.get('evidence',[]):
   if 'contract' not in x.get('logical_name','') and 'mechanism' not in x.get('logical_name',''):continue
   sha=x['sha256']
   if any(r['sha256']==sha for r in rows):continue
   dest=OUT/'history/legacy'/sha/'database-projection.json';dest.parent.mkdir(parents=True,exist_ok=True)
   doc=s.legacy_document(m['run_id'],x['logical_name']);write_json(dest,doc)
   text=__import__('json').dumps(doc.get('body'),ensure_ascii=False) if 'body' in doc else Path(doc['path']).read_text(encoding='utf-8')
   j=text.find(str(q));print('CONTEXT',sha,text[max(0,j-1000):j+2500] if j>=0 else text[:500],flush=True)
   rows.append({'query':q,'sha256':sha,'source':x,'readback':str(dest)})
# actual native previous frozen plans and original results via SHA, not their index.
prior=Path('D:/quant-research-cleanup/20261002/fire-ten-rounds/quant-research-fire-ten-20261002-07/artifacts/research-sessions/research-4f336a16ee924bf885421c11ba8b3b7d')
for i in range(1,6):
 item=f'FIRE75-{i:02}'
 for name in ['plan.json',f'items/{item}/result.json']:
  hint=prior/'campaign'/item/'bank_fire_cashflow'/name;sha=file_hash(hint);p=s.resolve(sha);assert file_hash(p)==sha;dest=OUT/'history/previous/native'/item/Path(name).name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes());body=read_json(p)
  print('NATIVE ORIGINAL',item,name,'keys',list(body),'design',body.get('design',body.get('experiments')),'qualification',body.get('qualification'),'interventions',body.get('interventions'),flush=True)
  rows.append({'item':item,'name':name,'sha256':sha,'preserved_hint':str(hint),'readback':str(dest)})
write_json(OUT/'history-extra-originals.json',{'rows':rows,'scope':'read actual native priorplans/results and exact relevant legacy evidence; no separate FIRE75 officialtrials registered'})
