"""Read original FIRE68-01 accounts; no replay or session mutation."""
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.session import reference
from quant_research.core.evaluation import metrics

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261001-b-10')
RUN = 'research-c5ede6d6e26342ce89d883fe4368189f'
OUT = CHILD / 'artifacts/research-sessions' / RUN
HUMAN = CHILD / 'reports' / RUN / 'candidates/FIRE68-01'
machine_path = OUT / 'reviews/FIRE68-01/economic-review.json'
machine = read_json(machine_path)
assert machine['summary_version'] == 2 and machine['complete']
assert not machine['errors'] and not machine['missing_roles']
for ref in machine['account_refs']:
    assert file_hash(Path(ref['path'])) == ref['sha256']
result_path = OUT / 'campaign/bank_fire_cashflow/items/FIRE68-01/result.json'
result = read_json(result_path)
role_refs = {**result['accounts'], **result['base_accounts']}
cache = RunStore(OUT / 'campaign/_accounts')
summary = read_json(HUMAN / 'metrics-summary.json')
detail = read_json(OUT / 'analysis/FIRE68-01/metrics.json')
rows = {row['role']: row for row in detail['roles']}
cash_rows = {row['role']: row for row in detail['cash_bridges']}
books, checked = {}, []
for role, ref in role_refs.items():
    tables, manifest = cache.load_account(ref['account_id'], ref['identity'], required=True)
    books[role] = tables
    d, o = tables['daily_equity'], tables['orders']
    actual = metrics(d.daily_return)
    for key in ['annual_return', 'annual_volatility', 'max_drawdown']:
        assert abs(actual[key] - rows[role][key]) < 1e-12
    assert abs(float(d.cost_cny.sum()) - float(o.fee_cny.sum() + o.dividend_tax_cny.sum())) < .01
    if role in cash_rows:
        ca = tables['corporate_actions']
        paid = float(ca.loc[ca.phase.isin(['pay_close', 'weekend_pay_open']), 'cash'].sum())
        coverage = (paid - float(o.dividend_tax_cny.sum())) / float(d.withdrawal_cny.sum())
        assert abs(coverage - cash_rows[role]['net_paid_coverage']) < 1e-12
    checked.append({'role': role, 'account_id': ref['account_id'], 'sessions': len(d),
                    'metrics_match': True, 'native_cost_identity_match': True,
                    'net_paid_coverage': cash_rows.get(role, {}).get('net_paid_coverage')})
cutoff = '2022-07-07'
before = books['candidate']['daily_equity'].query('trade_date < @cutoff')
warmup = {}
for role in ['control', 'parent', 'extra', 'reverse']:
    other = books[role]['daily_equity'].query('trade_date < @cutoff')
    assert before.trade_date.equals(other.trade_date)
    warmup[role] = float((before.nav_cny - other.nav_cny).abs().max())
    assert warmup[role] < .01
order_path = CHILD / 'reports' / RUN / 'receipts/FIRE68-01-review-order.json'
order = read_json(order_path)
assert order['completed_candidates_at_review'] == ['FIRE68-01']
refs = [reference(p) for p in [machine_path, result_path, HUMAN / 'review.md',
    HUMAN / 'metrics-summary.json', HUMAN / 'judgment.json', OUT / 'analysis/FIRE68-01/metrics.json', order_path]]
store = CentralStore()
archive = store.archive_evidence(refs, ROOT)
store.resolve_many(r['sha256'] for r in refs)
target = ROOT / 'reports/fire-ten-rounds-20261001-b/receipts/round-10/first-realization-check.json'
assert not target.exists()
write_json(target, {'run_id': RUN, 'candidate': 'FIRE68-01', 'checked_roles': checked,
    'account_refs_hashed': len(machine['account_refs']), 'parent_account_replays': 0,
    'warmup_sessions': len(before), 'warmup_max_nav_difference_cny': warmup,
    'first_execution': machine['account_summary']['roles']['candidate']['first_execution'],
    'new_rule_sessions': machine['account_summary']['roles']['candidate']['periods']['new_rule']['sessions'],
    'full_drawdown_window': detail['drawdown_window'],
    'limitation': 'Whole-cohort worst drawdown is in common warmup; it cannot establish equal new-rule risk.',
    'refs': refs, 'archive': archive, 'NAS_readback': True})
store.archive_evidence([reference(target)], ROOT)
print('FIRE68-01 original roles', len(checked), 'account refs', len(machine['account_refs']),
      'warmup', len(before), 'new-rule', machine['account_summary']['roles']['candidate']['periods']['new_rule']['sessions'],
      'coverage', cash_rows['candidate_withdrawal']['net_paid_coverage'], flush=True)
