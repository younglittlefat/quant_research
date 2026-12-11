"""Record the terminal zero-account REPAIR1 failure without claiming an economic review."""
from pathlib import Path
import json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.adapters.storage import write_json

ROOT = Path.cwd().resolve()
RUN = 'research-1583e8987c014d4fa4baabee11314095'
TID = 'AER235-DURATION_COST_HURDLE-DEVELOPMENT-REPAIR1'
REPORT = ROOT / 'reports' / RUN / 'candidates' / 'AER235-02-R1'
ART = ROOT / 'artifacts' / 'research-sessions' / RUN
ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
trial = ledger.status()['state']['trials'][TID]
assert trial['status'] == 'blocked'
assert trial['outcome']['status'] == 'infrastructure_failure'
assert not (ART / 'candidates' / 'AER235-02-R1' / 'evaluation').exists()
ref = session.reference(REPORT / 'review-zero-account-failure.md')
with session.session_scope(ledger) as timer, timer.stage('failure_delivery'):
    delivery = session.record_delivery(
        ledger, item_id='AER235-02-R1-zero-account', trial_id=TID,
        classification='variant', status='blocked', result_ref=ref)
    summary = {'ref': ref, 'scope': 'Zero new accounts; output directory missing before target parquet.'}
    ledger.reflect({
        'trial_id': TID,
        'observed': 'Zero new accounts: evaluator failed before target parquet because output directory was absent.',
        'explanation': 'Implementation error only; no repaired strategy returns or control comparison exist.',
        'next_action': 'REPAIR2 was registered with the output directory created and the same economics.',
        'memory_application': 'Keep original AER235-02 four-account failure and its corrected order-count review; REPAIR1 adds no economic evidence.',
        'failure_boundary': 'No new account, return, risk estimate or economic review can be inferred from REPAIR1.',
        'learning_refs': [ref],
        'asset_attribution': summary, 'regime_attribution': summary,
        'bad_windows': summary, 'concentration': summary,
        'information_clock': 'No execution; original T-close and T+1/T+2 rules remain.',
        'control_findings': summary})
    progress = session.task_progress(ledger)
    write_json(ART / 'progress.json', progress)
print(json.dumps({'delivery': delivery, 'N': progress['N'], 'M': progress['M'],
                  'R': progress['R'], 'ready': progress['ready']}, ensure_ascii=False))
