"""Verify original economic contracts for markets without a supported new rate."""

import argparse
from collections import Counter
from pathlib import Path
import sys

import pandas as pd
from pymysql.err import ProgrammingError

from quant_research.adapters.storage import file_hash, read_json
from quant_research.continuity.representative import compare_account_tables
from quant_research.core.evaluation import metrics, session_returns
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.protocol import require

from .historical_cost_baselines import current_plans
from .trend_execution_cost_batch import archive_json, dispatch_batch, registered_archive


LANES = ('adaptive_etf_rotation', 'financial_sector_tactical_allocation', 'equity_market_neutral')
COST_POLICY = 'original_cost_replay_20261204'


def inventory(release, source):
    rows = []
    for lane in LANES:
        for task, trial, installed, plan, run, ref in current_plans(release, source, lane):
            require(plan['runner'] == 'historical' and 'archive_catalog_ref' in plan['execution'],
                    'same_cost_baseline_is_not_an_admitted_historical_plan')
            item = trial.rsplit(':', 1)[-1]
            cohort = plan['execution']['cohort']
            name = 'LC-ORIG-' + item + '-' + cohort.replace('_', '-')
            rows.append({'item': item, 'lane': lane, 'cohort': cohort, 'new_trial': name,
                         'old_release': installed.name, 'old_trial': trial, 'old_run': run, 'central_result_ref': ref,
                         'task_id': task, 'definition_sha256': plan['definition_sha256'],
                         'plan_sha256': canonical_hash(plan), 'logical_accounts': len(plan['accounts'])})
    counts = Counter(row['new_trial'] for row in rows)
    for row in rows:
        if counts[row['new_trial']] > 1:
            row['new_trial'] += '-' + row['plan_sha256'][:12]
        row['idempotency_key'] = 'live-cost-20261204-' + row['new_trial'][3:].lower()
    return rows


def compare_same_cost(before, after):
    old_plan, old, old_files = before
    new_plan, new, new_files = after
    require(old['audit_version'] == new['audit_version'] == 'historical_exact_native_v1'
            and {key: value for key, value in old_plan['execution'].items() if key != 'verified_reuse'}
            == {key: value for key, value in new_plan['execution'].items() if key != 'live_cost_catalog_ref'}
            and all(old_plan[key] == new_plan[key]
                for key in ('task_id', 'lane', 'definition_sha256', 'accounts'))
            and all(old['evaluation'][key] == new['evaluation'][key]
                    for key in ('original_review_sha256', 'comparisons', 'cohorts')),
            'same_cost_books_differ_from_original_contract')
    a = {(row['role'], row['scenario']): row['computation_id'] for row in old['accounts']}
    b = {(row['role'], row['scenario']): row['computation_id'] for row in new['accounts']}
    require(a.keys() == b.keys(), 'same_cost_roles_differ')

    def read(files, account):
        member = f'accounts/{account}/'
        manifest = read_json(files[member + 'manifest.json'])
        tables = {name: pd.read_parquet(files[member + ref['file']]) for name, ref in manifest['tables'].items()}
        return manifest['identity'], tables

    checked = {}
    roles = {}
    for key, old_id in a.items():
        new_id = b[key]
        if (old_id, new_id) not in checked:
            old_identity, old_tables = read(old_files, old_id)
            new_identity, new_tables = read(new_files, new_id)
            proof = compare_account_tables(new_tables, old_tables, account_id=new_id, identity=new_identity,
                                           reference_id=old_id, reference_identity=old_identity)
            equity = new_tables['daily_equity']
            returns = metrics(session_returns(equity, pd.DatetimeIndex(equity.trade_date)))
            checked[old_id, new_id] = {**proof, 'total_return': returns['total_return'],
                                        'max_drawdown': returns['max_drawdown']}
        roles['/'.join(key)] = checked[old_id, new_id]
    return {'schema': 'historical_same_cost_comparison_v1', 'item': old['trial_id'].rsplit(':', 1)[-1],
            'cohort': old_plan['execution']['cohort'], 'lane': old['lane'], 'by_role_scenario': roles,
            'distinct_account_pairs': len(checked),
            'before': {key: old[key] for key in ('run_id', 'trial_id', 'environment', 'artifact_ref', 'build_sha256')},
            'after': {key: new[key] for key in ('run_id', 'trial_id', 'environment', 'artifact_ref', 'build_sha256')}}


