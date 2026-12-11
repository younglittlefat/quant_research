from pathlib import Path
import json,shutil
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json,file_hash,read_json
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
R=Path.cwd().resolve();run='research-988dee38fadc4c3ea13ef931ea2c4c11';A=R/'artifacts/research-sessions'/run;s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=R)
with session.session_scope(l) as timer,timer.stage('exact_legacy_boundary'):
 sha='54e9377171a94e911f4174fe9db4179bbc53c4c33ea7bf5867d5041098fa6f1e';src=s.resolve(sha);dst=A/'restored-originals/history/I20-mechanism-original.txt';shutil.copyfile(src,dst);assert file_hash(dst)==sha;print('I20',dst.read_text(encoding='utf8'))
 for query in ['iter77','equal risk contribution','jump']:
  result=s.legacy_search(query=query,lane='adaptive_etf_rotation',limit=5);path=A/('legacy-'+query.replace(' ','-')+'.json');write_json(path,result)
  print(query,'truncated',result['results_truncated'],'matches',len(result['matches']))
  for row in result['matches']:
   print(json.dumps(row,ensure_ascii=False)[:2800])