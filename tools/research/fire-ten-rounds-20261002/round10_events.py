"""Check actual registered FIRE78 account events and compact inventory references."""
from collections import Counter
from pathlib import Path
from quant_research.adapters.central import CentralStore
from quant_research.adapters.research_efficiency import summarize
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import reference, task_logs

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261002-10')
RUN = 'research-9e612f98ed274f5db0bd9bc6ecc9b501'
session_path = CHILD / 'artifacts/research-sessions' / RUN / 'session.json'
body = read_json(session_path)['record']
assert body['run_id'] == RUN
summary = summarize(task_logs(body, session_path))
events = [r for r in summary['outcomes']
          if r.get('event', r.get('phase')) == 'account_result' and r['run_id'] == RUN]
inventory_path = CHILD / 'reports' / RUN / 'receipts/account-inventory.json'
inventory = read_json(inventory_path)
detail_ref = inventory['detail_ref']
assert file_hash(Path(detail_ref['path'])) == detail_ref['sha256']
detail = read_json(Path(detail_ref['path']))
counts = {'actual_account_result_events': len(events),
          'actual_new_events': sum(r['new_accounts'] for r in events),
          'actual_reused_events': sum(r['reused_accounts'] for r in events),
          'events_by_cache_origin': dict(Counter(r.get('cache_origin') for r in events))}
assert all(counts[k] == inventory[k] == detail[k] for k in counts)
roles = detail['roles']
assert len(roles) == inventory['role_paths'] == 135
unique = len({r['account_id'] for r in roles})
assert unique == inventory['unique_account_identities']
assert sum(r['role'].startswith('base:') for r in roles) == 25
assert sum(r['reused'] for r in roles) == inventory['role_declared_reused']
assert sum(not r['reused'] for r in roles) == inventory['role_declared_new']
refs = [reference(Path(p)) for p in sorted({r['source_log'] for r in events})]
refs += [reference(inventory_path), detail_ref, reference(Path(__file__))]
store = CentralStore()
archived = store.archive_evidence(refs, ROOT)
store.resolve_many(r['sha256'] for r in refs)
target = ROOT / 'reports/fire-ten-rounds-20261002/receipts/round-10/account-event-check.json'
assert not target.exists()
write_json(target, {'status': 'passed', 'run_id': RUN, **counts,
                    'role_paths': 135, 'unique_campaign_identities': unique,
                    'physical_campaign_manifests': inventory['physical_manifests'],
                    'shared_cache_manifests': inventory['shared_cache_manifests'],
                    'refs': refs, 'archive': archived, 'NAS_readback': True,
                    'parent_backtests': 0,
                    'method': 'Public task_logs/summarize of registered actual events, checked against compact inventory and the SHA-bound full inventory in artifacts.'})
store.archive_evidence([reference(target)], ROOT)
store.resolve(reference(target)['sha256'])
print('FIRE78 actual events and account identity inventory verified', counts, flush=True)
