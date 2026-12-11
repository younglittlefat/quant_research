"""Compact native-account matrix with separate target, filled-event and account-identity counts."""
from pathlib import Path
import json

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session

root = Path.cwd().resolve()
run = 'research-d3d9395c5cd140eb8cfba68941b49a0e'
art = root / 'artifacts/research-sessions' / run
report = root / 'reports' / run
original = read_json(art / 'active-designs.json')['definitions']
designs = [original[0], original[1], original[2],
           {**original[3], 'item_id': 'AER243-04-R1',
            'trial_id': read_json(art / 'candidates/AER243-04-R1/evaluation-receipt.json')['trial_id']},
           original[4],
           {**read_json(art / 'frozen-design-07.json')['definition'],
            'trial_id': read_json(art / 'frozen-design-07.json')['trial_id']}]
rows = []
account_paths = []
unique_ids = set()
for d in designs:
    folder = art / 'candidates' / d['item_id']
    out = folder / 'evaluation'
    result = read_json(out / 'result.json')
    review = read_json(out / 'development-review.json')
    accounts = read_json(out / 'accounts.json')
    audit = read_json(report / 'candidates' / d['item_id'] / 'mechanism-audit.json')
    assert result['descriptive_comparison_complete'] and len(accounts) == 9
    assert (report / 'candidates' / d['item_id'] / 'economic-review.json').exists()
    scenarios = {}
    for scenario in ('normal', 'cost', 'delay'):
        scenarios[scenario] = {
            role: {
                'annual_return': review['roles'][role + ':' + scenario]['metrics']['annual_return'],
                'annual_volatility': review['roles'][role + ':' + scenario]['metrics']['annual_volatility'],
                'max_drawdown': review['roles'][role + ':' + scenario]['metrics']['max_drawdown'],
                'mean_cash_weight': review['roles'][role + ':' + scenario]['mean_cash_weight'],
                'fees_cny': review['roles'][role + ':' + scenario]['fees_cny'],
                'filled_orders': review['roles'][role + ':' + scenario]['filled_orders'],
            }
            for role in ('information', 'matched', 'deployed')
        }
        for other in ('matched', 'deployed'):
            scenarios[scenario]['gap_to_' + other] = review['comparisons'][other + ':' + scenario]['annual_return_gap']
    for role, row in accounts.items():
        unique_ids.add(row['account_id'])
        account_paths.append({'item_id': d['item_id'], 'role': role,
                              'account_id': row['account_id'],
                              'reused': bool(row['reused']), 'cache_origin': row['cache_origin']})
    rows.append({
        'item_id': d['item_id'], 'kind': d['kind'], 'allocation': d['allocation'],
        'trial_id': d['trial_id'], 'status': result['status'],
        'target_events': {other: result['target_activity'][other]['interventions']
                          for other in ('matched', 'deployed')},
        'native_gates': {
            key: {
                'target_events': gate['evidence']['interventions'],
                'effective_filled_events': gate['evidence']['effective_interventions'],
                'active_return_days': gate['evidence']['active_days'],
                'power_for_1pp': gate['evidence']['power_planning']['power_for_1pp'],
                'passed': gate['passed'],
            }
            for key, gate in result['gates'].items()
        },
        'scenarios': scenarios,
        'required_native': {key: value['required'] for key, value in audit['native_scenarios'].items()},
        'references': {
            'review': session.reference(report / 'candidates' / d['item_id'] / 'review.md'),
            'result': session.reference(out / 'result.json'),
            'account_bundle': read_json(folder / 'evaluation-receipt.json')['bundle'],
        },
    })
representative = read_json(art / 'representative/delivery/representative.json')
assert len(representative['account_refs']) == 1
rep = representative['account_refs'][0]
partial = read_json(report / 'candidates/AER243-04/partial-native-summary.json')
partial_ids = {row['account_id'] for row in partial['rows']}
assert len(partial['rows']) == 7 and len(partial_ids) == 7
receipt = {
    'run_id': run, 'formal_comparisons': len(rows), 'formal_role_paths': len(account_paths),
    'formal_unique_account_ids': len(unique_ids),
    'formal_new_role_paths': sum(not x['reused'] for x in account_paths),
    'formal_reused_role_paths': sum(x['reused'] for x in account_paths),
    'representative_paths': 1, 'representative_unique_account_ids': 1,
    'original_04_partial_attempt': {
        'native_paths': partial['partial_native_paths'],
        'account_ids': sorted(partial_ids),
        'new_reused_unclassified': True,
        'failure_role': read_json(report / 'candidates/AER243-04/partial-native-summary.json')['failure_role'],
        'summary_ref': session.reference(report / 'candidates/AER243-04/partial-native-summary.json'),
        'fill_errata_ref': session.reference(report / 'candidates/AER243-04/partial-fill-errata.json')},
    'prescreen_06': read_json(art / 'candidates/AER243-06/prescreen-failure.json'),
    'representative_reused': bool(rep['reused']), 'representative_account_id': rep['account_id'],
    'all_unique_account_ids': len(unique_ids | {rep['account_id']}),
    'all_formal_and_partial_unique_account_ids': len(unique_ids | partial_ids),
    'all_formal_partial_and_representative_unique_account_ids': len(unique_ids | partial_ids | {rep['account_id']}),
    'rows': rows,
    'account_paths': account_paths,
    'scope': 'Native receipts as executed; role paths, canonical IDs and reused flags are separate units. Scope of all_unique_account_ids is six complete formal bundles plus the separate representative only. Original 04 seven-path partial is outside formal counts and is tracked in all_formal_and_partial_unique_account_ids; reused flags for partial are not inferred. 06 prescreen had zero accounts.'
}
write_json(report / 'receipts/economic-matrix.json', receipt)
print(json.dumps({k: receipt[k] for k in ('formal_comparisons', 'formal_role_paths',
                  'formal_unique_account_ids', 'formal_new_role_paths',
                  'formal_reused_role_paths', 'all_unique_account_ids')}, ensure_ascii=False))