"""Read-only lane readiness and parent coordination clock for the authorized round."""
from pathlib import Path
import subprocess
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import ResearchTiming, read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import REGISTRY

ROOT = Path(__file__).resolve().parents[3]
RUN = 'three-lane-research-20260925'
REPORT = ROOT / 'reports' / RUN
PREVIOUS = {'adaptive_etf_rotation': 'research-47c857de41fc4649acc0af245b2c6426',
            'bank_fire_cashflow': 'research-504e37ca676f4572b8c3d0f94d402e40',
            'trend_following': 'research-b053e93cc52a436382eaa3b7f227258c'}
assert not (REPORT / 'receipts/setup.json').exists()
store = CentralStore()
rows = {}
for lane in REGISTRY:
    ledger = MySQLResearchLedger(lane, workspace=ROOT)
    state = ledger.status()['state']
    assert not state['lease'] and not any(t['status'] in ('planned', 'running', 'retryable') for t in state['trials'].values())
    check = ledger.preflight()
    assert check['status'] == 'passed'
    if lane in PREVIOUS:
        old, revision = store.get('research_session', lane + '/' + PREVIOUS[lane])
        assert old['status'] == 'completed'
        store.resolve(old['closeout_ref']['sha256'])
    rows[lane] = {'next_round': ledger.handoff(compact=True)['next_round'], 'preflight': check,
                  'initial_cash': ledger.mandate(state)['execution']['initial_cash'],
                  'no_lease_or_pending': True}
    print(lane, rows[lane]['next_round'], 'ready', flush=True)
old_receipt = read_json(ROOT / 'reports/research-efficiency-round11/receipts/temporary-scripts-preserved.json')
old_root = Path('D:/git/quant-research-worktrees/round11-dev')
preserved = Path('D:/quant-research-cleanup/20260923/research-efficiency-round11/round11-dev')
for ref in old_receipt['files']:
    assert file_hash(preserved / Path(ref['path']).relative_to(old_root)) == ref['sha256']
store.resolve_many(ref['sha256'] for ref in old_receipt['files'])
timer = ResearchTiming(ROOT / 'artifacts' / RUN / 'timing.jsonl', run_id=RUN, lane='cross_lane')
timer.start_task()
span = timer.start_stage('serial_research_coordination_and_acceptance')
result = {'lanes': rows, 'previous_completed_tasks': PREVIOUS, 'runtime_identity': runtime_identity(),
          'main_start': subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip(),
          'production_scheduler_sha256': file_hash(Path('D:/git/backtesting/config/local/daily_signal_scheduler.yaml')),
          'old_temporary_files': {'count': len(old_receipt['files']), 'directory': str(preserved / 'tools/tmp'),
                                  'NAS_readback': True, 'deleted': 0},
          'span_id': span, 'clock_note': 'Initial reading and setup before this parent clock were not measured.'}
write_json(REPORT / 'receipts/setup.json', result)
store.archive_evidence([reference(REPORT / 'receipts/setup.json')], ROOT)
