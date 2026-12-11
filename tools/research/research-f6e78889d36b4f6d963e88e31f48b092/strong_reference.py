"""Read already computed strong references from NAS; never recalculate accounts."""
from pathlib import Path
import json

from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-f6e78889d36b4f6d963e88e31f48b092'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
OLD = {
    'AER242-02': ('research-030dcc16d5c24af19113c098cff714ab', 'AER238-04', 'matched'),
    'AER242-04': ('research-e49bca5b589040df93b7605390b0ad6f', 'AER240-05', 'information'),
}
ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
rows = []
for new_item, (old_run, old_item, role) in OLD.items():
    reference = read_json(ROOT / 'reports' / old_run / 'candidates' / old_item / 'result-reference.json')
    bundle = reference['bundle']
    target = ART / 'strong-readback' / old_item
    restored = ledger.store.restore_tree(bundle['sha256'], target)
    entries = read_json(ledger.store.resolve(bundle['sha256']))['files']
    assert all(file_hash(target / name) == item['sha256'] for name, item in entries.items())
    accounts = read_json(target / 'accounts.json')
    review = read_json(target / 'development-review.json')
    store = RunStore(target / 'run')
    scenarios = {}
    for scenario in ('normal', 'cost', 'delay'):
        key = role + ':' + scenario
        account = accounts[key]
        tables, manifest = store.load_account(account['account_id'], account['identity'], required=True)
        assert len(tables['daily_equity']) == 609 and manifest['audit'] == account['audit']
        manifest_path = target / 'run/accounts' / account['account_id'] / 'manifest.json'
        assert file_hash(manifest_path) == account['manifest_sha256']
        native = review['roles'][key]
        scenarios[scenario] = {
            'account_id': account['account_id'],
            'manifest_sha256': account['manifest_sha256'],
            'sessions': len(tables['daily_equity']),
            'annual_return': native['metrics']['annual_return'],
            'annual_volatility': native['metrics']['annual_volatility'],
            'max_drawdown': native['metrics']['max_drawdown'],
            'fees_cny': native['fees_cny'],
        }
    rows.append({'candidate': new_item, 'historical_item': old_item,
                 'historical_role': role, 'historical_bundle_sha256': bundle['sha256'],
                 'result_ref': reference['result_ref'], 'review_ref': reference['review_ref'],
                 'restore': restored, 'member_files_verified': len(entries),
                 'scenarios': scenarios, 'use': 'Exposed strong opportunity-cost reference; no new calculation, candidate, or power.'})
write_json(ART / 'strong-reference-readback.json', {'run_id': RUN, 'rows': rows})
write_json(REPORT / 'receipts/strong-reference-summary.json', {
    'readback_ref': session.reference(ART / 'strong-reference-readback.json'),
    'rows': [{'candidate': row['candidate'], 'historical_item': row['historical_item'],
              'historical_role': row['historical_role'],
              'bundle_sha256': row['historical_bundle_sha256'],
              'native_accounts': {s: {'account_id': x['account_id'], 'manifest_sha256': x['manifest_sha256']} for s, x in row['scenarios'].items()},
              'annual_return_by_scenario': {s: x['annual_return'] for s, x in row['scenarios'].items()}}
             for row in rows],
    'scope': 'Two previously computed strong references read back by NAS SHA; no old account recomputation.'})
print(json.dumps({'old_bundles': len(rows), 'old_role_accounts': 6,
                  'files_verified': sum(row['member_files_verified'] for row in rows)}, ensure_ascii=False))