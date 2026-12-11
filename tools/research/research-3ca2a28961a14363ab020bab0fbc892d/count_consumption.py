"""Count actual AER226 role-path account events across all registered attempts."""
from pathlib import Path
import json
from collections import Counter
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN='research-3ca2a28961a14363ab020bab0fbc892d';ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
ITEMS=['AER226-01','AER226-02','AER226-03','AER226-04','AER226-06','AER226-06-R1','AER226-07']
def events(paths):
 rows=[]
 for path in paths:
  for line in path.read_text(encoding='utf-8').splitlines():
   x=json.loads(line)
   if x.get('phase')=='account_result':rows.append({'account_id':x['account_id'],'cache_origin':x.get('cache_origin'),'new_accounts':x.get('new_accounts'),'reused_accounts':x.get('reused_accounts'),'source_path':str(path)})
 return rows
allrows=[];items=[]
for item in ITEMS:
 root=ART/'candidates'/item/'evaluation';rows=events(sorted((root/'run').glob('events-*.jsonl')));books=read_json(root/'accounts.json')
 if item=='AER226-06':
  ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);body,_,_=session.load_session(ledger)
  spec=next(x for x in body['comparisons'] if x['trial_id']=='AER226-BOND_EQUITY_RISK_SHARE-FIXED_BOND-DEVELOPMENT')
  books={role:account for role,account in spec['accounts'].items() if (root/'run/accounts'/account['account_id']/'manifest.json').exists()}
 assert len(rows)==len(books)==(7 if item=='AER226-06' else 9),(item,len(rows),len(books))
 assert Counter(x['account_id'] for x in rows)==Counter(x['account_id'] for x in books.values())
 items.append({'item_id':item,'role_paths':len(rows),'new_accounts':sum(x['new_accounts'] for x in rows),'reused_accounts':sum(x['reused_accounts'] for x in rows),'unique_account_ids':len(set(x['account_id'] for x in rows)),'event_files':[str(p) for p in sorted((root/'run').glob('events-*.jsonl'))]})
 allrows.extend(rows)
representative=events(sorted((ART/'representative/delivery/evidence').glob('events-*.jsonl')))
assert len(representative)==1
summary={'run_id':RUN,'research':{'attempts':items,'role_path_events':len(allrows),'new_accounts':sum(x['new_accounts'] for x in allrows),'reused_accounts':sum(x['reused_accounts'] for x in allrows),'unique_account_ids':len(set(x['account_id'] for x in allrows)),'origins':dict(Counter(x['cache_origin'] for x in allrows))},'representative':{'events':1,'new_accounts':representative[0]['new_accounts'],'reused_accounts':representative[0]['reused_accounts'],'account_id':representative[0]['account_id']},'scope':'Six full nine-role attempts and one seven-role blocked attempt. Repair is same candidate. Reused means actually loaded from the repair run cache, not merely a duplicate identity; NAS readback does not count as economic execution.'}
assert summary['research']['role_path_events']==61 and summary['research']['new_accounts']+summary['research']['reused_accounts']==61
write_json(REPORT/'receipts/account-consumption.json',summary)
print(json.dumps(summary['research'],ensure_ascii=False))

