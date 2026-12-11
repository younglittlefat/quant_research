"""Save FIRE56 task and mandate identities before candidate accounts."""
from pathlib import Path
from quant_research.adapters.storage import write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import load_session

ROOT=Path(__file__).resolve().parents[3]
RUN='research-c3171e3edafa4ca8afc1e0bb8ebac48b'
OUT=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
l=MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)
task,_,_=load_session(l)
mandate=l.mandate(l.status()['state'])
assert task['run_id']==RUN and task['round_number']==56 and task['round_scope']
assert task['previous_completed_run_id']=='research-a2b3ce51afa64d5fb07862f1c71af783'
assert task['reference_inheritance']['status']=='inherited'
for p,value in [(REPORT/'receipts/task-start.json',task),(OUT/'mandate.json',mandate)]:
    assert not p.exists(),str(p)
    p.parent.mkdir(parents=True,exist_ok=True)
    write_json(p,value)
print('FIRE56 task, mandate and inherited reference identity saved')
