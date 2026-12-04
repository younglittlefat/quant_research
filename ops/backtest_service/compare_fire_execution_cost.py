"""Verify and compare the same FIRE reserve cohort at two execution costs."""

import argparse
from pathlib import Path

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.core.evaluation import metrics, paired_metrics, session_returns
from quant_research_backtest_service.historical_fire53 import FIRE_LIVE_DAILY_COST
from quant_research_backtest_service.protocol import require

from .compare_trend_execution_cost import issued_round


def paired_cash_books(old, new):
    old_plan, first, old_files = old
    new_plan, second, new_files = new
    a, b = first['evaluation'], second['evaluation']
    require(new_plan['execution']['cost_policy'] == b['cost_policy'] == FIRE_LIVE_DAILY_COST
            and all(old_plan[key] == new_plan[key] for key in ('accounts', 'definition_sha256', 'task_id', 'lane')),
            'fire_cost_pair_contract_differs')
    exact = new_plan['runner'] == 'fire_historical_cost'
    if exact:
        baseline_fields = {'baseline_run_id': first['run_id'], 'baseline_plan_sha256': first['plan_sha256'],
                           'baseline_artifact_sha256': first['artifact_ref']['sha256']}
        extra_fields = {'cost_policy', 'live_cost_catalog_ref', *baseline_fields}
        require(old_plan['runner'] == 'historical' and first['audit_version'] == 'historical_exact_native_v1'
                and second['audit_version'] == 'historical_fire_live_daily_cost_v1'
                and all(new_plan['execution'][key] == value for key, value in baseline_fields.items())
                and {key: value for key, value in new_plan['execution'].items() if key not in extra_fields}
                == {key: value for key, value in old_plan['execution'].items()
                    if key not in ('verified_reuse', 'live_cost_catalog_ref')}
                and a['cohorts'] == b['cohorts'] and a['comparisons'] == b['original_comparisons'],
                'fire_cost_historical_baseline_differs')
        cohort = next(iter(b['cohorts'].values()))
        item, period = b['item'], b['cohort']
        window = {key: cohort[key] for key in ('start', 'end')}
    else:
        require({k: v for k, v in new_plan['execution'].items() if k != 'cost_policy'} == old_plan['execution']
                and second['audit_version'] == 'fire_cash_start_live_daily_cost_v1'
                and all(a[key] == b[key] for key in ('item', 'cohort', 'source_proof_ref', 'window', 'initial_cash')),
                'fire_cost_cash_start_baseline_differs')
        item, period, window = a['item'], a['cohort'], a['window']
    a_ids = {(row['role'], row['scenario']): row['computation_id'] for row in first['accounts']}
    b_ids = {(row['role'], row['scenario']): row['computation_id'] for row in second['accounts']}
    require(a_ids.keys() == b_ids.keys(), 'fire_cost_pair_account_matrix_differs')
    reports, first_returns, second_returns = {}, {}, {}

    def read(files, account, name):
        return pd.read_parquet(files[f'accounts/{account}/{name}.parquet'])

    def snapshot(equity, orders):
        daily = session_returns(equity, pd.DatetimeIndex(equity.trade_date))
        return daily, {
            **metrics(daily), 'end_nav_cny': float(equity.nav_cny.iloc[-1]),
            'end_wealth_cny': float(equity.total_wealth_cny.iloc[-1]),
            'explicit_fees_cny': float(orders.fee_cny.sum()) if len(orders) else 0.,
            'slippage_cny': float(orders.get('slippage_cny', pd.Series(dtype=float)).sum()),
            'filled_orders': int(orders.fill_quantity.ne(0).sum()),
            'unfilled_quantity': float((orders.requested_quantity - orders.fill_quantity).abs().sum()),
            'paid_withdrawal_cny': float(equity.withdrawal_cny.sum()),
            'unmet_withdrawal_cny': float(equity.unmet_withdrawal_cny.sum()),
        }

    audited = {}
    for role, scenario in sorted(a_ids):
        a_id, b_id = a_ids[role, scenario], b_ids[role, scenario]
        if (a_id, b_id) not in audited:
            for name in ('frozen_targets', 'formation_receipt'):
                pd.testing.assert_frame_equal(read(old_files, a_id, name), read(new_files, b_id, name),
                                              check_exact=True)
            a_eq, b_eq = read(old_files, a_id, 'daily_equity'), read(new_files, b_id, 'daily_equity')
            pd.testing.assert_series_equal(a_eq.trade_date, b_eq.trade_date)
            audited[a_id, b_id] = (snapshot(a_eq, read(old_files, a_id, 'orders')),
                                  snapshot(b_eq, read(new_files, b_id, 'orders')))
        (daily_a, before), (daily_b, after) = audited[a_id, b_id]
        first_returns[role, scenario] = daily_a
        second_returns[role, scenario] = daily_b
        reports[role + '/' + scenario] = {
            'before': before, 'after': after,
            'delta': {key: after[key] - value for key, value in before.items()
                      if value is not None and after[key] is not None},
        }
    for evaluation, returns in (() if exact else ((a, first_returns), (b, second_returns))):
        for key, signed in evaluation['comparisons'].items():
            role, scenario = key.split('/')
            require(paired_metrics(returns['candidate', scenario], returns[role, scenario]) == signed,
                    'fire_cost_signed_metrics_differ')
    return {
        'schema': 'fire_live_daily_cost_comparison_v1', 'item': item, 'cohort': period,
        'window': window, 'cost_policy': b['cost_policy'], 'paired_formations': len(audited),
        'before': {key: first[key] for key in ('run_id', 'trial_id', 'environment', 'artifact_ref', 'build_sha256')},
        'after': {key: second[key] for key in ('run_id', 'trial_id', 'environment', 'artifact_ref', 'build_sha256')},
        'by_role_scenario': reports,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for side in ('before', 'after'):
        parser.add_argument(f'--{side}-release', type=Path, required=True)
        parser.add_argument(f'--{side}-run', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--family', nargs=2, metavar=('BEFORE', 'AFTER'),
                        default=('fire_reserve_reconstruction', 'fire_reserve_reconstruction'))
    args = parser.parse_args()
    result = paired_cash_books(issued_round(args.before_release.resolve(), args.before_run, runner=args.family[0]),
                               issued_round(args.after_release.resolve(), args.after_run, runner=args.family[1]))
    settings = read_json(args.after_release / 'installation.json')
    archive = CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root'])
    require(args.output.resolve().is_relative_to(archive.archive_root.resolve()), 'fire_cost_output_outside_engineering')
    if args.output.exists():
        require(read_json(args.output) == result, 'fire_cost_existing_report_differs')
    else:
        write_json(args.output, result)
    item = archive.stage_object(args.output, file_hash(args.output))
    archive.register_objects([item])
    archive.resolve_many([item['sha256']], expected_sizes={item['sha256']: item['byte_size']})
    print(f"{result['item']} {result['cohort']} {len(result['by_role_scenario'])} accounts {item['sha256']}")


if __name__ == '__main__':
    main()
