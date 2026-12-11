"""Verify the unfinished FIRE task survives Round6 worktree retirement."""
import argparse
import json
from pathlib import Path
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.continuity.delivery import progress as detailed_progress
from quant_research.continuity.execution import prepare
from quant_research.continuity.workflow import reflection_pending


parser = argparse.ArgumentParser()
parser.add_argument('--phase', choices=['before-retirement', 'after-retirement'], required=True)
args = parser.parse_args()
root = Path(__file__).resolve().parents[3]
run = 'research-45483c7bfbbf429a84db1d2fe63ee8b1'
store = CentralStore()
ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=root, store=store)
body, old_revision = store.get('research_session', 'bank_fire_cashflow/' + run)
assert body['status'] == 'active' and not body.get('closeout_ref')
clock_path = Path(body['timing_path'])
assert clock_path.is_relative_to(root), 'Keep the original main clock available.'
clock_bytes = clock_path.read_bytes()
clock_sha = file_hash(clock_path)
handoff = read_json(root / 'reports/round6-fire/receipts/clock-handoff.json')
mapping = {row['original_path']: row['main_path'] for row in handoff['logs']}
for row in handoff['logs']:
    if not row['mapping_needed'] or Path(row['original_path']).name == 'timing-links.jsonl':
        continue
    destination = Path(row['main_path'])
    assert destination.is_relative_to(root)
    if not destination.exists():
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(store.resolve(row['sha256']), destination)
    assert file_hash(destination) == row['sha256']
old_links = root / 'reports/round6-fire/receipts/timing-links.original.jsonl'
assert file_hash(old_links) == handoff['logs'][0]['sha256']
links = [json.loads(line) for line in old_links.read_text(encoding='utf-8').splitlines()]
for row in links:
    assert row['path'] in mapping
    row['path'] = mapping[row['path']]
projection = clock_path.parent / 'timing-links.jsonl'
projection_bytes = ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in links).encode('utf-8')
if projection.exists():
    assert projection.read_bytes() == projection_bytes
else:
    projection.write_bytes(projection_bytes)
projection_object = store.stage_object(projection)
store.register_objects([projection_object])
archive_receipt = read_json(root / 'reports/round6-fire/receipts/archive.json')
source_receipt = read_json(root / 'reports/round6-fire/receipts/source-archive.json')
bundles_verified = []
for ref in (archive_receipt['artifact_bundle'], archive_receipt['report_bundle'], source_receipt['source_bundle']):
    manifest = read_json(store.resolve(ref['sha256']))
    store.resolve_many([row['sha256'] for row in manifest['files'].values()])
    bundles_verified.append({'sha256': ref['sha256'], 'files': len(manifest['files'])})
status_before = ledger.status()
resumed = session.prepare_session(ledger, resume=True, run_id=run)
assert resumed['started_at'] == body['started_at']
assert resumed['timing_path'] == body['timing_path']
assert clock_path.read_bytes() == clock_bytes, 'Resuming must not restart or edit the clock.'
progress = session.task_progress(ledger)
assert (progress['N'], progress['M'], progress['R']) == (5, 5, 5)
assert progress['ready'] and progress['economic_review_rate'] == 1.0
assert not progress['unbound_results']
archived = read_json(root / 'reports/round6-fire/receipts/task-progress-after-repair.json')
expected = {row['comparison_id']: row for row in archived['candidates']}
for row in progress['candidates']:
    old = expected[row['comparison_id']]
    assert row['candidate_id'] == old['candidate_id']
    assert row['comparisons'] == old['comparisons'] and row['cohorts'] == old['cohorts']
    assert row['comparable'] and row['economic_review']
current, _, revision = session.load_session(ledger)
detail = detailed_progress(current, ledger.status()['state'], root)
refs = {ref['sha256']: ref for ref in detail['evidence_refs']}
store.resolve_many(list(refs))
assert current['status'] == 'active' and not current.get('closeout_ref')
accounts = {value['account_id'] for spec in current['comparisons']
            for value in spec.get('accounts', {}).values()}
state = ledger.status()['state']
assert not state['lease']
assert not any(t['status'] in ('planned', 'running', 'retryable') for t in state['trials'].values())
assert not any(reflection_pending(t) for t in state['trials'].values())
mandate = ledger.mandate(state)
prepared = prepare(mandate['benchmarks'][mandate['target']], {
    'lane': 'bank_fire_cashflow', 'mandate': mandate, 'execution': mandate['execution'],
    'constraints': mandate['constraints'], 'window': mandate['constraints']['window']}, root)
assert clock_path.read_bytes() == clock_bytes
assert ledger.status()['sha256'] == status_before['sha256'], 'Recovery must not alter economic state.'
clock = store.stage_object(clock_path)
store.register_objects([clock])
assert file_hash(store.resolve(clock['sha256'])) == clock_sha
output = {'lane': 'bank_fire_cashflow', 'run_id': run, 'phase': args.phase,
    'status': current['status'], 'research_N': 5, 'research_M': 5, 'research_R': 5,
    'economic_review_rate': 1.0, 'research_ready': True,
    'reference_matrix_complete': False, 'overall_goal_complete': False,
    'closeout_attempted': False, 'new_accounts': 0,
    'actual_account_metrics_equal_archived': True, 'unique_research_accounts': len(accounts),
    'candidate_account_references': sum(len(s.get('accounts', {})) for s in current['comparisons']),
    'evidence_refs_resolved': len(refs), 'session_revision_before': old_revision,
    'session_revision_after': revision, 'original_started_at': body['started_at'],
    'original_timing_path': str(clock_path), 'clock_bytes_preserved': len(clock_bytes),
    'active_clock_snapshot': clock, 'clock_reset': False, 'economic_state_unchanged': True,
    'worker_logs_preserved': 2, 'timing_links_projection': projection_object,
    'original_timing_links_sha256': file_hash(old_links), 'bundles_verified': bundles_verified,
    'mode': state['mode'], 'lease': None, 'pending_trials': 0, 'pending_reflections': 0,
    'base_prepare': {'targets': len(prepared['targets']), 'sessions': len(prepared['sessions']),
                     'initial_cash': prepared['adapter'].initial_cash},
    'remaining': ['complete and freeze historical Top10', 'resolve treasury benchmark execution contract',
                  'enforce extra reference matrix at overall closeout']}
write_json(root / 'reports/research-efficiency-round6/receipts' / ('fire-' + args.phase + '.json'), output)
print(output)
