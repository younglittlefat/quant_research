"""Bind FIRE75 first human reading to ordinary contributions and annual native slices."""
from pathlib import Path
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.session import reference
from quant_research.core.evaluation import paired_metrics

ROOT = Path(__file__).resolve().parents[3]
BATCH = 'fire-ten-rounds-20261002'
RUN = 'research-4f336a16ee924bf885421c11ba8b3b7d'
CHILD = Path('D:/git/quant-research-fire-ten-20261002-07')
OUT = CHILD / 'artifacts/research-sessions' / RUN
FOLDER = OUT / 'analysis/FIRE75-01'
DEST = ROOT / 'reports' / BATCH / 'receipts/round-07/first-economic-review.json'
assert not DEST.exists()
proof_path = ROOT / 'artifacts' / BATCH / 'round-07-first-metric-check.json'
proof = read_json(proof_path)
assert len(proof['records']) == 31 and all(r['status'] == 'passed' for r in proof['records'])
assert sum(r['nonBase_participation_checked'] for r in proof['records']) == 26
assert sum(r['cash_coverage_checked'] for r in proof['records']) == 12
assert max(r['positive_quantity_slots_max'] for r in proof['records']) == 13
assert sum(r['zero_mark_position_rows'] for r in proof['records']) == 0
store = CentralStore()
session, revision = store.get('research_session', 'bank_fire_cashflow/' + RUN)
comp = next(row for row in session['comparisons'] if row['item_id'] == 'FIRE75-01')
assert comp['accounts'] == proof['native_comparisons'][0]['comparison']['accounts']
cache = RunStore(comp['account_root'])
m = read_json(FOLDER / 'metrics.json')
books, contributions = {}, {}
for role in m['attribution']:
    a = comp['accounts'][role]
    tables, _ = cache.load_account(a['account_id'], a['identity'], required=True)
    books[role] = tables
    p = tables['positions'].groupby('ts_code').pnl_contribution_cny.sum()
    contributions[role] = p
    expected = m['attribution'][role]
    assert abs(p.sum() - expected['total_net_pnl_cny']) < .01
    assert abs(p.reindex(['511010.SH', '511260.SH']).fillna(0).sum() - expected['government_pnl_cny']) < .01
    assert abs(p.drop(index=['511010.SH', '511260.SH', '518880.SH'], errors='ignore').sum() - expected['stocks_pnl_cny']) < .01
    for name in ('top5', 'bottom5'):
        for code, amount in expected[name].items():
            assert abs(p[code] - amount) < .01
for role, expected in m['contribution_differences'].items():
    difference = contributions['candidate'].sub(contributions[role], fill_value=0)
    assert abs(difference.sum() - expected['net_pnl_difference_cny']) < .01
    for name in ('top5', 'bottom5'):
        for code, amount in expected[name].items():
            assert abs(difference[code] - amount) < .01
    fee_difference = books[role]['daily_equity'].cost_cny.sum() - books['candidate']['daily_equity'].cost_cny.sum()
    assert abs(fee_difference - expected['cost_saving_cny']) < .01
    assert abs(difference.sum() - fee_difference - expected['fixed_book_gross_addback_difference_cny']) < .01
    for original in m['yearly'][role]:
        returns = []
        for book_role in ('candidate', role):
            d = books[book_role]['daily_equity'].set_index('trade_date')
            returns.append(d.loc[d.index.year == original['year'], 'daily_return'])
        actual = paired_metrics(*returns)
        for side in ('candidate', 'control'):
            for key, value in actual[side].items():
                assert abs(value - original[side][key]) < 1e-10
        for key in ('annual_return_gap', 'volatility_increment', 'drawdown_increment'):
            assert abs(actual[key] - original[key]) < 1e-10
states = read_json(OUT / 'target-preflight.json')['FIRE75-01']['formation_states']
pair_means = {}
for role in ('candidate', 'risk'):
    means = [sum(r['entropy_pair_count'] for r in state['selected_source']) / 10
             for state in states[role] if not state['warmup']]
    pair_means[role] = [min(means), max(means)]
assert pair_means == {'candidate': [102.8, 114.9], 'risk': [94.5, 107.6]}
order_path = CHILD / 'reports' / RUN / 'receipts/FIRE75-01-review-order.json'
order = read_json(order_path)
assert file_hash(Path(order['review_ref']['path'])) == order['review_ref']['sha256']
store.archive_evidence([order['review_ref']], ROOT)
store.resolve(order['review_ref']['sha256'])
progress_path = CHILD / 'reports' / RUN / 'receipts/task-progress-after-first.json'
progress = read_json(progress_path)
assert [progress[k] for k in ('N', 'M', 'R')] == [1, 1, 1]
refs = [reference(Path(__file__)), reference(proof_path), reference(order_path), reference(progress_path),
        order['review_ref'], reference(ROOT / 'reports' / BATCH / 'round-07-first-economic-review.md')]
refs += [reference(Path(__file__).with_name('round07_first_review.py')),
         reference(ROOT / 'artifacts' / BATCH / 'round07-first-human.stdout.txt')]
refs += [reference(CHILD / 'reports' / RUN / 'candidates/FIRE75-01' / name)
         for name in ('review.md', 'judgment.json', 'metrics-summary.json')]
refs += [reference(p) for p in FOLDER.glob('*.json')]
archive = store.archive_evidence(refs, ROOT)
store.resolve_many(r['sha256'] for r in refs)
write_json(DEST, {'run_id': RUN, 'status': 'passed', 'session_revision': revision,
                 'raw_roles': 31, 'period_summaries': 62, 'nonBase_participation': 26, 'cash_checks': 12,
                 'annual_comparisons_verified': len(m['yearly']) * 4, 'selected_pair_mean_ranges': pair_means,
                 'linked_correction': 'The original parent checker tried NAS resolve before archiving the newly registered first economic review object. Its numerical checks had passed. Preserve original checker/stdout; this version verifies the immutable local SHA, registers that exact object and resolves it before continuing. No account or human judgment changed.',
                 'human_conclusion': 'Current low conditional entropy ranking unsupported versus required mean-sign/low-variance controls and deployed Base. Limited weaker-control advantages do not identify independent sequence value. Continue remaining frozen hypotheses after this first review.',
                 'parent_backtests': 0, 'refs': refs, 'archive': archive, 'NAS_readback': True})
store.archive_evidence([reference(DEST)], ROOT)
store.resolve(reference(DEST)['sha256'])
print('FIRE75 first human review, native contribution differences, annual slices and pair counts verified; NAS passed.', flush=True)
