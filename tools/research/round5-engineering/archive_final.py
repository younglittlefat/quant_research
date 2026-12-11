"""Freeze the integrated Round5 results and proposed Round6, after lane closeout."""
from pathlib import Path
import shutil
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import ResearchTiming, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.workflow import reflection_pending
from quant_research.lanes.adapters import REGISTRY
from quant_research.core.experiment import EvidenceError


root = Path(__file__).resolve().parents[3]
out = root / 'reports/research-efficiency-round5/receipts/final-archive.json'
if out.exists():
    raise SystemExit('Final archive already exists; preserve its identity.')
store = CentralStore()
states = []
for lane in REGISTRY:
    ledger = MySQLResearchLedger(lane, workspace=root, store=store)
    try:
        status = ledger.status()
    except EvidenceError as exc:
        if lane != 'equity_market_neutral' or 'empty lane ledger' not in str(exc):
            raise
        states.append({'lane': lane, 'initialized': False, 'events': 0, 'N': 0, 'M': 0, 'R': 0})
        continue
    state = status['state']
    assert not state['lease']
    assert not any(t['status'] in ('planned', 'running', 'retryable') for t in state['trials'].values())
    assert not any(reflection_pending(t) for t in state['trials'].values())
    states.append({'lane': lane, 'initialized': True, 'sequence': status['sequence'],
                   'head_sha256': status['sha256'], 'active_version': state['active_version'],
                   'mode': state['mode'], 'lease': None, 'pending_trials': 0,
                   'pending_reflections': 0,
                   'confirmations': state['confirmations']})
successful_checks = []
for lane in ('adaptive_etf_rotation', 'trend_following', 'financial_sector_tactical_allocation'):
    check = read_json(root / 'reports/research-efficiency-round5/receipts' / (lane + '-after-retirement.json'))
    assert check['N'] >= 5 and check['M'] == check['R'] and check['ready']
    assert check['actual_account_metrics_equal_archived_closeout']
    successful_checks.append(check)
payload = root / 'artifacts/research-efficiency-round5/final-publication'
payload.mkdir(parents=True, exist_ok=True)
names = subprocess.check_output(['git', 'diff', '--name-only', '--diff-filter=ACMR', '23dfd4f', 'HEAD'],
                                cwd=root, text=True).splitlines()
for name in names:
    source = root / name
    target = payload / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
clock_path = root / 'artifacts/research-efficiency-round5/implementation-timing.jsonl'
timer = ResearchTiming(clock_path, run_id='round5-implementation-20260919', lane='cross_lane')
with timer.stage('final_archive_readback'):
    archive = store.freeze_tree(payload)
    manifest = read_json(store.resolve(archive['sha256']))
    readback = payload.parent / 'final-readback'
    restored = store.restore_tree(archive['sha256'], readback)
    assert all(file_hash(readback / name) == row['sha256'] for name, row in manifest['files'].items())
timer.finish_task(status='completed')
clock = store.stage_object(clock_path)
store.register_objects([clock])
store.resolve(clock['sha256'])
documents = []
for name in names:
    if not name.endswith('.md'):
        continue
    source = root / name
    documents.append({'title': source.read_text(encoding='utf-8').splitlines()[0].removeprefix('# '),
                      'purpose': 'Integrated Round5 implementation, independent lane acceptance and concrete Round6 proposal; frozen prior evidence retained.',
                      'lane': None, 'run_id': 'research-efficiency-round5-final-20260919',
                      'path': name, 'sha256': file_hash(source),
                      'status': 'proposal' if name == 'docs/research-efficiency-round6-requirements.md' else 'historical',
                      'retention_reason': 'Preserve the final reviewable results, corrections and cleanup receipts without overwriting original lane publications.'})
body = {'run_id': 'research-efficiency-round5-final-20260919', 'lane': 'cross_lane',
        'status': 'engineering_complete_lane_acceptance_3_pass_2_incomplete',
        'archive': archive, 'clock': clock, 'files_verified': restored['files'],
        'documents': documents, 'central_final_states': states,
        'implementation_commit': '8d32021',
        'snapshot_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip(),
        'tests_passed': 105, 'minimum_candidates': 5, 'successful_lanes': 3, 'incomplete_lanes': 2,
        'research_candidates_completed': sum(row['N'] for row in successful_checks),
        'economic_reviews_completed': sum(row['R'] for row in successful_checks),
        'qualified_replacements': 0, 'production_changes': 0,
        'round6_development_started': False,
        'clock_limit': 'Task start/finish observed; setup before the start and most intermediate phase splits remain unknown. No whole-round speedup claim.'}
key = 'cross_lane/research-efficiency-round5-final-20260919'
revision = store.put('operational_review', key, body)
assert store.get('operational_review', key, revision) == (body, revision)
for name in ('docs/research-efficiency-round5-requirements.md', 'docs/research-efficiency-round6-requirements.md'):
    found = store.search_documents(query=Path(name).stem, run_id=body['run_id'], limit=20)
    assert any(row['sha256'] == file_hash(root / name) for row in found['matches'])
receipt = {'record_key': key, 'revision': revision, 'archive': archive, 'clock': clock,
           'files_verified': restored['files'], 'all_sha_equal': True, 'document_lookup': 'passed',
           'snapshot_commit': body['snapshot_commit'], 'central_final_states': states,
           'lane_acceptance': {'passed': 3, 'incomplete': 2,
                              'completed_candidates': body['research_candidates_completed'],
                              'economic_reviews': body['economic_reviews_completed']},
           'qualified_replacements': 0, 'production_changes': 0, 'round6_development_started': False}
write_json(out, receipt)
receipt_obj = store.stage_object(out)
store.register_objects([receipt_obj])
store.resolve(receipt_obj['sha256'])
print({'files_verified': restored['files'], 'revision': revision, 'archive_sha256': archive['sha256']})
