"""Verify FIRE78 first human reading and original allocation semantics, without replay."""
import argparse
from pathlib import Path
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.session import reference
from quant_research.core.evaluation import paired_metrics

ROOT = Path(__file__).resolve().parents[3]
BATCH = 'fire-ten-rounds-20261002'
RUN = 'research-9e612f98ed274f5db0bd9bc6ecc9b501'
CHILD = Path('D:/git/quant-research-fire-ten-20261002-10')
OUT = CHILD / 'artifacts/research-sessions' / RUN


def main(order_file):
    dest = ROOT / 'reports' / BATCH / 'receipts/round-10/first-economic-review.json'
    assert not dest.exists()
    proof_path = ROOT / 'artifacts' / BATCH / 'round-10-first-metric-check.json'
    proof = read_json(proof_path)
    assert len(proof['records']) == 26 and all(r['status'] == 'passed' for r in proof['records'])
    assert sum(r['nonBase_participation_checked'] for r in proof['records']) == 21
    assert sum(r['cash_coverage_checked'] for r in proof['records']) == 10
    assert max(r['positive_quantity_slots_max'] for r in proof['records']) == 10
    assert sum(r['zero_mark_position_rows'] for r in proof['records']) == 0
    store = CentralStore()
    session, revision = store.get('research_session', 'bank_fire_cashflow/' + RUN)
    assert len(session['comparisons']) == 1
    comp = session['comparisons'][0]
    assert comp['item_id'] == 'FIRE78-01' and comp['accounts'] == proof['native_comparisons'][0]['comparison']['accounts']
    cache = RunStore(comp['account_root'])
    formations = 0
    for role, account in comp['accounts'].items():
        if role.startswith('base:'):
            continue
        tables, _ = cache.load_account(account['account_id'], account['identity'], required=True)
        for day, targets in tables['frozen_targets'].groupby('formation_date'):
            positive = targets.loc[targets.target_weight.gt(0)].set_index('ts_code').target_weight
            stocks = positive.drop(index=['511010.SH', '511260.SH'])
            assert len(stocks) == 8 and stocks.sub(.0625).abs().max() < 1e-12
            assert abs(positive['511010.SH']-.25) < 1e-12 and abs(positive['511260.SH']-.15) < 1e-12
            assert abs(positive.sum()-.90) < 1e-12
            formations += 1
    assert formations == 21 * 17
    m = read_json(OUT / 'analysis/FIRE78-01/metrics.json')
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
    order_path = CHILD / 'reports' / RUN / 'receipts' / order_file
    order = read_json(order_path)
    assert [order[k] for k in ('N', 'M', 'R')] == [1, 1, 1]
    assert file_hash(Path(order['review_ref']['path'])) == order['review_ref']['sha256']
    review = read_json(Path(order['review_ref']['path']))
    assert file_hash(Path(review['report_ref']['path'])) == review['report_ref']['sha256']
    source = CHILD / 'src/quant_research/markets/cash_account.py'
    code = source.read_text(encoding='utf-8')
    for term in ('reserve = initial_cash*.08 if withdrawal else 0.', 'investable = max(0., last_nav-reserve)', 'allocation = investable*request["target_weight"]'):
        assert term in code
    refs = [reference(Path(__file__)), reference(proof_path), reference(order_path), order['review_ref'],
            review['report_ref'], reference(source), reference(CHILD / 'reports' / RUN / 'plan.md'),
            reference(ROOT / 'reports' / BATCH / 'round-10-first-economic-review.md'),
            reference(ROOT / 'reports' / BATCH / 'allocation-semantics-note.md'),
            reference(ROOT / 'reports' / BATCH / 'round-10-direction-review.md'),
            reference(ROOT / 'artifacts' / BATCH / 'logs/round10-first-native-check.stdout.txt')]
    refs += [reference(p) for p in (CHILD / 'reports' / RUN / 'candidates/FIRE78-01').glob('*') if p.is_file()]
    refs += [reference(p) for p in (OUT / 'analysis/FIRE78-01').glob('*.json')]
    archive = store.archive_evidence(refs, ROOT)
    store.resolve_many(r['sha256'] for r in refs)
    write_json(dest, {'run_id': RUN, 'status': 'passed', 'session_revision': revision,
                     'raw_roles': 26, 'period_summaries': 52, 'nonBase_participation': 21, 'cash_checks': 10,
                     'annual_comparisons_verified': len(m['yearly']) * 4,
                     'native_target_allocation_role_formations': formations,
                     'allocation_clarification': 'Target weights multiply prior NAV net of the fixed 80000 reserve for withdrawal scenarios. Frozen prose and original reviews retained; linked corrected review and parent note clarify semantics without replay.',
                     'parent_read_error': 'Earlier read guessed src/core/fire_account.py; actual source is src/quant_research/markets/cash_account.py. No changed accounts or source.',
                     'human_conclusion': 'Frozen joint basket selection underperforms all three necessary controls and deployed Base in all five return scenarios. Slightly lower ordinary volatility does not provide better wealth or drawdown than low individual variance or stock-only greedy. Paid distribution coverage below Base; reject replacement and complete the other four unchanged hypotheses serially.',
                     'parent_backtests': 0, 'refs': refs, 'archive': archive, 'NAS_readback': True})
    store.archive_evidence([reference(dest)], ROOT)
    store.resolve(reference(dest)['sha256'])
    print('FIRE78 first review, annual native slices, contributions and allocation semantics verified; NAS passed.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--order', required=True)
    main(parser.parse_args().order)
