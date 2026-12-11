"""Read already computed strong references from NAS; never recalculate accounts."""
from pathlib import Path
import json

from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-82363f2af56c47d2acab6975598d0ac5'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
OLD = {
 'parent01':('research-e49bca5b589040df93b7605390b0ad6f','AER240-01','information','AER245-01','同来源同30%袖直接父；本次matched重放旧provider目标，非旧目标文件字节同一。'),
 'sector_equal':('research-e49bca5b589040df93b7605390b0ad6f','AER240-04','matched','AER245-02','同核心同六行业等权低换手机会成本；同窗口本金/scenario原账，独立Base cap并非实现风险事后匹配。'),
 'gold_static':('research-a0fb832845a44cfcad8f14e8856aaf9e','AER241-03','matched','AER245-01','同TEN核但CN/GOLD各半而非原Base其他持仓，资产结构不同，属于已曝光配置参考而非同目标必要控制。')}
ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
rows = []
for label, (old_run, old_item, role,new_item,comparability) in OLD.items():
    reference = read_json(ROOT / 'reports' / old_run / 'candidates' / old_item / 'result-reference.json')
    bundle = reference['bundle']
    target = ART / 'strong-readback' / label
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
                 'historical_role': role,'comparability':comparability, 'historical_bundle_sha256': bundle['sha256'],
                 'result_ref': reference['result_ref'], 'review_ref': reference['review_ref'],
                 'restore': restored, 'member_files_verified': len(entries),
                 'scenarios': scenarios, 'use': 'Exposed strong opportunity-cost reference; no new calculation, candidate, or power.'})
write_json(ART / 'strong-reference-readback.json', {'run_id': RUN, 'rows': rows})
write_json(REPORT / 'receipts/strong-reference-summary.json', {
    'readback_ref': session.reference(ART / 'strong-reference-readback.json'),
    'rows': [{'candidate': row['candidate'], 'historical_item': row['historical_item'],
              'historical_role': row['historical_role'],'comparability':row['comparability'],
              'bundle_sha256': row['historical_bundle_sha256'],
              'native_accounts': {s: {'account_id': x['account_id'], 'manifest_sha256': x['manifest_sha256']} for s, x in row['scenarios'].items()},
              'annual_return_by_scenario': {s: x['annual_return'] for s, x in row['scenarios'].items()}}
             for row in rows],
    'scope': 'Three previously computed strong references read back by NAS SHA; no old account recomputation.'})
print(json.dumps({'old_bundles': len(rows), 'old_role_accounts': 9,
                  'files_verified': sum(row['member_files_verified'] for row in rows)}, ensure_ascii=False))
