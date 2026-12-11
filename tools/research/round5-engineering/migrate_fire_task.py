"""Move the incomplete FIRE task context to main while preserving its clock."""
from pathlib import Path
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session


root = Path(__file__).resolve().parents[3]
store = CentralStore()
ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=root, store=store)
run = 'research-45483c7bfbbf429a84db1d2fe63ee8b1'
key = 'bank_fire_cashflow/' + run
prior, prior_revision = store.get('research_session', key)
status = ledger.status()
assert status['state']['mode'] == 'waiting_data' and not status['state']['lease'] and not status['state']['trials']
assert prior['status'] == 'active' and not prior['comparisons'] and not prior['deliveries']
old_clock = Path(prior['timing_path'])
assert old_clock.is_relative_to(Path('D:/git/quant-research-r5-acceptance-fire'))
new_root = root / 'artifacts/research-sessions' / run
new_root.mkdir(parents=True, exist_ok=True)
clock = new_root / 'timing.jsonl'
assert not clock.exists(), 'Do not overwrite any prior migration or reset a clock.'
shutil.copyfile(old_clock, clock)
assert file_hash(clock) == file_hash(old_clock)
frozen_clock = store.stage_object(clock)
store.register_objects([frozen_clock])
store.resolve(frozen_clock['sha256'])
session.prepare_session(ledger, resume=True, run_id=run)
body, path, revision = session.load_session(ledger)
assert body['started_at'] == prior['started_at'] and body['completion_contract'] == prior['completion_contract']
body['timing_path'] = str(clock.resolve())
body['clock_migration'] = {'previous_path': str(old_clock), 'preserved_prefix_sha256': frozen_clock['sha256'],
                         'note': 'Only the storage location changes. Original start/events unchanged; task remains incomplete and lane waiting_data.'}
new_revision = session._save(ledger, body, path, expected=revision)
assert store.get('research_session', key, new_revision) == (body, new_revision)
progress = session.task_progress(ledger)
assert (progress['N'], progress['M'], progress['R']) == (0, 0, 0) and not progress['ready']
after = ledger.status()
assert {k:v for k,v in after.items() if k != 'state'} == {k:v for k,v in status.items() if k != 'state'}
report = {'run_id': run, 'old_session_revision': prior_revision, 'new_session_revision': new_revision,
          'old_clock_path': str(old_clock), 'new_clock_path': str(clock), 'clock_snapshot': frozen_clock,
          'clock_bytes_equal': True, 'started_at_unchanged': True, 'status': 'active_incomplete',
          'lane_mode': 'waiting_data', 'central_ledger_unchanged': True, 'N': 0, 'M': 0, 'R': 0,
          'new_trials': 0, 'new_accounts': 0, 'research_closeout': False,
          'main_context_loaded': True, 'source_contract_still_requires_remediation': True}
receipt = root / 'reports/research-efficiency-round5/receipts/fire-task-migration.json'
write_json(receipt, report)
obj = store.stage_object(receipt)
store.register_objects([obj])
store.resolve(obj['sha256'])
record = key + '/round5-main-context-recovery'
record_revision = store.put('operational_review', record, report)
assert store.get('operational_review', record, record_revision) == (report, record_revision)
print({'session': run, 'session_revision': new_revision, 'clock_sha256': frozen_clock['sha256'],
       'ready': progress['ready'], 'lane_mode': 'waiting_data'})
