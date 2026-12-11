from common import *
import json,shutil
l=ledger();h=read_json(OUT/'history.json');records=[]
# Old legacy body hash is not a qr_object identity. Resolve archived wrapper bytes instead.
p=l.store.resolve('50620babe550f644b94bb65863145b3da2dc942b6179765aee521ae66f6477d6')
records.append({'kind':'EMN51-contracts','sha256':file_hash(p),'resolved':str(p),'items_read':len(read_json(p)['body']['items'])})
for d in h['previous_completed_task']['deliveries']:
 for name in ['economic_review_ref','result_ref']:
  if name in d:
   ref=d[name];p=l.store.resolve(ref['sha256']);o=read_json(p)
   records.append({'kind':'previous_'+name,'ref':ref,'resolved':str(p),'read':True})
for q in sorted(OUT.glob('search-exact-*.json')):
 o=read_json(q);print('QUERY',q.name)
 for m in o.get('legacy',{}).get('matches',[]):
  print(json.dumps(m,ensure_ascii=False)[:2500])
  for ref in m.get('files',[]):
   if ref.get('sha256'):
    try:
     p=l.store.resolve(ref['sha256']);content=p.read_text(encoding='utf8');records.append({'kind':'search_original','ref':ref,'resolved':str(p),'read':True})
     print('TEXT',content[:12000])
    except Exception as e:records.append({'ref':ref,'error':str(e)})
 for m in o.get('current',[]):
  ref={'path':m.get('detail'),'sha256':m.get('detail_sha256')}
  ep=m.get('evidence');print('MEMORY',m['item_id'],m.get('judgment'))
  if ep:
   sources=l.store.sources('quant-research:'+ep) if hasattr(l.store,'sources') else []
for item in ['E53-12','E53-14','E53-15']:
 p=ROOT/'reports/second-pass-v1/items'/f'{item}.md';ref=session.reference(p);resolved=l.store.resolve(ref['sha256']);print(item,resolved.read_text(encoding='utf8'))
 records.append({'kind':'parent_report','ref':ref,'read':True})
freeze(OUT/'history-originals-read-v2.json',records)
