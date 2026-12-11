from pathlib import Path
import json
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import load_session, reference, prepare_session
ROOT=Path(__file__).resolve().parents[3]
RUN='research-b57aa1af112048ba8b0798143f370c4f'
OUT=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
l=MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)
b,_,_=load_session(l)
m=l.mandate(l.status()['state'])
assert b['round_number']==48 and b['run_id']==RUN
for p,v in [(REPORT/'receipts/task-start.json',b),(OUT/'mandate.json',m)]:
    assert not p.exists(),str(p)
    write_json(p,v)
print(json.dumps(m,ensure_ascii=False,indent=2))
print('HISTORY KEYS',read_json(OUT/'history.json').keys())