def render_same_cost(rows, checked, archive, directory):
    complete = [row for row in rows if checked.get(row['new_trial']) == 'verified']
    if not complete:
        return None
    path = Path('reports/live-execution-cost-20261204/original-cost-control.md')
    lines = ['# AER、FSTA 与 EMN 的原成本复跑', '',
             f'在 `engineering` 已完成 {len(complete)} / {len(rows)} 个原合同作业的验签与账表对账。'
             '各案例使用原市场、原时间、原费率与账户规则重新计算。表中是候选普通情景，费用和资金轨迹均通过旧新账比对。 '
             '[修复规格](../../docs/research-framework/live-execution-cost-remediation-20261204.md)', '',
             '| 策略 | 周期 | 原、新共同净收益 | 原、新共同最大回撤 | 新运行与签名产物 |',
             '| --- | --- | ---: | ---: | --- |']
    for row in sorted(complete, key=lambda r: (r['lane'], r['item'], r['cohort'] != 'continuous', r['cohort'])):
        evidence = directory / (row['new_trial'] + '.json')
        digest = file_hash(evidence)
        archive.resolve_many([digest], expected_sizes={digest: evidence.stat().st_size})
        result = read_json(evidence)
        require(result['schema'] == 'historical_same_cost_comparison_v1' and result['item'] == row['item']
                and result['cohort'] == row['cohort'] and result['before']['run_id'] == row['old_run'],
                'same_cost_report_pair_differs')
        result_row = result['by_role_scenario']['candidate/normal']
        run = result['after']
        lines.append(f"| {row['item']} | {row['cohort']} | {result_row['total_return']:+.4%} | "
                     f"{abs(result_row['max_drawdown']):.4%} | "
                     f"[`{run['run_id']}`](<{evidence.as_posix()}>) · `{run['artifact_ref']['sha256'][:12]}` |")
    raw = ('\n'.join(lines) + '\n').encode('utf8')
    if not path.exists() or path.read_bytes() != raw:
        path.write_bytes(raw)
        return path.resolve()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('freeze', 'submit'))
    parser.add_argument('--release', required=True, type=Path)
    parser.add_argument('--inventory', required=True, type=Path)
    parser.add_argument('--central-inventory', type=Path)
    args = parser.parse_args()
    release = args.release.resolve(strict=True)
    settings, archive = registered_archive(release)
    path = args.inventory.resolve()
    require(path.is_relative_to(archive.archive_root.resolve()), 'same_cost_inventory_outside_engineering')
    if args.action == 'freeze':
        if args.central_inventory is None:
            parser.error('freeze needs the central delivery inventory')
        try:
            with archive.connection() as connection, connection.cursor() as cursor:
                cursor.execute(f'SELECT sha256 FROM {archive.prefix}object LIMIT 0')
        except ProgrammingError as error:
            if error.args[0] != 1146:
                raise
            parser.error('initialize the installed engineering service before freezing its inventory')
        rows = inventory(release, args.central_inventory)
        require(rows and len({row['new_trial'] for row in rows}) == len(rows), 'same_cost_trial_inventory_differs')
        payload = {'schema': 'historical_same_cost_inventory_v1', 'cost_policy': COST_POLICY,
                   'build_sha256': settings['build_sha256'], 'units': rows,
                   'central_inventory_sha256': file_hash(args.central_inventory)}
        print(len(rows), sum(row['logical_accounts'] for row in rows), archive_json(archive, path, payload))
        return 0
    frozen = read_json(path)
    require(frozen['schema'] == 'historical_same_cost_inventory_v1' and frozen['cost_policy'] == COST_POLICY
            and frozen['build_sha256'] == settings['build_sha256'], 'same_cost_submission_scope_differs')
    digest = file_hash(path)
    archive.resolve_many([digest], expected_sizes={digest: path.stat().st_size})
    return dispatch_batch(frozen['units'], release, settings, archive, historical_action='historical-same-cost')


if __name__ == '__main__':
    sys.exit(main())
