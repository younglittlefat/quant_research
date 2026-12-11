"""Save FIRE50 central task and mandate identities before candidate execution."""
from pathlib import Path
from quant_research.adapters.storage import write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import load_session

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-810cc2b08fa9420cae4ecaa419e3599f'
OUT = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=ROOT)
task, _, _ = load_session(ledger)
mandate = ledger.mandate(ledger.status()['state'])
assert task['run_id'] == RUN and task['round_number'] == 50
assert task['previous_completed_run_id'] == 'research-0d4f356739444377a9715bd929d3f4c9'
assert task['reference_inheritance']['status'] == 'inherited'
for path, value in [(REPORT / 'receipts/task-start.json', task), (OUT / 'mandate.json', mandate)]:
    assert not path.exists(), str(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, value)
print('FIRE50 task, mandate and inherited reference identity saved')
