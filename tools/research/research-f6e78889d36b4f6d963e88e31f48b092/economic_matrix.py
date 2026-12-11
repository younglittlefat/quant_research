"""Compact native-account matrix with separate target, filled-event and account-identity counts."""
from pathlib import Path
import json

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session

root = Path.cwd().resolve()
run = 'research-f6e78889d36b4f6d963e88e31f48b092'
art = root / 'artifacts/research-sessions' / run
report = root / 'reports' / run
designs = read_json(art / 'active-designs.json')['definitions']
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
receipt = {
    'run_id': run, 'formal_comparisons': len(rows), 'formal_role_paths': len(account_paths),
    'formal_unique_account_ids': len(unique_ids),
    'formal_new_role_paths': sum(not x['reused'] for x in account_paths),
    'formal_reused_role_paths': sum(x['reused'] for x in account_paths),
    'representative_paths': 1, 'representative_unique_account_ids': 1,
    'representative_reused': bool(rep['reused']), 'representative_account_id': rep['account_id'],
    'all_unique_account_ids': len(unique_ids | {rep['account_id']}),
    'rows': rows,
    'account_paths': account_paths,
    'scope': 'Native receipts as executed; role paths, canonical IDs and reused flags are separate units. Representative is outside five formal comparisons.'
}
write_json(report / 'receipts/economic-matrix.json', receipt)
print(json.dumps({k: receipt[k] for k in ('formal_comparisons', 'formal_role_paths',
                  'formal_unique_account_ids', 'formal_new_role_paths',
                  'formal_reused_role_paths', 'all_unique_account_ids')}, ensure_ascii=False))