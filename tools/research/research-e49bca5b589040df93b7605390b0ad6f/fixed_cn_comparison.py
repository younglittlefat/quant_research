"""Compare AER240-02 with already archived AER238 fixed-CN native accounts."""
from pathlib import Path
import json

from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

root = Path.cwd().resolve()
run = 'research-e49bca5b589040df93b7605390b0ad6f'
art = root / 'artifacts/research-sessions' / run
report = root / 'reports' / run
old_path = root / 'reports/research-d7b0812e5f544f8b8b2f8082bfcf3264/receipts/fixed-cn-reference.json'
old = read_json(old_path)
assert old['bundle']['sha256'] == '5711607df21424f99a7d53043311228822b487d49daf56dd3ee61e8eca3a60be'
store = MySQLResearchLedger('adaptive_etf_rotation', workspace=root).store
destination = art / 'historical-fixed-cn-readback'
if not destination.exists():
    restored = store.restore_tree(old['bundle']['sha256'], destination)
else:
    restored = {'path': str(destination), 'sha256': old['bundle']['sha256'],
                'note': 'existing readback path verified again'}
manifest = read_json(store.resolve(old['bundle']['sha256']))['files']
assert all(file_hash(destination / name) == record['sha256'] for name, record in manifest.items())
accounts = read_json(destination / 'accounts.json')
review = read_json(destination / 'development-review.json')
run_store = RunStore(destination / 'run')
current = read_json(art / 'candidates/AER240-02/evaluation/development-review.json')
rows = {}
for scenario in ('normal', 'cost', 'delay'):
    old_row = old['rows'][scenario]
    account = accounts['matched:' + scenario]
    assert account['account_id'] == old_row['account_id']
    tables, account_manifest = run_store.load_account(account['account_id'], account['identity'], required=True)
    assert len(tables['daily_equity']) == old_row['sessions'] == 609
    assert account_manifest['audit'] == account['audit']
    assert file_hash(destination / 'run/accounts' / account['account_id'] / 'manifest.json') == old_row['manifest_sha256']
    prior = review['roles']['matched:' + scenario]
    assert abs(prior['metrics']['annual_return'] - old_row['annual_return']) < 1e-12
    now = current['roles']['information:' + scenario]
    rows[scenario] = {
        'fixed_cn_account_id': account['account_id'],
        'fixed_cn_annual_return': old_row['annual_return'],
        'candidate_annual_return': now['metrics']['annual_return'],
        'annual_return_gap': now['metrics']['annual_return'] - old_row['annual_return'],
        'fixed_cn_fees_cny': old_row['fees_cny'],
        'candidate_fees_cny': now['fees_cny'],
        'fixed_cn_max_drawdown': old_row['max_drawdown'],
        'candidate_max_drawdown': now['metrics']['max_drawdown'],
    }
write_json(report / 'receipts/02-fixed-cn-reference.json', {
    'old_receipt_ref': session.reference(old_path),
    'bundle': old['bundle'], 'restore': restored,
    'timing': 'Post AER240-02 candidate returns and formal review; old fixed-CN account was archived before this round.',
    'files_verified': len(manifest), 'rows': rows,
    'scope': 'Previously archived exact native fixed 159919 accounts; no new account, comparison or power.'
})
gap = '/'.join(f"{rows[s]['annual_return_gap'] * 100:+.3f}pp" for s in ('normal', 'cost', 'delay'))
decision = ('三情景均高于固定宽基' if all(rows[s]['annual_return_gap'] > 0 for s in rows)
            else '三情景并未同时高于固定宽基')
text = (
    '# AER240-02：历史固定宽基机会成本核对\n\n'
    '冻结计划将固定159919列为强参照。本次候选收益与正式复盘之后，按SHA从NAS补验AER238-04既有'
    '609日、5万元空仓、44列同风险口径的matched固定宽基原生账户，逐一核对'
    '三个账户ID、609日manifest及旧回执年化收益；没有重新计算历史账户，'
    '也不新增本轮正式候选或统计功效。\n\n'
    f'本次双载体分仓相对固定宽基的普通/高成本/T+2年化净收益差为{gap}。'
    f'{decision}。双载体相对直接父AER239-02三情景均为正，'
    '但相对真实部署Base只有高成本情景为正；直接父、固定宽基、Base是三种'
    '经济问题，不能用对父的胜出替代固定宽基或Base结论。\n\n'
    '成交额扩张比只度量已观察的二级市场成交，不提供实际开盘深度或价差。'
    '两个指数载体长期同时持有，普通费用低于父，但现金约68%；收益差'
    '还混有风险封顶、现金和整手。原有效成交事件与设计功效仍不足，'
    '独立新窗口、PIT和开盘容量缺口不因固定参照比较而消失。\n'
)
(report / 'candidates/AER240-02/interpretive-addendum.md').write_text(text, encoding='utf-8')
print(json.dumps({'gaps_pp': {s: round(rows[s]['annual_return_gap'] * 100, 3) for s in rows},
                  'files_verified': len(manifest)}, ensure_ascii=False))