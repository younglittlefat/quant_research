"""Seal FIRE77 economic reading and check native attribution, annual slices and Holm."""
from pathlib import Path
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.session import reference
from quant_research.core.evaluation import holm, paired_metrics

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261002-09')
RUN = 'research-8f71cf0e948e4323b0b41952c98a1ba6'
BATCH = 'fire-ten-rounds-20261002'
SOURCE = CHILD / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / BATCH


def main():
    destination = REPORT / 'receipts/round-09/human-interpretation-check.json'
    assert not destination.exists()
    proof_paths = [ROOT / 'artifacts' / BATCH / f'round-09-{name}-metric-check.json'
                   for name in ('first', 'remaining')]
    receipts = [read_json(path) for path in proof_paths]
    records = [row for receipt in receipts for row in receipt['records']]
    native = {row['comparison']['item_id']: row for receipt in receipts for row in receipt['native_comparisons']}
    assert len(native) == 5 and len(records) == 135 and all(row['status'] == 'passed' for row in records)
    assert sum(row['nonBase_participation_checked'] for row in records) == 110
    assert sum(row['cash_coverage_checked'] for row in records) == 52
    zero_rows = sum(row['zero_mark_position_rows'] for row in records)
    max_slots = max(row['positive_quantity_slots_max'] for row in records)
    assert max_slots == 13 and zero_rows == 0
    store = CentralStore()
    session, revision = store.get('research_session', 'bank_fire_cashflow/' + RUN)
    comps = {row['item_id']: row for row in session['comparisons']}
    refs = [reference(Path(__file__)), reference(REPORT / 'round-09-economic-interpretation.md')]
    refs += [reference(p) for p in proof_paths]
    first_path = REPORT / 'receipts/round-09/first-economic-review.json'
    first = read_json(first_path)
    assert first['status'] == 'passed' and first['annual_comparisons_verified'] == 16
    refs.append(reference(first_path))
    reviews, annual_checks, contributions_checked = {}, 16, 5
    allocation_formations = first['native_target_allocation_role_formations']
    for i in range(1, 6):
        item = f'FIRE77-{i:02}'
        comp = comps[item]
        assert comp['accounts'] == native[item]['comparison']['accounts']
        latest = [d['economic_review_ref'] for d in session['deliveries']
                  if d.get('comparison_id') == comp['comparison_id'] and d.get('economic_review_ref')][-1]
        machine = read_json(Path(latest['path']))
        assert reference(Path(latest['path'])) == latest
        assert machine['comparison_id'] == comp['comparison_id'] and machine['summary_version'] == 2
        assert file_hash(Path(machine['report_ref']['path'])) == machine['report_ref']['sha256']
        reviews[item] = machine['report_ref']
        refs += [latest, machine['report_ref']]
        folder = SOURCE / 'analysis' / item
        refs += [reference(p) for p in folder.glob('*.json')]
        if i == 1:
            continue
        m = read_json(folder / 'metrics.json')
        cache = RunStore(comp['account_root'])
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
            contributions_checked += 1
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
                annual_checks += 1
    stats_path = CHILD / 'reports' / RUN / 'receipts/five-item-holm.json'
    stats = read_json(stats_path)
    assert stats['predeclared_items'] == list(reviews)
    raw = []
    for item in stats['predeclared_items']:
        path = SOURCE / 'campaign' / item / 'bank_fire_cashflow/items' / item / 'result.json'
        result = read_json(path)
        assert result['item_id'] == item
        raw.append(result['inference']['one_sided_p'])
        refs.append(reference(path))
    assert stats['raw_p'] == raw and list(holm(raw)) == stats['public_holm_adjusted_p']
    assert file_hash(ROOT / 'src/quant_research/core/evaluation.py') == stats['evaluation_ref']['sha256']
    refs += [reference(stats_path), stats['evaluation_ref'], stats['plan_ref']]
    refs += [reference(p) for p in (CHILD / 'reports' / RUN).rglob('*correction*.json')]
    refs += [reference(ROOT / 'artifacts' / BATCH / name) for name in
             ('round09-remaining-native.stdout.txt',)]
    assert annual_checks == 84 and contributions_checked == 26 and allocation_formations == 1870
    refs = list({(ref['path'], ref['sha256']): ref for ref in refs}.values())
    archive = store.archive_evidence(refs, ROOT)
    store.resolve_many(ref['sha256'] for ref in refs)
    write_json(destination, {'status': 'passed', 'run_id': RUN, 'session_revision': revision,
                            'human_reviews': reviews, 'native_roles': 135, 'native_period_summaries': 270,
                            'nonBase_participation': 110, 'cash_checks': 52,
                            'zero_mark_positive_position_rows': zero_rows, 'maximum_positive_quantity_slots': max_slots,
                            'annual_comparisons_verified': annual_checks,
                            'ordinary_role_contributions_verified': contributions_checked,
                            'native_target_allocation_role_formations': allocation_formations,
                            'five_item_holm': stats, 'formal_replacements': 0,
                            'new_certified_bases': 0, 'parent_backtests': 0,
                            'refs': refs, 'archive': archive, 'NAS_readback': True})
    ref = reference(destination)
    store.archive_evidence([ref], ROOT)
    store.resolve(ref['sha256'])
    print('FIRE77 five human reviews, 135 roles, 270 summaries, attribution, annual slices and common Holm checked; NAS passed.', flush=True)


if __name__ == '__main__':
    main()
