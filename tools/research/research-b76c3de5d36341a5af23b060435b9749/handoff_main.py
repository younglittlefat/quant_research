"""Project the completed central task on main without restarting or rewriting it."""
from pathlib import Path
import json
import shutil
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_provider
from quant_research.continuity.session import reference, verify_workspace_runtime
from quant_research.core.experiment import canonical_hash

origin = Path(__file__).resolve().parents[3]
main = Path('D:/git/quant-research')
run = Path(__file__).parent.name
verify_workspace_runtime(main)
ledger = MySQLResearchLedger('trend_following', workspace=main)
body, revision = ledger.store.get('research_session', 'trend_following/' + run)
require(body['status'] == 'completed' and canonical_hash(body) == revision, 'task must remain completed')
state = ledger.status()['state']
mandate = ledger.mandate(state)
require(not state['lease'] and not ledger.handoff(compact=True)['pending_trials'], 'lane still has a writer')
preflight = ledger.preflight()
require(canonical_hash(mandate) == canonical_hash(read_json(origin / 'artifacts/research-sessions' / run / 'mandate-before.json')), 'economic mandate changed')
provider_refs = []
for provider in mandate['benchmarks'].values():
    verify_provider(provider, main)
    provider_refs += [provider['entrypoint'], *provider['dependencies']]
for trial in state['trials'].values():
    if trial['trial_id'].startswith('TREND-R8-'):
        for provider in [trial['candidate'], *trial.get('controls', {}).values()]:
            provider_refs += [provider['entrypoint'], *provider['dependencies']]
resolved = ledger.store.resolve_many(ref['sha256'] for ref in provider_refs)
closeout = ledger.store.resolve(body['closeout_ref']['sha256'])
require(file_hash(closeout) == body['closeout_ref']['sha256'], 'final receipt unavailable')
pointer = main / 'artifacts/research-sessions/active-trend_following.json'
if pointer.exists():
    old = read_json(pointer)
    old_body, _ = ledger.store.get('research_session', 'trend_following/' + old['run_id'])
    require(old_body['status'] == 'completed' or old_body['run_id'] == run, 'another main task is active')
target = main / 'artifacts/research-sessions' / run / 'session.json'
write_json(target, {'record': body, 'revision': revision})
write_json(pointer, {'path': str(target), 'run_id': run})
for name in ('timing.jsonl', 'timing-links.jsonl'):
    source = origin / 'artifacts/research-sessions' / run / name
    if source.is_file():
        shutil.copyfile(source, target.parent / name)
        require(file_hash(source) == file_hash(target.parent / name), 'clock projection changed')
receipt = {'run_id': run, 'status': body['status'], 'started_at': body['started_at'],
           'session_revision': revision, 'session_sha_unchanged': True, 'original_runtime_location': body['runtime_location'],
           'main_session_path': str(target), 'main_preflight': preflight,
           'provider_objects_verified_in_NAS': len(resolved), 'closeout_ref': body['closeout_ref'],
           'economic_mandate_sha256': canonical_hash(mandate), 'central_version': state['active_version'],
           'lease': state['lease'], 'pending_trials': [], 'mode': state['mode'],
           'scope': 'Readonly central validation and exact local projection; no mandate revision, new task, replay, clock restart or production change.'}
path = origin / 'reports' / run / 'receipts/main-handoff.json'
write_json(path, receipt)
obj = ledger.store.stage_object(path)
ledger.store.register_objects([obj])
require(file_hash(ledger.store.resolve(obj['sha256'])) == obj['sha256'], 'handoff receipt readback differs')
print(json.dumps({'receipt_ref': reference(path), 'status': body['status'], 'main_preflight': preflight['status'], 'provider_objects': len(resolved)}, ensure_ascii=False))
