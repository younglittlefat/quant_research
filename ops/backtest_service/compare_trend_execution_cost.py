"""Compare two issued trend rounds after verifying their full signed accounts."""

import argparse
from pathlib import Path

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.core.evaluation import metrics, paired_metrics, session_returns
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.jobs import MySQLJobs
from quant_research_backtest_service.protocol import parse_json, require, verify_attestation, receipt_authority
from quant_research_backtest_service.trend_round import LIVE_DAILY_COST, LIVE_DAILY_SLIPPAGE

from .verify import approved_release


def issued_round(release, run_id, *, runner='trend_round'):
    settings = read_json(release / 'installation.json')
    store = CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root'])
    job = MySQLJobs(store, settings['environment']).get(run_id)
    require(job and job['state'] == 'succeeded' and job['attestation'], 'trend_cost_run_not_signed')
    envelope = job['attestation']
    claims = envelope['manifest']
    approved, plan = approved_release(release, claims['build_sha256'], claims['plan_sha256'],
                                      claims['trial_id'], claims['definition_sha256'], claimed_key=claims.get('key_id'))
    require(plan['runner'] == runner and approved == settings and job['run_id'] == run_id
            and all(job[key] == claims[key] for key in ('trial_id', 'definition_sha256', 'plan_sha256')),
            'trend_cost_wrong_signed_run')
    paths = {}

    def resolve(sizes):
        paths.update(store.resolve_many(sizes, expected_sizes=sizes, io_workers=4))
        return paths

    ref = claims['artifact_ref']
    bundle = resolve({ref['sha256']: ref['bytes']})[ref['sha256']].read_bytes()
    manifest = verify_attestation(
        envelope, receipt_authority(settings, store, job=job), environment=settings['environment'],
        trial_id=plan['trial_id'], task_id=plan['task_id'], lane=plan['lane'],
        definition_sha256=plan['definition_sha256'], plan_revision=plan['plan_revision'],
        expected_accounts=plan['accounts'], resolve_many=store.resolve_many, build_sha256=settings['build_sha256'],
        run_id=run_id, plan_sha256=canonical_hash(plan), resolve_expected=resolve, verified_bundle_bytes=bundle,
    )
    files = parse_json(bundle)['files']
    return plan, manifest, {name: paths[ref['sha256']] for name, ref in files.items()}


def account_rows(manifest, files, expected_slippage, minimum=None, *, historical=False, check_pairs=True):
    accounts, returns = {}, {}
    for row in manifest['accounts']:
        role, scenario = row['role'], row['scenario']
        root = f"accounts/{row['computation_id']}"
        contract, fills, cash, equity = (
            pd.read_parquet(files[f'{root}/{name}.parquet'])
            for name in ('execution_contract', 'fills', 'daily_account', 'daily_equity')
        )
        rates = contract.get('slippage_bps')
        require(len(contract) == 1 and ((rates is None) if expected_slippage is None else
                (rates is not None and rates.iloc[0] == expected_slippage[scenario])),
                'trend_cost_unexpected_slippage')
        require(('minimum_rebalance_notional' in contract) == (minimum is not None)
                and (minimum is None or contract.minimum_rebalance_notional.iloc[0] == minimum),
                'trend_cost_unexpected_order_floor')
        daily = session_returns(equity, pd.DatetimeIndex(equity.trade_date))
        returns[role, scenario] = daily
        accounts[f'{role}/{scenario}'] = {
            **metrics(daily), 'last_nav_cny': float(cash.reported_nav.iloc[-1]),
            'commission_cny': float(fills.cost.sum()),
            'slippage_cny': float(fills.slippage_cost.sum()),
            'orders': len(fills),
            'filled_orders': int(fills.fill_quantity.ne(0).sum()),
            'unfilled_quantity': int(fills.cancelled_quantity.abs().sum()),
        }
    if not check_pairs:
        return accounts
    comparisons = manifest['evaluation']['comparisons']
    if historical:
        for (role, scenario), daily in returns.items():
            if role != 'candidate':
                name = role + ('' if scenario == 'normal' else '_' + scenario)
                require(paired_metrics(returns['candidate', scenario], daily) == comparisons[name],
                        'trend_cost_signed_historical_metrics_differ')
    else:
        for item, block in comparisons.items():
            role = manifest['evaluation']['candidates'][item]
            for key, signed in block.items():
                peer, scenario = key.split('/')
                require(paired_metrics(returns[role, scenario], returns[peer, scenario]) == signed,
                        'trend_cost_signed_metrics_differ')
    return accounts


