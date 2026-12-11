"""Read exact historical fixed-159919 native account before AER239 returns."""
from pathlib import Path
import json
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-d7b0812e5f544f8b8b2f8082bfcf3264'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
old = ROOT / 'reports/research-030dcc16d5c24af19113c098cff714ab/candidates/AER238-04'
original = read_json(old / 'result-reference.json')
ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
bundle = original['bundle']
resolved = ledger.store.resolve(bundle['sha256'])
assert file_hash(Path(resolved)) == bundle['sha256']
restored = ledger.store.restore_tree(bundle['sha256'], ART / 'historical-fixed-cn-readback')
base = Path(restored['path'])
accounts = read_json(base / 'accounts.json')
review = read_json(base / 'development-review.json')
assert len(accounts) == 9
store = RunStore(base / 'run')
rows = {}
for scenario in ('normal', 'cost', 'delay'):
    key = 'matched:' + scenario
    account = accounts[key]
    tables, manifest = store.load_account(account['account_id'], account['identity'], required=True)
    assert len(tables['daily_equity']) == 609 and manifest['audit'] == account['audit']
    rows[scenario] = {
        'account_id': account['account_id'],
        'manifest_sha256': account['manifest_sha256'],
        'annual_return': review['roles'][key]['metrics']['annual_return'],
        'annual_volatility': review['roles'][key]['metrics']['annual_volatility'],
        'max_drawdown': review['roles'][key]['metrics']['max_drawdown'],
        'fees_cny': review['roles'][key]['fees_cny'],
        'sessions': len(tables['daily_equity']),
    }
write_json(REPORT / 'receipts/fixed-cn-reference.json', {
    'timing': 'prior to AER239 candidate accounts or returns',
    'role': 'AER238-04 matched fixed 159919 under exact 609-session/50000-CNY/44-risk/three-scenario contract',
    'bundle': bundle, 'old_result_ref': original['result_ref'],
    'old_review_ref': original['review_ref'],
    'old_report_ref': session.reference(old / 'review.md'),
    'restore': restored, 'rows': rows,
    'qualification': 'historical exposed strong opportunity-cost reference; not new candidate, not extra power or independent confirmation',
})
print(json.dumps({'bundle': bundle['sha256'], 'rows': rows}, ensure_ascii=False))