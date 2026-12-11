"""Read back an older all-ten-year-bond account as an exposed opportunity-cost reference."""
from pathlib import Path
import json

from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

root = Path.cwd().resolve()
run = 'research-e49bca5b589040df93b7605390b0ad6f'
art = root / 'artifacts/research-sessions' / run
report = root / 'reports' / run
old_path = art / 'restored-originals/AER236-05/result-reference.json'
old = read_json(old_path)
assert old['bundle']['sha256'] == 'a4f8086ba616f8ddfbd9d06b9f0c3036bbdb6baf8e22acc8ed0da2faf1cc8259'
store = MySQLResearchLedger('adaptive_etf_rotation', workspace=root).store
destination = art / 'historical-fixed-ten-readback'
if not destination.exists():
    restored = store.restore_tree(old['bundle']['sha256'], destination)
else:
    restored = {'path': str(destination), 'sha256': old['bundle']['sha256'],
                'note': 'existing readback path verified again'}
manifest = read_json(store.resolve(old['bundle']['sha256']))['files']
assert all(file_hash(destination / name) == record['sha256'] for name, record in manifest.items())
assert file_hash(destination / 'development-review.json') == old['review_ref']['sha256']
assert file_hash(destination / 'result.json') == old['result_ref']['sha256']
accounts = read_json(destination / 'accounts.json')
review = read_json(destination / 'development-review.json')
run_store = RunStore(destination / 'run')
current = read_json(art / 'candidates/AER240-03/evaluation/development-review.json')
rows = {}
for scenario in ('normal', 'cost', 'delay'):
    account = accounts['matched:' + scenario]
    tables, account_manifest = run_store.load_account(account['account_id'], account['identity'], required=True)
    assert len(tables['daily_equity']) == 609
    assert account_manifest['audit'] == account['audit']
    assert file_hash(destination / 'run/accounts' / account['account_id'] / 'manifest.json') == account['manifest_sha256']
    prior = review['roles']['matched:' + scenario]
    now = current['roles']['information:' + scenario]
    rows[scenario] = {
        'fixed_ten_account_id': account['account_id'],
        'fixed_ten_annual_return': prior['metrics']['annual_return'],
        'candidate_annual_return': now['metrics']['annual_return'],
        'annual_return_gap': now['metrics']['annual_return'] - prior['metrics']['annual_return'],
        'fixed_ten_fees_cny': prior['fees_cny'],
        'candidate_fees_cny': now['fees_cny'],
    }
write_json(report / 'receipts/03-fixed-ten-reference.json', {
    'old_result_reference': session.reference(old_path),
    'bundle': old['bundle'], 'restore': restored, 'files_verified': len(manifest),
    'timing': 'Post AER240-03 candidate returns and formal review; old fixed-ten account was archived before this round.',
    'rows': rows,
    'scope': 'Previously archived all-ten-year-bond accounts, exposed strong opportunity cost. Different risk sleeve from current actual Base; no new trial, account or power.'
})
gap = '/'.join(f"{rows[s]['annual_return_gap'] * 100:+.3f}pp" for s in ('normal', 'cost', 'delay'))
text = (
    '# AER240-03：已曝光全十年债机会成本\n\n'
    '本项正式必要控制是实际部署Base，保留其非债资产；冻结计划也声明'
    '历史全十年债为强机会成本参照。本次候选收益与正式复盘后，按SHA从NAS补验AER236-05既有固定'
    '511260原生账户，逐文件和三账户manifest核验，609日、5万元、44列风险约束'
    '及普通/高成本/T+2执行口径一致，没有重算旧账户。\n\n'
    f'本次五年/十年逆方差分仓相对旧固定十年债三情景年化差{gap}。'
    '这是不同风险袖结构的历史机会成本，不能作为五年腿的纯因果贡献，'
    '也不能新增原门统计功效。相对本次同源实际Base的三情景原生结果和'
    '新规则段的五年/十年持有、现金、最低佣金是更直接的组合判断。'
    '因已曝光窗口和原资格未过，此参照只用于记录实施边界。\n'
)
(report / 'candidates/AER240-03/interpretive-addendum.md').write_text(text, encoding='utf-8')
print(json.dumps({'gaps_pp': {s: round(rows[s]['annual_return_gap'] * 100, 3) for s in rows},
                  'files_verified': len(manifest)}, ensure_ascii=False))