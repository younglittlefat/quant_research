"""Recalculate FIRE household activity or AER instrument P&L from a signed order run."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

from quant_research.core.aer_evaluation import financial_review
from quant_research.core.fire_evaluation import household_cash
from quant_research_backtest_service.historical_fire53 import account_activity
from quant_research_backtest_service.protocol import parse_json, require

from .compare_signed_books import read_table
from .compare_trend_execution_cost import issued_round


def signed_books(plan, manifest, files):
    """Yield each role's own data and capital after matching its frozen input."""
    bindings = {tuple(row[k] for k in ('cohort', 'role', 'scenario')): row for row in plan['execution']['accounts']}
    for row in manifest['accounts']:
        key = tuple(row[k] for k in ('cohort', 'role', 'scenario'))
        ref = bindings[key]['input_ref']
        raw = files['inputs/' + ref['sha256'] + '.json'].read_bytes()
        require(len(raw) == ref['bytes'] and sha256(raw).hexdigest() == ref['sha256'], 'order_review_input_differs')
        initial_cash = parse_json(raw)['account']['initial_cash']
        prefix = row['computation_id'] + '/'
        tables = {Path(member['path']).stem: read_table(files, member) for member in row['evidence']
                  if member['path'].startswith(prefix) and member['path'].endswith('.parquet')}
        yield key, initial_cash, tables


def check_activity(original, signed):
    """The original summary is a subset of the signed Rust summary."""
    for key, value in original.items():
        other = signed[key]
        if isinstance(value, dict):
            require(set(value) == set(other), 'fire_order_activity_keys_differ')
            check_activity(value, other)
        elif type(value) is float:
            require(type(other) in (int, float) and abs(value - other) < 1e-7, 'fire_order_activity_value_differs')
        else:
            require(value == other, 'fire_order_activity_value_differs')


def review(release, run_id, trial_id, definition_sha256):
    plan, manifest, files = issued_round(release, run_id, runner='historical')
    require((plan['trial_id'], plan['definition_sha256']) == (trial_id, definition_sha256),
            'order_review_trial_or_definition_differs')
    contract = plan['execution'].get('formation_contract')
    require(contract in ('aer_reconstruction', 'fire_historical_cost'), 'order_cashflow_review_contract_unsupported')
    cohorts = defaultdict(dict)
    capital = {}
    for (cohort, role, scenario), initial, tables in signed_books(plan, manifest, files):
        if contract == 'fire_historical_cost':
            activity = account_activity(tables, initial_cash=initial)
            check_activity(activity, manifest['evaluation']['activity']['/'.join((role, cohort, scenario))])
            cohorts[cohort][role + ':' + scenario] = {
                'activity': activity, 'cash_bridge': household_cash(tables, initial)}
        else:
            name = 'information' if role == 'candidate' else role
            require(initial == capital.setdefault(cohort, initial) and name + ':' + scenario not in cohorts[cohort],
                    'aer_order_review_account_contract_differs')
            cohorts[cohort][name + ':' + scenario] = tables
    if contract == 'aer_reconstruction':
        cohorts = {cohort: financial_review(tables, control=None, initial_cash=capital[cohort],
                                            scenarios=('normal', 'cost', 'delay')) for cohort, tables in cohorts.items()}
    return {**{k: manifest[k] for k in ('run_id', 'environment', 'build_sha256', 'trial_id', 'definition_sha256',
                                         'artifact_ref')}, 'accounts': len(manifest['accounts']), 'cohorts': dict(cohorts)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release', type=Path)
    parser.add_argument('run_id')
    parser.add_argument('trial_id')
    parser.add_argument('definition_sha256')
    args = parser.parse_args()
    print(json.dumps(review(**vars(args)), allow_nan=False))


if __name__ == '__main__':
    main()
