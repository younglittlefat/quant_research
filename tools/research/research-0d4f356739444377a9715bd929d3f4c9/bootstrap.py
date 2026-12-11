from pathlib import Path
from quant_research.adapters.storage import write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import load_session

ROOT=Path(__file__).resolve().parents[3]
RUN='research-0d4f356739444377a9715bd929d3f4c9'
OUT=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
l=MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)
b,_,_=load_session(l)
m=l.mandate(l.status()['state'])
assert b['round_number']==49 and b['run_id']==RUN
assert b['previous_completed_run_id']=='research-b57aa1af112048ba8b0798143f370c4f'
assert b['reference_inheritance']['status']=='inherited'
for p,v in [(REPORT/'receipts/task-start.json',b),(OUT/'mandate.json',m)]:
    assert not p.exists(),str(p)
    write_json(p,v)
print('FIRE49 mandate and task original saved, 1872 reference inherited')
