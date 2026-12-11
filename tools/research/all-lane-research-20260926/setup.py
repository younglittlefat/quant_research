"""Read-only five-lane baseline and new parent coordination clock."""
from pathlib import Path
import subprocess
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import ResearchTiming, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import REGISTRY
ROOT = Path(__file__).resolve().parents[3]
RUN = 'all-lane-research-20260926'
REPORT = ROOT / 'reports' / RUN
assert not (REPORT / 'receipts/setup.json').exists()
timer = ResearchTiming(ROOT / 'artifacts' / RUN / 'timing.jsonl', run_id=RUN, lane='cross_lane')
timer.start_task()
span = timer.start_stage('serial_research_coordination_and_acceptance')
store = CentralStore()
rows, previous = {}, {}
for lane in REGISTRY:
    ledger = MySQLResearchLedger(lane, workspace=ROOT)
    state = ledger.status()['state']
    assert not state['lease'] and not any(t['status'] in ('planned', 'running', 'retryable') for t in state['trials'].values())
    check = ledger.preflight()
    assert check['status'] == 'passed'
    completed = store.latest_completed_session(lane)
    assert completed
    old = completed[0]
    assert old['status'] == 'completed'
    store.resolve(old['closeout_ref']['sha256'])
    previous[lane] = old['run_id']
    rows[lane] = {'next_round': ledger.handoff(compact=True)['next_round'], 'preflight': check,
                  'initial_cash': ledger.mandate(state)['execution']['initial_cash'],
                  'no_lease_or_pending': True}
    print(lane, rows[lane]['next_round'], previous[lane], 'ready', flush=True)
result = {'lanes': rows, 'previous_completed_tasks': previous, 'runtime_identity': runtime_identity(),
          'main_start': subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip(),
          'production_scheduler_sha256': file_hash(Path('D:/git/backtesting/config/local/daily_signal_scheduler.yaml')),
          'span_id': span, 'clock_note': 'Initial reading and setup before this parent clock were not measured.'}
write_json(REPORT / 'receipts/setup.json', result)
store.archive_evidence([reference(REPORT / 'receipts/setup.json')], ROOT)