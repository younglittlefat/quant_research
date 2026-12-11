"""Bind FIRE76 first human reading to ordinary contributions and annual native slices."""

from pathlib import Path

import pandas as pd



from quant_research.adapters.central import CentralStore

from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json

from quant_research.continuity.session import reference

from quant_research.core.evaluation import paired_metrics



ROOT = Path(__file__).resolve().parents[3]

BATCH = 'fire-ten-rounds-20261002'

RUN = 'research-31231ff314a84afaa4bb40fb610b9a4b'

CHILD = Path('D:/git/quant-research-fire-ten-20261002-08')

OUT = CHILD / 'artifacts/research-sessions' / RUN

FOLDER = OUT / 'analysis/FIRE76-01'

DEST = ROOT / 'reports' / BATCH / 'receipts/round-08/first-economic-review.json'

assert not DEST.exists()

proof_path = ROOT / 'artifacts' / BATCH / 'round-08-first-metric-check.json'

proof = read_json(proof_path)

assert len(proof['records']) == 26 and all(r['status'] == 'passed' for r in proof['records'])

assert sum(r['nonBase_participation_checked'] for r in proof['records']) == 21

assert sum(r['cash_coverage_checked'] for r in proof['records']) == 10

assert max(r['positive_quantity_slots_max'] for r in proof['records']) == 13

assert sum(r['zero_mark_position_rows'] for r in proof['records']) == 0

store = CentralStore()

session, revision = store.get('research_session', 'bank_fire_cashflow/' + RUN)

comp = next(row for row in session['comparisons'] if row['item_id'] == 'FIRE76-01')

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

order_path = CHILD / 'reports' / RUN / 'receipts/FIRE76-01-review-order-v2.json'

order = read_json(order_path)

assert file_hash(Path(order['review_ref']['path'])) == order['review_ref']['sha256']

store.archive_evidence([order['review_ref']], ROOT)

store.resolve(order['review_ref']['sha256'])

progress_path = CHILD / 'reports' / RUN / 'receipts/task-progress-after-first.json'

progress = read_json(progress_path)

assert [progress[k] for k in ('N', 'M', 'R')] == [1, 1, 1]

refs = [reference(Path(__file__)), reference(proof_path), reference(order_path), reference(progress_path),

        order['review_ref'], reference(ROOT / 'reports' / BATCH / 'round-08-first-economic-review.md')]

refs += [reference(ROOT / 'artifacts' / BATCH / 'round08-first-native.stdout.txt'),
         reference(Path(__file__).with_name('round08_first_review_draft_v1.py')),
         reference(ROOT / 'reports' / BATCH / 'round-08-first-economic-review-draft-v1.md')]

refs += [reference(CHILD / 'reports' / RUN / 'candidates/FIRE76-01' / name)

         for name in ('review.md', 'judgment.json', 'metrics-summary.json', 'review-v2.md', 'judgment-v2.json', 'explanation-correction.json')]

refs += [reference(p) for p in FOLDER.glob('*.json')]

archive = store.archive_evidence(refs, ROOT)

store.resolve_many(r['sha256'] for r in refs)

write_json(DEST, {'run_id': RUN, 'status': 'passed', 'session_revision': revision,

                 'raw_roles': 26, 'period_summaries': 52, 'nonBase_participation': 21, 'cash_checks': 10,

                 'annual_comparisons_verified': len(m['yearly']) * 4,

                 'parent_interpretation_correction':'Parent mistakenly generalized most roles 12 slots to the delayed candidate; unchanged native proof and child direct probe show 13. Parent communication and unexecuted draft preserved; original child 13 was correct. No account replay.',
                 'human_conclusion': 'Current raw common-factor coskew ranking unsupported versus every necessary low-beta, raw-low-variance and own-skew control in all five scenarios, and versus deployed Base. Reverse higher return does not grant a new signal or qualification. Continue remaining four unchanged hypotheses after this first review.',

                 'parent_backtests': 0, 'refs': refs, 'archive': archive, 'NAS_readback': True})

store.archive_evidence([reference(DEST)], ROOT)

store.resolve(reference(DEST)['sha256'])

print('FIRE76 first human review, native contribution differences, annual slices verified; NAS passed.', flush=True)

