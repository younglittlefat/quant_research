"""Count actual account_result events, not deduplicated identities or NAS readback."""
from pathlib import Path
import json
from collections import Counter
from quant_research.adapters.storage import read_json,write_json
ROOT=Path.cwd().resolve();RUN='research-47c857de41fc4649acc0af245b2c6426';ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
defs=read_json(ART/'frozen-designs.json')['definitions']
def read_events(paths):
 rows=[]
 for path in paths:
  for line in path.read_text(encoding='utf-8').splitlines():
   row=json.loads(line)
   if row.get('phase')=='account_result':
    rows.append({'account_id':row['account_id'],'cache_origin':row.get('cache_origin'),
      'new_accounts':row.get('new_accounts'),'reused_accounts':row.get('reused_accounts'),
      'at':row.get('at'),'source_path':str(path)})
 return rows
research=[];items=[]
for d in defs:
 root=ART/'candidates'/d['item_id']/'evaluation'
 paths=sorted((root/'run').glob('events-*.jsonl'))
 rows=read_events(paths)
 accounts=read_json(root/'accounts.json')
 assert len(rows)==len(accounts)==9
 assert Counter(row['account_id'] for row in rows)==Counter(item['account_id'] for item in accounts.values())
 research+=rows;items.append({'item_id':d['item_id'],'events':len(rows),'new':sum(x['new_accounts'] for x in rows),
   'reused':sum(x['reused_accounts'] for x in rows),'unique_account_ids':len(set(x['account_id'] for x in rows)),
   'event_files':[str(p) for p in paths]})
representative=read_events(sorted((ART/'representative/delivery/evidence').glob('events-*.jsonl')))
assert len(representative)==1
summary={'run_id':RUN,'research':{'items':items,'events':len(research),
  'new':sum(x['new_accounts'] for x in research),'reused':sum(x['reused_accounts'] for x in research),
  'unique_account_ids':len(set(x['account_id'] for x in research)),
  'origins':dict(Counter(x['cache_origin'] for x in research)),
  'duplicate_identity_counts':{k:v for k,v in Counter(x['account_id'] for x in research).items() if v>1}},
 'representative':{'events':len(representative),'new':sum(x['new_accounts'] for x in representative),
  'reused':sum(x['reused_accounts'] for x in representative),'account_id':representative[0]['account_id']},
 'claim':'All 45 role-path account_result events are native computations in output-specific RunStore. Repeated Base/strong-control identities are still recomputed across runs, not cache reuse. NAS readback and load_account do not count as strategy computations.'}
assert summary['research']['new']==45 and summary['research']['reused']==0
write_json(REPORT/'receipts/account-consumption.json',summary)
print(json.dumps({k:summary['research'][k] for k in ['events','new','reused','unique_account_ids','origins']},ensure_ascii=False))
