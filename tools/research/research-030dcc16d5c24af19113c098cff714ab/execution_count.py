"""Distinguish native account computation from repeated content identities."""
from pathlib import Path
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-030dcc16d5c24af19113c098cff714ab'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
rows = []
identities = set()
for index in range(1, 6):
    item = f'AER238-{index:02d}'
    path = ART / 'candidates' / item / 'evaluation' / 'result.json'
    accounts = read_json(path)['account_refs']
    assert len(accounts) == 9
    new = sum(row['reused'] is False for row in accounts.values())
    reused = sum(row['reused'] is True for row in accounts.values())
    assert new + reused == 9
    identities.update(row['account_id'] for row in accounts.values())
    rows.append({'item_id': item, 'new_computations': new, 'cache_reused': reused,
                 'role_paths': len(accounts), 'result_ref': session.reference(path)})
assert sum(row['new_computations'] for row in rows) == 45
assert sum(row['cache_reused'] for row in rows) == 0
assert len(identities) == 33
write_json(REPORT / 'receipts' / 'execution-counts.json', {
    'items': rows, 'total_role_paths': 45, 'new_computations': 45,
    'cache_reused': 0, 'unique_account_ids': 33,
    'note': 'Base account IDs repeat across formal comparisons because identical inputs have identical identity; all 45 paths were computed in this run.'})
print({'new': 45, 'reused': 0, 'unique_ids': 33})
