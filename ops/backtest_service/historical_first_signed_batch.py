"""Recover exact baseline books for completed central comparisons with approved replay plans."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from time import sleep

import pandas as pd

from quant_research.adapters.storage import file_hash, read_json
from quant_research.core.evaluation import metrics, session_returns
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research_backtest_service.jobs import ACTIVE, MySQLJobs
from quant_research_backtest_service.protocol import PlanRegistry, ServiceError, require

from .collect_live_execution_cost import commit_reports, retry_database
from .compare_fire_execution_cost import paired_cash_books
from .compare_trend_execution_cost import compare_historical, issued_round
from .trend_execution_cost_batch import archive_json, registered_archive


def approved_originals(previous, source, lane):
    current = {(task['task_id'], row['comparison_id']): row
               for task in read_json(source)['tasks'] if task['state'] == 'completed' and task['lane'] == lane
               for row in task['registered_results']}
    registry = PlanRegistry([], plan_dir=previous / 'plans')
    found = []
    for path in sorted((previous / 'plans').glob('*.json')):
        candidate = read_json(path)
        row = current.get((candidate['task_id'], candidate['trial_id']))
        if row is None or candidate['runner'] != 'historical':
            continue
        refs = [entry['result_ref'] for entry in row['public_references'] if entry['result_ref']]
        if any('service-results' in Path(ref['path']).parts for ref in refs):
            continue
        source_sha = candidate['execution']['result_ref']['sha256']
        require(any(ref['sha256'] == source_sha for ref in refs), 'historical_baseline_outside_current_central_results')
        require(registry.get(candidate['trial_id'], candidate['definition_sha256'], 'research') == candidate,
                'historical_baseline_not_approved')
        found.append(candidate)
    return found


def verified_baseline(release, run):
    plan, manifest, files = issued_round(release, run, runner='historical')
    require(manifest['audit_version'] == 'historical_exact_native_v1' and
            {entry['computation_id'] for entry in manifest['accounts']}, 'historical_baseline_not_exact')
    proofs = {files[ref['path']] for item in manifest['accounts'] for ref in item['evidence']
              if Path(ref['path']).name.startswith('verification-')}
    require(proofs and all(read_json(path)['exact_table_comparison']['status'] == 'passed' for path in proofs),
            'historical_baseline_missing_account_parity')
    return plan, manifest, files


def prepare(args, release, settings, archive, output):
    previous, source = (path.resolve(strict=True) for path in (args.prior_release, args.central_inventory))
    require(previous.parent == release.parent and file_hash(source) == args.central_inventory_sha256,
            'historical_baseline_source_scope_differs')
    pilot, witness, _ = verified_baseline(release, args.pilot_run)
    require(pilot['lane'] == args.lane, 'historical_baseline_pilot_lane_differs')
    registry = PlanRegistry([], plan_dir=release / 'plans')
    ready, blocked = [], []
    for plan in approved_originals(previous, source, args.lane):
        execution = plan['execution']
        if pilot['execution']['comparison_id'] == plan['trial_id']:
            registered = pilot
            key = None
        else:
            item = plan['trial_id'].rsplit(':', 1)[-1]
            trial = f"LC-B-{item[:55]}-{execution['cohort']}-{canonical_hash(plan)[:12]}"
            key = trial.lower() + '-exact'
            try:
                registered = registry.get(trial, plan['definition_sha256'], 'research')
            except ServiceError as error:
                if error.status != 404:
                    raise
                outcome = subprocess.run([sys.executable, '-s', '-B', 'ops/backtest_service/admit.py', str(release),
                    'historical-original-cost', '--prior-release', str(previous), '--prior-trial', plan['trial_id'],
                    '--definition-sha256', plan['definition_sha256'], '--trial-id', trial, '--central-inventory', str(source),
                    '--central-inventory-sha256', args.central_inventory_sha256], text=True, capture_output=True)
                if outcome.returncode != 0:
                    blocked.append({'comparison_id': plan['trial_id'], 'cohort': execution['cohort'], 'trial': trial,
                                    'failure': outcome.stderr})
                    print(trial, 'blocked', flush=True)
                    continue
                registered = registry.get(trial, plan['definition_sha256'], 'research')
            additions = {'live_cost_catalog_ref', 'trend_original_engine_ref', 'trend_signal_code_refs'}
            require(registered['runner'] == 'historical' and registered['build_sha256'] == settings['build_sha256']
                    and all(registered[key] == plan[key] for key in ('task_id', 'lane', 'accounts', 'definition_sha256'))
                    and {key: value for key, value in execution.items() if key not in additions | {'verified_reuse'}}
                    == {key: value for key, value in registered['execution'].items() if key not in additions},
                    'historical_baseline_existing_admission_differs')
            print(trial, 'approved', flush=True)
        ready.append({'comparison_id': plan['trial_id'], 'item': plan['trial_id'].rsplit(':', 1)[-1],
                      'cohort': execution['cohort'], 'previous_plan_sha256': canonical_hash(plan),
                      'trial': registered['trial_id'], 'definition_sha256': registered['definition_sha256'],
                      'plan_sha256': canonical_hash(registered), 'accounts': len(registered['accounts']),
                      **({'idempotency_key': key} if key else {'pilot_run': witness['run_id']})})
    require(ready, 'historical_baseline_has_no_runnable_plans')
    payload = {'schema': 'first_signed_historical_baseline_inventory_v1', 'lane': args.lane,
               'baseline_build_sha256': settings['build_sha256'], 'central_inventory_sha256': file_hash(source),
               'plans': ready, 'preflight_blocked': blocked}
    print('historical baseline inventory', len(ready), len(blocked), archive_json(archive, output, payload), flush=True)


def dispatch(release, settings, archive, cohort):
    rows = [row for row in cohort['plans'] if 'idempotency_key' in row]
    jobs = MySQLJobs(archive, settings['environment'])
    previous = jobs.find_submissions('research', [row['idempotency_key'] for row in rows])
    env = {**os.environ, 'QR_BACKTEST_RELEASE_NAME': release.name,
           'QR_BACKTEST_EXPECT_SUBMIT_BUILD': settings['build_sha256']}
    env.pop('QR_BACKTEST_INSTANCE', None)
    for row in rows:
        key = row['idempotency_key']
        job = previous.get(key)
        if job is None:
            raw = subprocess.check_output(['powershell.exe', '-NoProfile', '-File', 'ops/backtest_service/client.ps1',
                'submit', '--trial-id', row['trial'], '--definition-sha256', row['definition_sha256'],
                '--idempotency-key', key], env=env, encoding='utf8')
            job = json.loads(raw)
        else:
            require(job['plan_sha256'] == row['plan_sha256'], 'historical_baseline_existing_job_plan_differs')
        print(row['trial'], job['run_id'], job['state'], flush=True)


def account_summary(manifest, files):
    roles = {f"{row['role']}/{row['scenario']}": row['computation_id'] for row in manifest['accounts']}
    result = {}
    for role, identity in roles.items():
        equity = pd.read_parquet(files[f'accounts/{identity}/daily_equity.parquet'])
        result[role] = metrics(session_returns(equity, pd.DatetimeIndex(equity.trade_date)))
    return result


def signed_control(release, row, job, archive, folder):
    path = folder / (row['trial'] + '-original-parity.json')
    if path.exists():
        digest = file_hash(path)
        try:
            archive.resolve_many([digest], expected_sizes={digest: path.stat().st_size})
        except EvidenceError as error:
            if (error.layer, error.reason) != ('central_storage', 'object is not registered'):
                raise
        else:
            original = read_json(path)
            require(original['run_id'] == job['run_id'] and original['comparison_id'] == row['comparison_id'],
                    'historical_baseline_existing_pair_differs')
            return original
    plan, manifest, files = verified_baseline(release, job['run_id'])
    require(manifest['plan_sha256'] == row['plan_sha256'] and plan['execution']['comparison_id'] == row['comparison_id'],
            'historical_baseline_verified_scope_differs')
    proof = {**{key: manifest[key] for key in ('run_id', 'plan_sha256', 'build_sha256', 'artifact_ref')},
             'comparison_id': row['comparison_id'], 'by_role_scenario': account_summary(manifest, files)}
    archive_json(archive, path, proof)
    print(row['trial'], proof['run_id'], 'verified', flush=True)
    return proof


def prepare_repriced(release, target, rows, status, kind, pilot_run):
    settings, archive = registered_archive(target)
    pilot = None
    if pilot_run is not None:
        runner = 'trend_historical_native_cost' if kind == 'trend' else 'fire_historical_cost'
        plan, manifest, _ = issued_round(target, pilot_run, runner=runner)
        pilot = {'trial': plan['trial_id'], 'pilot_run': manifest['run_id'],
                 'original_run': plan['execution']['baseline_run_id'], 'plan_sha256': manifest['plan_sha256']}
    rows_out = []
    for row in rows:
        original = status[row['comparison_id']]
        if isinstance(original, str):
            continue
        if pilot and pilot['original_run'] == original['run_id']:
            rows_out.append({**{key: value for key, value in row.items() if key != 'idempotency_key'}, **pilot})
            continue
        trial = row['trial'] + '-COST'
        method = ['trend-historical-cost'] if kind == 'trend' else ['fire-cash-start-cost', '--historical-exact-baseline']
        command = [sys.executable, '-s', '-B', 'ops/backtest_service/admit.py', str(target), *method,
                   '--prior-release', str(release), '--prior-run', original['run_id'], '--trial-id', trial]
        done = subprocess.run(command, text=True, capture_output=True)
        if done.returncode != 0:
            status[row['comparison_id']] = '新成本准入受阻'
            print(trial, done.stderr, flush=True)
            continue
        plan = PlanRegistry([], plan_dir=target / 'plans').get(trial, row['definition_sha256'], 'research')
        rows_out.append({**row, 'trial': trial, 'idempotency_key': trial.lower(), 'original_run': original['run_id'],
                         'plan_sha256': canonical_hash(plan)})
    if rows_out:
        cohort = {'plans': rows_out, 'baseline_build_sha256': settings['build_sha256']}
        archive_folder = Path(archive.archive_root)
        archive_json(archive, archive_folder / f'{kind}-original-repricing-inventory.json', cohort)
        bundle = archive_folder / f'{kind}-original-repricing-release.zip'
        if not bundle.exists():
            subprocess.run([sys.executable, '-s', '-B', 'ops/backtest_service/freeze_release.py', str(target),
                            str(bundle)], check=True)
        retry_database(dispatch, target, settings, archive, cohort)
    return rows_out, archive


def render(scope, rows, results, folder, repriced=False):
    slug = {'adaptive_etf_rotation': 'aer', 'trend_following': 'trend', 'bank_fire_cashflow': 'fire',
            'financial_sector_tactical_allocation': 'fsta'}[scope['lane']]
    report = Path('reports/live-execution-cost-20261204') / f'original-baseline-{slug}.md'
    name = '新成本' if repriced else '原成本'
    signed = sum(isinstance(value, dict) for value in results.values())
    out = [f'# {slug.upper()} 的{name}历史结果', '',
           f'已验签对账 {signed} / {len(rows) + len(scope["preflight_blocked"])} 格。'
           f' 准入受阻 {len(scope["preflight_blocked"])} 格。', '',
           '| 策略 | 周期 | 原 → 新净收益 | 原 → 新最大回撤 | 签名和对账 |', '| --- | --- | ---: | ---: | --- |']
    for row in rows:
        proof = results.get(row['comparison_id'])
        if proof is None:
            continue
        if isinstance(proof, str):
            out.append(f"| {row['item']} | {row['cohort']} | {proof} |  |  |")
            continue
        candidate = proof['by_role_scenario']['candidate/normal']
        before, after = (candidate['before'], candidate['after']) if repriced else (candidate, candidate)
        file = folder / (row['trial'] + ('-comparison.json' if repriced else '-original-parity.json'))
        digest = proof['after']['artifact_ref']['sha256'] if repriced else proof['artifact_ref']['sha256']
        out.append(f"| {row['item']} | {row['cohort']} | {before['total_return']:+.4%} → {after['total_return']:+.4%} | "
                   f"{abs(before['max_drawdown']):.4%} → {abs(after['max_drawdown']):.4%} | [{digest[:12]}](<{file.as_posix()}>) |")
    contents = ('\n'.join(out) + '\n').encode('utf8')
    if not report.exists() or report.read_bytes() != contents:
        new_report = not report.exists()
        report.write_bytes(contents)
        if new_report:
            subprocess.run(['git', 'add', '--', str(report)], check=True)
        commit_reports([report.resolve()], Path.cwd().resolve())


def wait_for_results(release, archive, rows, folder, consume, statuses=None):
    jobs = MySQLJobs(archive, 'engineering')
    keys = [row['idempotency_key'] for row in rows if 'idempotency_key' in row]
    results = {} if statuses is None else statuses
    for row in rows:
        if 'pilot_run' in row and 'idempotency_key' not in row:
            job = retry_database(jobs.get, row['pilot_run'])
            results[row['comparison_id']] = retry_database(consume, row, job)
    while any(row['comparison_id'] not in results for row in rows):
        offered = retry_database(jobs.find_submissions, 'research', keys)
        for row in rows:
            comparison = row['comparison_id']
            job = offered.get(row.get('idempotency_key'))
            if comparison in results or job is None or job['state'] in ACTIVE:
                continue
            if job['state'] == 'succeeded':
                try:
                    results[comparison] = retry_database(consume, row, job)
                    continue
                except (ValueError, AssertionError) as exc:
                    print(row['trial'], job['run_id'], 'comparison_failed', str(exc), flush=True)
                    results[comparison] = '签名对账受阻'
            else:
                print(row['trial'], job['run_id'], job['state'], job['failure'], flush=True)
                results[comparison] = job['state']
        print(release.name, len(results), len(rows), flush=True)
        if any(row['comparison_id'] not in results for row in rows):
            sleep(30)
    return results


def follow(release, archive, cohort, folder, target, pilot_run):
    rows = cohort['plans']
    results = wait_for_results(release, archive, rows, folder,
                               lambda row, job: signed_control(release, row, job, archive, folder))
    render(cohort, rows, results, folder)
    if target is None:
        return
    trend = cohort['lane'] == 'trend_following'
    require(trend or cohort['lane'] == 'bank_fire_cashflow', 'historical_original_unapproved_repricing')
    kind = 'trend' if trend else 'fire'
    active, destination = prepare_repriced(release, target, rows, results, kind, pilot_run)
    target_folder = Path(destination.archive_root)

    def compare(row, job):
        first = issued_round(release, row['original_run'], runner='historical')
        runner = 'trend_historical_native_cost' if trend else 'fire_historical_cost'
        second = issued_round(target, job['run_id'], runner=runner)
        result = (compare_historical if trend else paired_cash_books)(first, second)
        archive_json(destination, target_folder / (row['trial'] + '-comparison.json'), result)
        return result

    if active:
        others = {key: value for key, value in results.items() if isinstance(value, str)}
        repriced = wait_for_results(target, destination, active, target_folder, compare, others)
        report_rows = {row['comparison_id']: row for row in rows}
        report_rows.update((row['comparison_id'], row) for row in active)
        render(cohort, list(report_rows.values()), repriced, target_folder, repriced=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'submit', 'run', 'follow'))
    parser.add_argument('--release', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--prior-release', type=Path)
    parser.add_argument('--central-inventory', type=Path)
    parser.add_argument('--central-inventory-sha256')
    parser.add_argument('--lane')
    parser.add_argument('--pilot-run')
    parser.add_argument('--repriced-release', type=Path)
    parser.add_argument('--repriced-pilot-run')
    args = parser.parse_args()
    release, output = args.release.resolve(strict=True), args.inventory.resolve()
    settings, archive = registered_archive(release)
    require(output.is_relative_to(archive.archive_root.resolve()), 'historical_baseline_inventory_outside_engineering')
    if args.action == 'follow':
        for _ in range(120):
            if output.is_file():
                break
            sleep(30)
        require(output.is_file(), 'historical_baseline_preparation_has_not_produced_an_inventory')
    if args.action in ('prepare', 'run'):
        if not all((args.prior_release, args.central_inventory, args.central_inventory_sha256, args.lane, args.pilot_run)):
            parser.error('prepare requires the original installation, current central inventory, lane and an exact pilot')
        if not output.exists():
            prepare(args, release, settings, archive, output)
        if args.action == 'prepare':
            return
        package = output.with_suffix('.zip')
        if not package.exists():
            subprocess.run([sys.executable, '-s', '-B', 'ops/backtest_service/freeze_release.py',
                            str(release), str(package)], check=True)
        retry_database(archive.resolve_many, [file_hash(package)], expected_sizes={file_hash(package): package.stat().st_size})
    digest = file_hash(output)
    archive.resolve_many([digest], expected_sizes={digest: output.stat().st_size})
    cohort = read_json(output)
    require(cohort['baseline_build_sha256'] == settings['build_sha256'], 'historical_baseline_inventory_build_differs')
    if args.action == 'run':
        require(cohort['lane'] == args.lane and cohort['central_inventory_sha256'] == args.central_inventory_sha256,
                'historical_baseline_inventory_source_differs')
    if args.action == 'follow':
        target = args.repriced_release.resolve(strict=True) if args.repriced_release else None
        follow(release, archive, cohort, output.parent, target, args.repriced_pilot_run)
    else:
        retry_database(dispatch, release, settings, archive, cohort)


if __name__ == '__main__':
    main()