def compare(before, after):
    old_plan, old, old_files = before
    new_plan, new, new_files = after
    old_execution, new_execution = old_plan['execution'], new_plan['execution']
    minimum = new_execution.get('minimum_rebalance_notional')
    overrides = {'reference_run', 'reference_plan_ref', 'cost_policy', 'minimum_rebalance_notional'}
    require({k: v for k, v in old_execution.items() if k not in overrides}
            == {k: v for k, v in new_execution.items() if k not in overrides}
            and 'minimum_rebalance_notional' not in old_execution
            and old_execution.get('cost_policy') == (LIVE_DAILY_COST if minimum is not None else None)
            and new_execution.get('cost_policy') == LIVE_DAILY_COST
            and new['evaluation'].get('minimum_rebalance_notional') == minimum
            and new['audit_version'] == 'trend_round_live_daily_cost_v1'
            and new['evaluation']['scenario_slippage_bps'] == LIVE_DAILY_SLIPPAGE
            and all(old_plan[k] == new_plan[k] for k in ('task_id', 'lane', 'definition_sha256', 'accounts'))
            and all(old['evaluation'][k] == new['evaluation'][k]
                    for k in ('period', 'candidates', 'controls', 'trend_attribution_registry_ref')),
            'trend_cost_unmatched_pair')
    formations = {name for name in old_files if name.startswith('formations/')}
    require(formations and formations == {name for name in new_files if name.startswith('formations/')},
            'trend_cost_unmatched_formation_files')
    for name in sorted(formations):
        if old_files[name].name != new_files[name].name:
            pd.testing.assert_frame_equal(pd.read_parquet(old_files[name]), pd.read_parquet(new_files[name]),
                                          check_exact=True)
    old_rows = account_rows(old, old_files, LIVE_DAILY_SLIPPAGE if minimum is not None else None)
    new_rows = account_rows(new, new_files, LIVE_DAILY_SLIPPAGE, minimum)
    require(old_rows.keys() == new_rows.keys(), 'trend_cost_unmatched_account_roles')
    return {
        'schema': 'trend_live_daily_cost_comparison_v1', 'task_id': old['task_id'],
        'cohort': old['evaluation']['cohort'], 'period': old['evaluation']['period'],
        'definition_sha256': old['definition_sha256'], 'cost_policy': new_execution['cost_policy'],
        **({'minimum_rebalance_notional': minimum} if minimum is not None else {}),
        'before': {key: old[key] for key in ('run_id', 'trial_id', 'environment', 'artifact_ref', 'build_sha256')},
        'after': {key: new[key] for key in ('run_id', 'trial_id', 'environment', 'artifact_ref', 'build_sha256')},
        'formation_tables_verified': len(formations), 'candidate_roles': old['evaluation']['candidates'],
        'controls': old['evaluation']['controls'],
        'paired_metrics': {'before': old['evaluation']['comparisons'], 'after': new['evaluation']['comparisons']},
        'by_role_scenario': {
            name: {'before': first, 'after': new_rows[name],
                   'delta': {key: new_rows[name][key] - value
                             for key, value in first.items() if value is not None and new_rows[name][key] is not None}}
            for name, first in old_rows.items()
        },
    }


