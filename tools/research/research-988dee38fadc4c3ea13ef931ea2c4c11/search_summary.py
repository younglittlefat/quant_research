from pathlib import Path
import json
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity import session
ROOT=Path.cwd();A=ROOT/'artifacts/research-sessions/research-988dee38fadc4c3ea13ef931ea2c4c11'
for f in sorted(A.glob('search-??.json')):
 v=read_json(f);print(f.name)
 for sec in ('current','legacy','continuous','documents'):
  x=v[sec];print(sec, 'keys',list(x) if isinstance(x,dict) else type(x).__name__)
  y=x.get('matches',x.get('results',x.get('documents',[]))) if isinstance(x,dict) else x
  if isinstance(y,list):
   for row in y[:4]:
    keep={k:val for k,val in row.items() if k in ('item_id','trial_id','run_id','logical_name','name','source','sha256','path','ref','evidence_ref','evidence_refs','title','mechanism')}
    print(json.dumps(keep,ensure_ascii=False)[:1700])