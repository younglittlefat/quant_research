"""Persist FIRE55 task and mandate identities before candidate accounts."""
from pathlib import Path
from quant_research.adapters.storage import write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import load_session

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-a2b3ce51afa64d5fb07862f1c71af783'
OUT = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=ROOT)
task, _, _ = load_session(ledger)
mandate = ledger.mandate(ledger.status()['state'])
assert task['run_id'] == RUN and task['round_number'] == 55 and task['round_scope']
assert task['previous_completed_run_id'] == 'research-72edbcb2e5f447c7aa50f53de44eb71e'
assert task['reference_inheritance']['status'] == 'inherited'
for path, value in [(REPORT/'receipts/task-start.json', task), (OUT/'mandate.json', mandate)]:
    assert not path.exists(), str(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, value)
print('FIRE55 task, mandate and inherited reference identity saved')
