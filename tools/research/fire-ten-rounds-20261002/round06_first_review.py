"""Bind FIRE74 first human review to its current holders and immutable books."""
from pathlib import Path
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.session import reference
from quant_research.core.evaluation import metrics

ROOT = Path(__file__).resolve().parents[3]
BATCH = 'fire-ten-rounds-20261002'
RUN = 'research-7afc15b58d80462b8ad047f3257504db'
CHILD = Path('D:/git/quant-research-fire-ten-20261002-06')
FOLDER = CHILD / 'artifacts/research-sessions' / RUN / 'analysis/FIRE74-01'


def main():
    destination = ROOT / 'reports' / BATCH / 'receipts/round-06/first-economic-review.json'
    assert not destination.exists()
    proof_path = ROOT / 'artifacts' / BATCH / 'round-06-first-metric-check.json'
    proof = read_json(proof_path)
    assert len(proof['records']) == 31 and all(r['status'] == 'passed' for r in proof['records'])
    assert sum(r['nonBase_participation_checked'] for r in proof['records']) == 26
    store = CentralStore()
    session, revision = store.get('research_session', 'bank_fire_cashflow/' + RUN)
    comp = next(row for row in session['comparisons'] if row['item_id'] == 'FIRE74-01')
    assert comp['accounts'] == proof['native_comparisons'][0]['comparison']['accounts']
    cache = RunStore(comp['account_root'])
    holder = read_json(FOLDER / 'issuer-holder-eligibility.json')
    books = {}
    for role, account in comp['accounts'].items():
        if role not in ('candidate', 'base:candidate') and not role.startswith('parent'):
            continue
        tables, _ = cache.load_account(account['account_id'], account['identity'], required=True)
        books[role] = tables
        if not role.startswith('parent'):
            continue
        expected = holder['affected_accounts'][role]
        assert expected['account_id'] == account['account_id']
        p = tables['positions']
        z = p.loc[p.position_after.gt(0) & p.market_value.eq(0)]
        assert len(z) == expected['zero_code_session_rows'] == 829
        assert z.trade_date.nunique() == expected['distinct_sessions_with_any_zero_mark'] == 679
        for code, record in expected['codes'].items():
            orders = tables['orders']
            buys = orders.loc[orders.ts_code.eq(code) & orders.fill_quantity.gt(0)]
            assert str(buys.trade_date.min().date()) == record['first_native_buy']
            assert int((z.ts_code == code).sum()) == record['zero_code_session_rows']
            for date, field in [('2022-10-26','quantity_at_2022_10_26_vote'),
                                ('2023-02-07','quantity_at_2023_02_07_record'),
                                ('2025-04-16','quantity_at_2025_04_16_record')]:
                quantity = p.loc[p.trade_date.eq(pd.Timestamp(date)) & p.ts_code.eq(code), 'position_after'].sum()
                assert quantity == record[field]
            if code == '002013.SZ':
                assert record['quantity_at_2022_10_26_vote'] == 0
    report = read_json(FOLDER / 'metrics.json')
    for row in report['yearly']['base:candidate']:
        for role, key in [('candidate','candidate'),('base:candidate','control')]:
            daily = books[role]['daily_equity']
            selected = daily.loc[daily.trade_date.dt.year.eq(row['year'])]
            assert len(selected) == row[key]['sessions']
            for metric, value in metrics(selected.daily_return).items():
                assert abs(value - row[key][metric]) < 1e-10
    action = read_json(FOLDER / 'company-action-note.json')
    previous = read_json(ROOT / 'reports' / BATCH / 'receipts/round-05/human-interpretation-check.json')
    old_hashes = {row['original_ref']['sha256'] for row in previous['public_originals_read']}
    assert old_hashes == {row['pdf_ref']['sha256'] for row in action['originals']}
    refs = [reference(Path(__file__)), reference(proof_path),
            reference(ROOT / 'reports' / BATCH / 'round-06-first-economic-review.md'),
            reference(CHILD / 'reports' / RUN / 'candidates/FIRE74-01/review.md'),
            reference(CHILD / 'reports' / RUN / 'candidates/FIRE74-01/review-v2.md'),
            reference(CHILD / 'reports' / RUN / 'candidates/FIRE74-01/explanation-correction.json')]
    refs.extend(reference(FOLDER / name) for name in ('metrics.json','issuer-holder-eligibility.json',
                'company-action-note.json','qualification.json','active-window.json','reserve-semantics.json'))
    for row in action['originals']:
        for name in ('pdf_ref','text_ref'):
            assert file_hash(Path(row[name]['path'])) == row[name]['sha256']
            refs.append(row[name])
    archive = store.archive_evidence(refs, ROOT)
    store.resolve_many(ref['sha256'] for ref in refs)
    write_json(destination, {'run_id': RUN, 'status':'passed', 'session_revision':revision,
                'raw_roles':31, 'period_summaries':62, 'nonBase_participation':26,
                'cash_checks':12, 'holder_checks':holder['affected_accounts'],
                'public_originals_identical_to_previous_read':True,
                'human_conclusion':'Current HHI upgrade unsupported; actual-holder evidence limits parent valuation attribution. Continue four frozen hypotheses after first review registration; FIRE74-02 intervention gate remains failed.',
                'parent_backtests':0, 'refs':refs, 'archive':archive, 'NAS_readback':True})
    ref = reference(destination)
    store.archive_evidence([ref], ROOT)
    store.resolve(ref['sha256'])
    print('FIRE74 first human review, five current holder books and annual slices checked; NAS readback passed.', flush=True)


if __name__ == '__main__':
    main()
