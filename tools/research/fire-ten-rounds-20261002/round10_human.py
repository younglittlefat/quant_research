"""Seal FIRE78 economic reading and check native attribution, annual slices and Holm."""
from pathlib import Path
from collections import Counter
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.session import reference
from quant_research.core.evaluation import holm, paired_metrics

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261002-10')
RUN = 'research-9e612f98ed274f5db0bd9bc6ecc9b501'
BATCH = 'fire-ten-rounds-20261002'
SOURCE = CHILD / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / BATCH


def main():
    destination = REPORT / 'receipts/round-10/human-interpretation-check.json'
    assert not destination.exists()
    proof_paths = [ROOT / 'artifacts' / BATCH / f'round-10-{name}-metric-check.json'
                   for name in ('first', 'remaining')]
    receipts = [read_json(path) for path in proof_paths]
    records = [row for receipt in receipts for row in receipt['records']]
    native = {row['comparison']['item_id']: row for receipt in receipts for row in receipt['native_comparisons']}
    assert len(native) == 5 and len(records) == 135 and all(row['status'] == 'passed' for row in records)
    assert sum(row['nonBase_participation_checked'] for row in records) == 110
    assert sum(row['cash_coverage_checked'] for row in records) == 52
    zero_rows = sum(row['zero_mark_position_rows'] for row in records)
    max_slots = max(row['positive_quantity_slots_max'] for row in records)
    assert max_slots <= 14  # Actual zero-mark rows and occupied slots are reported, never inferred from target count.
    store = CentralStore()
    session, revision = store.get('research_session', 'bank_fire_cashflow/' + RUN)
    comps = {row['item_id']: row for row in session['comparisons']}
    refs = [reference(Path(__file__)), reference(REPORT / 'round-10-economic-interpretation.md')]
    refs += [reference(p) for p in proof_paths]
    refs.append(reference(REPORT / 'allocation-semantics-note.md'))
    first_path = REPORT / 'receipts/round-10/first-economic-review.json'
    first = read_json(first_path)
    assert first['status'] == 'passed' and first['annual_comparisons_verified'] == 16
    refs.append(reference(first_path))
    reviews, annual_checks, contributions_checked = {}, 16, 5
    allocation_formations = first['native_target_allocation_role_formations']
    target_path = SOURCE / 'target-preflight.json'
    target_proof = read_json(target_path)
    mechanism_checks, execution_checks = 0, 0
    refs.append(reference(target_path))
    for i in range(1, 6):
        item = f'FIRE78-{i:02}'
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
        diagnosis = read_json(folder / 'mechanism-diagnostics.json')
        assert diagnosis['source_preflight_ref']['sha256'] == file_hash(target_path)
        assert diagnosis['target_difference_counts'] == target_proof[item]['target_interventions']
        for role, states in target_proof[item]['formation_states'].items():
            active = [s for s in states if not s['warmup']]
            selected = pd.DataFrame([dict(row, formation=s['formation']) for s in active for row in s['selected_source']])
            expected = diagnosis['frozen_selected_source_by_role'][role]
            counts = Counter(selected.ts_code)
            for key, value in {'formation_count': len(active), 'selected_seats': len(selected),
                               'unique_selected_codes': len(counts), 'repeated_code_max_seats': max(counts.values()),
                               'source_pool_min': min(s['source_pool'] for s in active),
                               'industry_max_selected': int(selected.groupby(['formation', 'industry']).size().max())}.items():
                assert expected[key] == value, (item, role, key)
            for field, summary in expected.items():
                if field in selected and isinstance(summary, dict) and set(summary) == {'min', 'median', 'max'}:
                    for key in summary:
                        assert abs(summary[key] - float(getattr(selected[field], key)())) < 1e-12
            if item == 'FIRE78-03':
                assert expected['signed_asymmetry']['positive_component_exceeds_negative_seats'] == int(selected.positive_state_variance.gt(selected.negative_state_variance).sum())
            for name, numerator, denominator in [('central_kurtosis', 'fourth_moment', 'population_variance'),
                                                  ('goodwill_fraction', 'balance78_goodwill', 'balance78_total_assets')]:
                if name in expected:
                    divisor = selected[denominator].pow(2) if name == 'central_kurtosis' else selected[denominator]
                    ratio = selected[numerator] / divisor
                    for key in ('min', 'median', 'max'):
                        assert abs(expected[name][key] - float(getattr(ratio, key)())) < 1e-12
            mechanism_checks += 1
        cache = RunStore(comp['account_root'])
        for role, account in comp['accounts'].items():
            tables, _ = cache.load_account(account['account_id'], account['identity'], required=True)
            held = tables['positions'].loc[tables['positions'].position_after.gt(0)]
            fills = tables['orders'].loc[tables['orders'].fill_quantity.ne(0)]
            expected = diagnosis['actual_execution_by_role'][role]
            assert expected['account_id'] == account['account_id']
            for key, value in {'positive_quantity_active_sessions': int(held.trade_date.nunique()),
                               'actual_trade_sessions': int(fills.trade_date.nunique()),
                               'filled_buy_orders': int(fills.fill_quantity.gt(0).sum()),
                               'filled_sell_orders': int(fills.fill_quantity.lt(0).sum()),
                               'max_positive_quantity_slots': int(held.groupby('trade_date').ts_code.nunique().max()),
                               'zero_mark_positive_quantity_session_rows': int(held.market_value.eq(0).sum())}.items():
                assert expected[key] == value, (item, role, key)
            assert abs(expected['mean_receivable_cny'] - tables['daily_equity'].receivable_cny.mean()) < 1e-8
            assert abs(expected['terminal_receivable_cny'] - tables['daily_equity'].receivable_cny.iloc[-1]) < 1e-8
            execution_checks += 1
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
                assert len(stocks) == 8 and stocks.sub(.0625).abs().max() < 1e-12
                assert abs(positive['511010.SH']-.25) < 1e-12 and abs(positive['511260.SH']-.15) < 1e-12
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
    assert stats['items'] == list(reviews)
    raw = []
    for item in stats['items']:
        path = SOURCE / 'campaign' / item / 'bank_fire_cashflow/items' / item / 'result.json'
        result = read_json(path)
        assert result['item_id'] == item
        raw.append(result['inference']['one_sided_p'])
        refs.append(reference(path))
    assert stats['raw_p'] == raw and list(holm(raw)) == stats['public_holm_adjusted_p']
    assert file_hash(ROOT / 'src/quant_research/core/evaluation.py') == stats['evaluator_ref']['sha256']
    refs += [reference(stats_path), stats['evaluator_ref'], stats['plan_ref']]
    refs += [reference(p) for p in (CHILD / 'reports' / RUN).rglob('*correction*.json')]
    refs += [reference(ROOT / 'artifacts' / BATCH / name) for name in
             ('logs/round10-remaining-native.stdout.txt',)]
    assert annual_checks == 84 and contributions_checked == 26 and allocation_formations == 1870
    assert mechanism_checks == 26 and execution_checks == 135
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
                            'frozen_selected_role_summaries_verified': mechanism_checks,
                            'native_role_activity_summaries_verified': execution_checks,
                            'five_item_holm': stats, 'formal_replacements': 0,
                            'new_certified_bases': 0, 'parent_backtests': 0,
                            'parent_read_note': 'A read initially guessed non-existent round09_finalize_check.py; an optional progress read also guessed an absent child stdout directory. Actual paths were then enumerated with rg. No evidence or account was changed.',
                            'refs': refs, 'archive': archive, 'NAS_readback': True})
    ref = reference(destination)
    store.archive_evidence([ref], ROOT)
    store.resolve(ref['sha256'])
    print('FIRE78 five human reviews, 135 roles, 270 summaries, attribution, annual slices and common Holm checked; NAS passed.', flush=True)


if __name__ == '__main__':
    main()
