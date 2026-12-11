"""Verify actual registered account-result logs, without replaying any account."""
from collections import Counter
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.research_efficiency import summarize
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.session import reference, task_logs

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261002-09')
RUN = 'research-8f71cf0e948e4323b0b41952c98a1ba6'
session_path = CHILD / 'artifacts/research-sessions' / RUN / 'session.json'
body = read_json(session_path)['record']
assert body['run_id'] == RUN
summary = summarize(task_logs(body, session_path))
events = [r for r in summary['outcomes']
          if r.get('event', r.get('phase')) == 'account_result' and r['run_id'] == RUN]
inventory_path = CHILD / 'reports' / RUN / 'receipts/account-inventory.json'
inventory = read_json(inventory_path)
counts = {'actual_account_result_events': len(events),
          'actual_new_events': sum(r['new_accounts'] for r in events),
          'actual_reused_events': sum(r['reused_accounts'] for r in events),
          'events_by_cache_origin': dict(Counter(r.get('cache_origin') for r in events))}
assert [counts[k] for k in ('actual_account_result_events', 'actual_new_events', 'actual_reused_events')] == [136, 111, 25]
assert all(counts[k] == inventory[k] for k in counts)
roles = inventory['roles']
assert len(roles) == 135 and len({r['account_id'] for r in roles}) == 115
assert sum(r['role'].startswith('base:') for r in roles) == 25
assert sum(r['reused'] for r in roles) == 25
refs = [reference(Path(p)) for p in sorted({r['source_log'] for r in events})]
refs += [reference(inventory_path), reference(Path(__file__))]
store = CentralStore()
archived = store.archive_evidence(refs, ROOT)
store.resolve_many(r['sha256'] for r in refs)
target = ROOT / 'reports/fire-ten-rounds-20261002/receipts/round-09/account-event-check.json'
assert not target.exists()
write_json(target, {'status': 'passed', 'run_id': RUN, **counts,
                    'role_paths': 135, 'unique_campaign_identities': 115,
                    'refs': refs, 'archive': archived, 'NAS_readback': True,
                    'parent_backtests': 0,
                    'method': 'Existing public task_logs/summarize over registered log files; root task clock alone is not the account event inventory.'})
store.archive_evidence([reference(target)], ROOT)
store.resolve(reference(target)['sha256'])
print('FIRE77 actual events verified', counts, flush=True)
