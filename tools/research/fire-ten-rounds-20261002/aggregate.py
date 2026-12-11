"""Summarize the fifty accepted native reviews; never rerun market accounts."""
import csv
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT / 'reports/fire-ten-rounds-20261002'
SCENARIOS = ('normal', 'cost', 'delay', 'withdrawal', 'withdrawal_cost')


def main():
    target = REPORT / 'receipts/aggregate-results.json'
    assert not target.exists()
    with (REPORT / 'comparison-overview.csv').open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == len({row['candidate'] for row in rows}) == 50
    assert all(row['complete'] == 'True' and not row['missing_roles'] and row['account_errors'] == '0' for row in rows)
    assert all(float(row['initial_cash_cny']) == 1_000_000 for row in rows)
    indexed = {row['comparison_id']: row for row in rows}
    store = CentralStore()
    refs = [reference(Path(__file__)), reference(REPORT / 'comparison-overview.csv'), reference(REPORT / 'comparison-overview.md')]
    counts = {'N': 0, 'M': 0, 'R': 0, 'native_roles': 0, 'nonBase_participation': 0}
    bases, deployment, coverage_wins, wealth_wins = [], [], [], []
    for sequence in range(1, 11):
        folder = REPORT / 'receipts' / f'round-{sequence:02}'
        acceptance = read_json(folder / 'bank_fire_cashflow-acceptance.json')
        current = read_json(folder / 'current-check.json')
        retirement = read_json(folder / 'retirement.json')
        participation = read_json(folder / 'control-participation-check.json')
        assert acceptance['ready'] and retirement['status'] == 'preserved_and_pruned'
        assert participation['NAS_readback']
        for key in ('N', 'M', 'R'):
            counts[key] += acceptance[key]
        counts['native_roles'] += sum(row['native_summary_roles'] for row in current['checks'])
        counts['nonBase_participation'] += participation['non_base_roles_checked']
        body, revision = store.get('research_session', 'bank_fire_cashflow/' + current['run_id'])
        assert body['status'] == 'completed' and revision == current['session_revision']
        specifications = {row['comparison_id']: row for row in body['comparisons']}
        for check in current['checks']:
            row = indexed[check['comparison_id']]
            review = read_json(store.resolve(check['review_ref']['sha256']))
            spec = specifications[check['comparison_id']]
            base = review['account_summary']['roles']['base:' + spec['candidate_role'] + '_withdrawal']['periods']['full_cohort']
            balances, flows, separate = base['native_end_balances'], base['native_flow_totals'], base['native_separate_flows']
            coverage = 100 * (separate['paid_distribution_cny'] - separate['tax_ledger.tax_cny']) / flows['withdrawal_cny']
            baseline = {'normal_return_pct': float(row['normal_base_return_pct']),
                        'withdrawal_end_nav_cny': balances['nav_cny'],
                        'withdrawal_total_wealth_cny': balances['total_wealth_cny'],
                        'withdrawal_net_paid_coverage_pct': coverage}
            if bases:
                assert all(abs(baseline[k] - bases[0][k]) < 1e-7 for k in baseline)
            bases.append(baseline)
            if float(row['withdrawal_net_paid_distribution_coverage_pct']) > coverage:
                coverage_wins.append(row['candidate'])
            if float(row['withdrawal_end_total_wealth_cny']) > balances['total_wealth_cny']:
                wealth_wins.append(row['candidate'])
            result_path = Path(retirement['preserved_destination']) / Path(spec['result_path']).relative_to(Path(retirement['source']))
            result = read_json(result_path)
            assert result['item_id'] == row['candidate'] and result['status'] == 'completed'
            assert abs(result['comparison']['candidate']['annual_return'] * 100 - float(row['normal_annual_return_pct'])) < 1e-10
            deployment.append({'candidate': row['candidate'], 'deployment_allowed': result['deployment_allowed']})
            refs += [check['review_ref'], reference(result_path)]
        refs += [reference(folder / name) for name in ('bank_fire_cashflow-acceptance.json', 'current-check.json', 'retirement.json', 'control-participation-check.json')]
    assert counts == {'N': 50, 'M': 50, 'R': 50, 'native_roles': 1335, 'nonBase_participation': 1085}

    def extreme(field, which):
        row = which(rows, key=lambda row: float(row[field]))
        return {'candidate': row['candidate'], 'value': float(row[field]), 'name': row['name']}

    metrics = {name: {'min': extreme(field, min), 'max': extreme(field, max)} for name, field in (
        ('normal_return_pct', 'normal_annual_return_pct'),
        ('normal_volatility_pct', 'normal_annual_volatility_pct'),
        ('normal_drawdown_pct', 'normal_max_drawdown_pct'),
        ('withdrawal_total_wealth_cny', 'withdrawal_end_total_wealth_cny'),
        ('withdrawal_net_paid_coverage_pct', 'withdrawal_net_paid_distribution_coverage_pct'))}
    events = {scenario: {key: sum(float(row[scenario + '_' + key]) for row in rows)
                         for key in ('reserve_breach', 'forced_sale_count', 'unmet_withdrawal_cny')}
              for scenario in ('withdrawal', 'withdrawal_cost')}
    tests = read_json(REPORT / 'receipts/item-replacement-tests.json')
    test_refs = [ref for ref in tests['evidence_refs'] if '/src/' in ref['path'].replace('\\', '/') or '/tests/' in ref['path'].replace('\\', '/')]
    assert len(test_refs) == 4 and all(file_hash(Path(ref['path'])) == ref['sha256'] for ref in test_refs)
    refs += test_refs + [reference(REPORT / 'receipts/item-replacement-tests.json')]
    archive = store.archive_evidence(refs, ROOT)
    store.resolve_many(ref['sha256'] for ref in refs)
    result = {'status': 'passed', **counts, 'native_period_summaries': counts['native_roles'] * 2,
              'comparison_attempts': len(rows), 'economic_review_rate': counts['R'] / counts['M'],
              'base': bases[0], 'metrics': metrics,
              'return_above_base_by_scenario': {scenario: sum(float(row[scenario + '_delta_vs_base_pp']) > 0 for row in rows) for scenario in SCENARIOS},
              'return_above_matched_control_by_scenario': {scenario: sum(float(row[scenario + '_delta_vs_control_pp']) > 0 for row in rows) for scenario in SCENARIOS},
              'net_paid_coverage_above_base': coverage_wins, 'withdrawal_wealth_above_base': wealth_wins,
              'candidate_withdrawal_events': events, 'deployment_allowed': deployment,
              'deployment_allowed_count': sum(row['deployment_allowed'] for row in deployment),
              'distinct_targeted_tests': tests['distinct_relevant_tests'], 'tested_source_hashes_unchanged': True,
              'parent_backtests': 0, 'refs': refs, 'archive': archive, 'NAS_readback': True,
              'scope': 'Descriptive summary of the accepted fifty native comparisons. Reference cells, roles, controls, scenarios and retries do not create additional candidates or independent evidence.'}
    write_json(target, result)
    store.archive_evidence([reference(target)], ROOT)
    store.resolve(reference(target)['sha256'])
    print({k: result[k] for k in ('N', 'M', 'R', 'native_roles', 'nonBase_participation', 'base', 'metrics', 'return_above_base_by_scenario', 'net_paid_coverage_above_base', 'withdrawal_wealth_above_base', 'candidate_withdrawal_events', 'deployment_allowed_count')}, flush=True)


if __name__ == '__main__':
    main()
