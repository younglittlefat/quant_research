"""Distinguish native account computation from repeated content identities."""
from pathlib import Path
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-d7b0812e5f544f8b8b2f8082bfcf3264'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
rows = []
identities = set()
for index in range(1, 6):
    item = f'AER239-{index:02d}'
    path = ART / 'candidates' / item / 'evaluation' / 'result.json'
    accounts = read_json(path)['account_refs']
    assert len(accounts) == 9
    new = sum(row['reused'] is False for row in accounts.values())
    reused = sum(row['reused'] is True for row in accounts.values())
    assert new + reused == 9
    identities.update(row['account_id'] for row in accounts.values())
    rows.append({'item_id': item, 'new_computations': new, 'cache_reused': reused,
                 'role_paths': len(accounts), 'result_ref': session.reference(path)})
new_count = sum(row['new_computations'] for row in rows)
reuse_count = sum(row['cache_reused'] for row in rows)
assert new_count + reuse_count == 45
write_json(REPORT / 'receipts' / 'execution-counts.json', {
    'items': rows, 'total_role_paths': 45, 'new_computations': new_count,
    'cache_reused': reuse_count, 'unique_account_ids': len(identities),
    'note': 'Role-path computations and content identities are distinct. Identical Base inputs may share account IDs across comparisons; each path records its own reuse status.'})
print({'new': new_count, 'reused': reuse_count, 'unique_ids': len(identities)})
