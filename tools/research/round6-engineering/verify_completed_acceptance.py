"""Read a completed lane task from main, including real account recovery."""
import argparse
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.continuity.workflow import reflection_pending
from quant_research.continuity.contracts import verify_ref
from quant_research.core.experiment import EvidenceError


parser = argparse.ArgumentParser()
parser.add_argument('--lane', required=True)
parser.add_argument('--run', required=True)
parser.add_argument('--phase', choices=['before-retirement', 'after-retirement'], required=True)
args = parser.parse_args()
root = Path(__file__).resolve().parents[3]
store = CentralStore()
ledger = MySQLResearchLedger(args.lane, workspace=root, store=store)
body, revision = store.get('research_session', args.lane + '/' + args.run)
assert body['status'] == 'completed' and body.get('closeout_ref')
local = root / 'artifacts/research-sessions' / args.run / 'session.json'
write_json(local, {'record': body, 'revision': revision})
write_json(root / 'artifacts/research-sessions' / ('active-' + args.lane + '.json'),
           {'path': str(local), 'run_id': args.run})
progress = session.task_progress(ledger)
assert progress['N'] >= 5 and progress['M'] > 0 and progress['M'] == progress['R'] and progress['ready']
assert not progress['unbound_results']
receipt_registered_by_parent = False
receipt_source = store.resolve(body['closeout_ref']['sha256'])
receipt = read_json(receipt_source)
result = read_json(store.resolve(receipt['result_ref']['sha256']))
publication = store.get('operational_review', args.lane + '/' + args.run)
assert publication[1] == receipt['publication_revision']
assert result['delivery_progress']['N'] == progress['N']
archived = {row['comparison_id']: row for row in result['delivery_progress']['candidates']}
for current in progress['candidates']:
    old = archived[current['comparison_id']]
    assert current['candidate_id'] == old['candidate_id']
    assert current['comparisons'] == old['comparisons'], 'Account metrics changed during recovery.'
    assert current['cohorts'] == old['cohorts']
    assert current['comparable'] and current['economic_review']
index = root / 'reports' / args.run / 'metrics-index.json'
index_checked = 0
if index.exists():
    rows = {row['trial_id']: row for row in read_json(index)['candidates']}
    for current in progress['candidates']:
        assert rows[current['trial_id']]['comparisons'] == current['comparisons']
        index_checked += 1
manifest = read_json(store.resolve(receipt['archive']['sha256']))
store.resolve_many([row['sha256'] for row in manifest['files'].values()])
store.resolve(receipt['final_clock']['sha256'])
state = ledger.status()['state']
assert not state['lease'] and not any(t['status'] in ('planned', 'running', 'retryable') for t in state['trials'].values())
assert not any(reflection_pending(t) for t in state['trials'].values())
closed = session.close_session(ledger, evidence_refs=result['evidence_refs'], conclusion=result['conclusion'])
assert closed['already_published']
output = {'lane': args.lane, 'run_id': args.run, 'phase': args.phase,
          'N': progress['N'], 'M': progress['M'], 'R': progress['R'], 'ready': progress['ready'],
          'actual_account_metrics_equal_archived_closeout': True,
          'cohorts_and_candidate_ids_unchanged': True, 'metrics_index_candidates_checked': index_checked,
          'closeout_bundle_members': len(manifest['files']), 'final_clock_resolved': True,
          'publication_revision': publication[1], 'idempotent_closeout': True,
          'final_receipt_registered_by_parent': receipt_registered_by_parent,
          'final_receipt_sha256': body['closeout_ref']['sha256'],
          'mode': state['mode'], 'lease': None, 'pending_trials': 0, 'pending_reflections': 0,
          'confirmations': state['confirmations'], 'new_backtests': 0,
          'origin_workspace': body['origin_workspace'], 'main_session_path': str(local)}
write_json(root / 'reports/research-efficiency-round6/receipts' / (args.lane + '-' + args.phase + '.json'), output)
# Read-only prepare proves the next task does not rely on a retired checkout.
from quant_research.continuity.execution import prepare
mandate = ledger.mandate(state)
provider = mandate['benchmarks'][mandate['target']]
prepared = prepare(provider, {'lane': args.lane, 'mandate': mandate,
    'execution': mandate['execution'], 'constraints': mandate['constraints'],
    'window': mandate['constraints']['window']}, root)
output['base_prepare_after_restore'] = {'targets': len(prepared['targets']),
    'sessions': len(prepared['sessions']), 'initial_cash': prepared['adapter'].initial_cash,
    'source_identity': prepared['adapter'].sources, 'new_accounts': 0}
write_json(root / 'reports/research-efficiency-round6/receipts' / (args.lane + '-' + args.phase + '.json'), output)
print(output)