def compare_historical(before, after):
    old_plan, old, old_files = before
    new_plan, new, new_files = after
    old_execution, new_execution = old_plan['execution'], new_plan['execution']
    anchors = {'baseline_run_id': old['run_id'], 'baseline_plan_sha256': old['plan_sha256'],
               'baseline_artifact_sha256': old['artifact_ref']['sha256'], 'cost_policy': LIVE_DAILY_COST}
    native = new_plan['runner'] == 'trend_historical_native_cost'
    version = 'historical_trend_native_live_daily_cost_v1' if native else 'historical_trend_live_daily_cost_v1'
    previous = {key: value for key, value in old_execution.items() if key != 'verified_reuse'}
    current = {key: value for key, value in new_execution.items() if key not in anchors}
    controlled = native and 'trend_original_engine_ref' in current
    if controlled:
        original_code = previous.pop('trend_signal_code_refs')
        restored_code = current.pop('trend_signal_code_refs')
        require(all(name in restored_code and restored_code[name]['sha256'] == ref['sha256']
                    for name, ref in original_code.items()), 'trend_cost_original_signal_code_differs')
        engine = current.pop('trend_original_engine_ref')
        previous_engine = previous.pop('trend_original_engine_ref', engine)
        require(previous_engine['sha256'] == engine['sha256'], 'trend_cost_original_engine_differs')
        audits = {new_files[ref['path']] for account in new['accounts'] for ref in account['evidence']
                  if Path(ref['path']).name.startswith('verification-')}
        require(len(audits) == len({account['computation_id'] for account in new['accounts']})
                and all(read_json(path)['exact_original_cost_control']['status'] == 'passed' for path in audits),
                'trend_cost_controlled_engine_baseline_not_exact')
    if native:
        current.pop('live_cost_catalog_ref', None)
        previous.pop('live_cost_catalog_ref', None)
    require(old['audit_version'] == 'historical_exact_native_v1'
            and new['audit_version'] == version
            and all(new_execution[key] == value for key, value in anchors.items())
            and previous == current
            and all(old_plan[key] == new_plan[key] for key in ('task_id', 'lane', 'definition_sha256', 'accounts'))
            and old['evaluation']['cohorts'] == new['evaluation']['cohorts'],
            'trend_cost_historical_bundle_differs')
    if native:
        require(old['evaluation']['comparisons'] == new['evaluation']['original_comparisons'],
                'trend_cost_recomputed_native_baseline_differs')
    else:
        require(old['evaluation']['formations'] == new['evaluation']['formations'],
                'trend_cost_historical_formation_files_differ')
    old_rows = account_rows(old, old_files, None, historical=True, check_pairs=not native)
    new_rows = account_rows(new, new_files, LIVE_DAILY_SLIPPAGE, historical=True, check_pairs=not native)
    require(old_rows.keys() == new_rows.keys(), 'trend_cost_unmatched_historical_roles')
    period = next(iter(old['evaluation']['cohorts'].values()))
    return {
        'schema': 'trend_historical_cost_comparison_v1', 'item': old_execution['comparison_id'].rsplit(':', 1)[-1],
        'cohort': old_execution['cohort'], 'period': period,
        'before': {key: old[key] for key in ('run_id', 'trial_id', 'environment', 'artifact_ref', 'build_sha256')},
        'after': {key: new[key] for key in ('run_id', 'trial_id', 'environment', 'artifact_ref', 'build_sha256')},
        'cost_policy': LIVE_DAILY_COST,
        'by_role_scenario': {key: {'before': old_rows[key], 'after': new_rows[key]} for key in old_rows},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before-release', type=Path, required=True)
    parser.add_argument('--before-run', required=True)
    parser.add_argument('--after-release', type=Path, required=True)
    parser.add_argument('--after-run', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--historical', action='store_true')
    parser.add_argument('--historical-native', action='store_true')
    args = parser.parse_args()
    if args.historical_native:
        before_family, after_family = 'historical', 'trend_historical_native_cost'
    elif args.historical:
        before_family, after_family = 't43_reconstruction', 'trend_historical_cost'
    else:
        before_family = after_family = 'trend_round'
    comparison = compare_historical if args.historical or args.historical_native else compare
    result = comparison(issued_round(args.before_release.resolve(), args.before_run, runner=before_family),
                        issued_round(args.after_release.resolve(), args.after_run, runner=after_family))
    if args.output.exists():
        require(read_json(args.output) == result, 'trend_cost_comparison_already_differs')
    else:
        write_json(args.output, result)
    release = read_json(args.after_release / 'installation.json')
    store = CentralStore(prefix=release['store_prefix'], archive_root=release['archive_root'])
    evidence = store.stage_object(args.output, file_hash(args.output))
    store.register_objects([evidence])
    store.resolve_many([evidence['sha256']], expected_sizes={evidence['sha256']: evidence['byte_size']})
    print(f"{len(result['by_role_scenario'])} paired accounts, {args.output}, {evidence['sha256']}")


if __name__ == '__main__':
    main()
