from pathlib import Path
import json,shutil
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN='research-aee5a528de5740fd88718f5b67d62df8';ART=ROOT/'artifacts/research-sessions'/RUN
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
for name in ['search-autocorrelation.json','search-tail.json']:
 data=read_json(ART/name)
 print(name,[(x['run_id'],[(y['logical_name'],y['sha256']) for y in x['evidence']]) for x in data['legacy']['matches']])
rows=[]
for sha in ['6f50667069ba4d0bbcde181d20c3b7a5bda986848ebbb5c99c07fba3abfc8504','a62b3fffb729b4dec9a8be9704926aa76407aa96e5b509bc130fa5a9fc9fc83d']:
 try:
  src=l.store.resolve(sha);p=ART/'history-originals'/(sha+'.txt');shutil.copyfile(src,p)
  assert file_hash(p)==sha;rows.append(session.reference(p))
  text=p.read_text(encoding='utf-8-sig')
  print(sha,text[:14000])
 except Exception as exc:print(type(exc).__name__,str(exc))
write_json(ART/'history-extra-originals.json',{'refs':rows,'searches':[session.reference(ART/x) for x in ['search-autocorrelation.json','search-tail.json']]})
