"""Seal the authorized five-lane round after native acceptance and preserving retirement."""
from datetime import datetime
from pathlib import Path
import json
import shutil
import subprocess
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import ResearchTiming, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import REGISTRY

ROOT = Path(__file__).resolve().parents[3]
RUN = 'all-lane-research-20260926'
REPORT = ROOT / 'reports' / RUN
assert not (REPORT / 'completion.json').exists()
store = CentralStore()
setup = read_json(REPORT / 'receipts/setup.json')
accepted = []
for lane in ('adaptive_etf_rotation', 'bank_fire_cashflow', 'trend_following', 'equity_market_neutral', 'financial_sector_tactical_allocation'):
    a = read_json(REPORT / 'receipts' / (lane + '-acceptance.json'))
    current = read_json(REPORT / 'receipts' / (lane + '-current-check.json'))
    retired = read_json(REPORT / 'receipts' / (lane + '-retirement.json'))
    body, revision = store.get('research_session', lane + '/' + a['run_id'])
    assert body['status'] == 'completed' and revision == a['session_revision'] == current['session_revision']
    assert a['ready'] and a['N'] >= 5 and a['M'] == a['R'] > 0
    assert current['previous_completed_run_id'] == setup['previous_completed_tasks'][lane]
    assert retired['status'] == 'preserved_and_pruned' and retired['post_move_NAS_readback']
    assert not Path(retired['source']).exists() and Path(retired['preserved_destination']).is_dir()
    store.resolve_many(r['sha256'] for r in a['checked_refs'])
    closeout = read_json(store.resolve(body['closeout_ref']['sha256']))
    events = [json.loads(line) for line in store.resolve(closeout['final_clock']['sha256']).read_text(encoding='utf-8').splitlines() if line.strip()]
    finished = max(e['at'] for e in events if e['event'] == 'task_finished' and e['run_id'] == body['run_id'])
    accepted.append({'lane': lane, 'run_id': body['run_id'], 'round_number': body['round_number'],
                     'N': a['N'], 'M': a['M'], 'R': a['R'], 'registered_comparisons': len(current['checks']),
                     'started_at': body['started_at'],
                     'finished_at': finished, 'closeout_ref': body['closeout_ref'],
                     'acceptance_ref': reference(REPORT / 'receipts' / (lane + '-acceptance.json')),
                     'current_check_ref': reference(REPORT / 'receipts' / (lane + '-current-check.json')),
                     'retirement_ref': reference(REPORT / 'receipts' / (lane + '-retirement.json'))})
for first, second in zip(accepted, accepted[1:]):
    assert datetime.fromisoformat(first['finished_at']) <= datetime.fromisoformat(second['started_at'])
lanes = {}
for lane in REGISTRY:
    ledger = MySQLResearchLedger(lane, workspace=ROOT)
    state = ledger.status()['state']
    assert not state['lease'] and not any(t['status'] in ('planned', 'running', 'retryable') for t in state['trials'].values())
    checked = ledger.preflight()
    assert checked['status'] == 'passed'
    lanes[lane] = {'preflight': checked, 'next_round': ledger.handoff(compact=True)['next_round'],
                   'no_lease_or_pending': True}
scheduler_sha = file_hash(Path('D:/git/backtesting/config/local/daily_signal_scheduler.yaml'))
assert scheduler_sha == setup['production_scheduler_sha256']
worktrees = subprocess.check_output(['git', '-C', str(ROOT), 'worktree', 'list', '--porcelain'], text=True)
assert all(name not in worktrees for name in ('sep26-aer224', 'sep26-fire48', 'sep26-trend61', 'sep26-equity56', 'sep26-fsta9'))
assert 'quant-research-r3-acceptance' in worktrees
current_runtime = runtime_identity()
continuation = read_json(REPORT / 'receipts/fsta-monthly-runtime.json')
assert continuation['previous_runtime_identity'] == read_json(REPORT / 'receipts/implementation-calendar-runtime.json')['runtime_identity']
assert current_runtime == continuation['runtime_identity']
assert all(row['economic_state_preserved'] for row in continuation['lanes'])
verification = {'status': 'passed', 'accepted_research': accepted, 'serial_research': True, 'lanes': lanes,
                'runtime_identity': current_runtime, 'production_scheduler_sha256': scheduler_sha,
                'worktrees': worktrees, 'main_before_final_receipt': subprocess.check_output(
                    ['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip()}
write_json(REPORT / 'receipts/final-parent-verification.json', verification)
clock_path = ROOT / 'artifacts' / RUN / 'timing.jsonl'
files = [ROOT / 'AGENTS.md', ROOT / 'docs/README.md',
         ROOT / 'src/quant_research/continuity/implementation.py',
         ROOT / 'src/quant_research/continuity/campaign_delivery.py',
         ROOT / 'tests/test_pre_calendar_signal.py', ROOT / 'tests/test_campaign_repair.py',
         ROOT / 'tests/test_fsta_monthly_implementation.py']
files += [p for folder in (REPORT, ROOT / 'tools/research' / RUN) for p in folder.rglob('*')
          if p.is_file() and '__pycache__' not in p.parts]
cleanup = Path('D:/quant-research-cleanup/20260926/all-lane-research')
payload = cleanup / 'parent-payload'
assert not payload.exists()
for source in files:
    target = payload / source.relative_to(ROOT)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    assert file_hash(source) == file_hash(target)
bundle = store.freeze_tree(payload)
restored = store.restore_tree(bundle['sha256'], cleanup / 'parent-readback' / bundle['sha256'][:16])
timer = ResearchTiming(clock_path, run_id=RUN, lane='cross_lane')
timer.finish_stage(setup['span_id'])
timer.finish_task()
clock_ref = reference(clock_path)
store.archive_evidence([clock_ref], ROOT)
clock_copy = Path(restored['path']).parent / (bundle['sha256'][:16] + '-final-timing.jsonl')
shutil.copyfile(store.resolve(clock_ref['sha256']), clock_copy)
assert file_hash(clock_copy) == clock_ref['sha256']
result = {**verification, 'status': 'completed', 'bundle': bundle, 'readback': restored,
          'final_clock_ref': clock_ref, 'clock_readback': str(clock_copy), 'files_deleted': 0,
          'cleanup_directory': 'D:/quant-research-cleanup/20260926/all-lane-research',
          'comparison_attempts': sum(row['registered_comparisons'] for row in accepted),
          'counting_note': 'N/M/R count distinct mechanisms. Corrected attempts retain the same mechanism identity; all registered attempts require review.',
          'clock_note': 'Initial setup before the parent clock was unmeasured; final receipt commit is outside the recorded coordination span.'}
revision = store.put('operational_review', 'cross_lane/' + RUN, result)
assert store.get('operational_review', 'cross_lane/' + RUN) == (result, revision)
write_json(REPORT / 'completion.json', {**result, 'mysql_revision': revision, 'mysql_readback': True})
store.archive_evidence([reference(REPORT / 'completion.json'), clock_ref], ROOT)
print('Completed', sum(row['N'] for row in accepted), 'distinct candidates and', result['comparison_attempts'],
      'reviewed comparison attempts; five-lane preflight and five-worktree retirement passed', flush=True)
