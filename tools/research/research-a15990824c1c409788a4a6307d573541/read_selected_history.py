from common import *
import json
l=ledger();records=[]
for run,logical in [('20260909_equity_market_neutral_emn52_broad_mainboard_formal','research_item_contracts.json'),('20260715_equity_market_neutral_iter51_fundamental_surprise_forensic_diffusion','research_item_contracts.json')]:
 o=l.store.legacy_document(run,logical);p=OUT/'history'/f'{run}.json';freeze(p,o);records.append(session.reference(p));print(run)
 def visit(x):
  if isinstance(x,dict):
   if 'formula' in x:print({k:v for k,v in x.items() if k in ['item_id','formula','title','mechanism','timing']})
   for v in x.values():visit(v)
  elif isinstance(x,list):
   for v in x:visit(v)
 visit(o)
for q in ['momentum','volume']:
 o=read_json(OUT/f'search-exact-{q}.json')
 for m in o.get('legacy',{}).get('matches',[]):
  refs=[r for r in m['evidence'] if r.get('uri')]
  if not refs:continue
  ref=refs[0];p=l.store.resolve(ref['sha256']);s=p.read_text(encoding='utf8');records.append({'sha256':ref['sha256'],'path':str(p)})
  try:obj=json.loads(s)
  except ValueError:print(s[:4000]);continue
  print('ORIGINAL',m['run_id'])
  def selected(x):
   if isinstance(x,dict):
    if any(w in json.dumps(x,ensure_ascii=False).lower() for w in ['momentum','volume','persistent','turnover']):
     if any(k in x for k in ['formula','item_id','mechanism_id']):print(json.dumps(x,ensure_ascii=False)[:2000])
     else:
      for v in x.values():selected(v)
   elif isinstance(x,list):
    for v in x:selected(v)
  selected(obj)
freeze(OUT/'history-selected-originals.json',records)
