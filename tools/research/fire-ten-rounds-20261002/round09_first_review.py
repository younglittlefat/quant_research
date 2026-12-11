"""Bind FIRE77 first human reading to unchanged native contribution and annual books."""
from pathlib import Path
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.session import reference
from quant_research.core.evaluation import paired_metrics

ROOT = Path(__file__).resolve().parents[3]
BATCH = 'fire-ten-rounds-20261002'
RUN = 'research-8f71cf0e948e4323b0b41952c98a1ba6'
CHILD = Path('D:/git/quant-research-fire-ten-20261002-09')
OUT = CHILD / 'artifacts/research-sessions' / RUN
FOLDER = OUT / 'analysis/FIRE77-01'
DEST = ROOT / 'reports' / BATCH / 'receipts/round-09/first-economic-review.json'
assert not DEST.exists()
proof_path = ROOT / 'artifacts' / BATCH / 'round-09-first-metric-check.json'
proof = read_json(proof_path)
assert len(proof['records']) == 26 and all(r['status'] == 'passed' for r in proof['records'])
assert sum(r['nonBase_participation_checked'] for r in proof['records']) == 21
assert sum(r['cash_coverage_checked'] for r in proof['records']) == 10
assert max(r['positive_quantity_slots_max'] for r in proof['records']) == 13
assert sum(r['zero_mark_position_rows'] for r in proof['records']) == 0
store = CentralStore()
session, revision = store.get('research_session', 'bank_fire_cashflow/' + RUN)
assert len(session['comparisons']) == 1
comp = session['comparisons'][0]
assert comp['item_id'] == 'FIRE77-01' and comp['accounts'] == proof['native_comparisons'][0]['comparison']['accounts']
cache = RunStore(comp['account_root'])
allocation_formations = 0
for role, account in comp['accounts'].items():
    if role.startswith('base:'):
        continue
    tables, _ = cache.load_account(account['account_id'], account['identity'], required=True)
    for day, targets in tables['frozen_targets'].groupby('formation_date'):
        positive = targets.loc[targets.target_weight.gt(0)].set_index('ts_code').target_weight
        stocks = positive.drop(index=['511010.SH', '511260.SH'])
        assert len(stocks) == 10 and stocks.sub(.04).abs().max() < 1e-12
        assert abs(positive['511010.SH']-.35) < 1e-12 and abs(positive['511260.SH']-.15) < 1e-12
        assert abs(positive.sum()-.90) < 1e-12
        allocation_formations += 1
assert allocation_formations == 21 * 17
m = read_json(FOLDER / 'metrics.json')
books, contributions = {}, {}
for role in m['attribution']:
    account = comp['accounts'][role]
    tables, _ = cache.load_account(account['account_id'], account['identity'], required=True)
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
    delta = contributions['candidate'].sub(contributions[role], fill_value=0)
    assert abs(delta.sum() - expected['net_pnl_difference_cny']) < .01
    for name in ('top5', 'bottom5'):
        for code, amount in expected[name].items():
            assert abs(delta[code] - amount) < .01
    saving = books[role]['daily_equity'].cost_cny.sum() - books['candidate']['daily_equity'].cost_cny.sum()
    assert abs(saving - expected['cost_saving_cny']) < .01
    assert abs(delta.sum() - saving - expected['fixed_book_gross_addback_difference_cny']) < .01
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
order_path = CHILD / 'reports' / RUN / 'receipts/FIRE77-01-review-order-v2.json'
order = read_json(order_path)
assert file_hash(Path(order['review_ref']['path'])) == order['review_ref']['sha256']
review = read_json(Path(order['review_ref']['path']))
assert file_hash(Path(review['report_ref']['path'])) == review['report_ref']['sha256']
progress_path = CHILD / 'reports' / RUN / 'receipts/task-progress-after-first.json'
progress = read_json(progress_path)
assert [progress[k] for k in ('N', 'M', 'R')] == [1, 1, 1]
refs = [reference(Path(__file__)), reference(proof_path), reference(order_path), reference(progress_path),
        order['review_ref'], review['report_ref'], reference(ROOT / 'reports' / BATCH / 'round-09-first-economic-review.md'),
        reference(ROOT / 'artifacts' / BATCH / 'round09-first-native.stdout.txt')]
refs += [reference(Path(__file__).with_name('round09_first_review_draft_v1.py')),
         reference(ROOT / 'artifacts' / BATCH / 'round09-first-human.stdout.txt')]
refs += [reference(p) for p in (CHILD / 'reports' / RUN / 'candidates/FIRE77-01').glob('*') if p.is_file()]
refs += [reference(p) for p in FOLDER.glob('*.json')]
archive = store.archive_evidence(refs, ROOT)
store.resolve_many(r['sha256'] for r in refs)
write_json(DEST, {'run_id': RUN, 'status': 'passed', 'session_revision': revision,
                 'raw_roles': 26, 'period_summaries': 52, 'nonBase_participation': 21, 'cash_checks': 10,
                 'annual_comparisons_verified': len(m['yearly']) * 4,
                 'native_target_allocation_role_formations': allocation_formations,
                 'linked_explanation_correction': 'Original human prose incorrectly said industry-neutral; current v2 clarifies whole-common-pool leave-one-out median without industry neutralization or residualization. Original review and central delivery preserved; frozen accounts and results unchanged.',
                 'parent_checker_correction': 'Initial parent helper assumed a task-progress-after-first-v2 filename. Actual published first progress is the unchanged 1/1/1 receipt without that suffix. Initial helper and failed stdout retained; v2 economic review still explicitly bound. No market replay.',
                 'human_conclusion': 'Frozen ordinal joint-tail ranking unsupported versus all necessary continuous co-downside, low-beta and raw-low-variance controls across five return scenarios, and versus deployed Base. Net paid coverage exceeds low beta but not the other controls or Base; no replacement qualification. Continue four different unchanged hypotheses after immediate first review.',
                 'parent_backtests': 0, 'refs': refs, 'archive': archive, 'NAS_readback': True})
store.archive_evidence([reference(DEST)], ROOT)
store.resolve(reference(DEST)['sha256'])
print('FIRE77 first human review, contribution differences and annual slices verified; NAS passed.', flush=True)
