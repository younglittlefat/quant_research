"""Reprice the issued FIRE reserve cash-start cohort plans."""

import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import subprocess
import sys

from quant_research.adapters.storage import file_hash, read_json
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.historical_fire53 import FIRE_LIVE_DAILY_COST, SCHEMA as FIRE53_SCHEMA
from quant_research_backtest_service.historical_fire_reserve import FRESH_SCHEMA
from quant_research_backtest_service.jobs import FAILED, MySQLJobs
from quant_research_backtest_service.protocol import PlanRegistry, ServiceError, require

from .compare_fire_execution_cost import paired_cash_books
from .compare_trend_execution_cost import issued_round
from .trend_execution_cost_batch import archive_json, matching_runs, registered_archive, verified_comparison_digest


FAMILY = 'fire_reserve_reconstruction'
FIRE53 = 'fire53_reconstruction'
HISTORY = 'fire_historical_cost'
FAMILIES = {
    FAMILY: (FRESH_SCHEMA, 'research-fire-reserves-salvage-20261129', 'salvage-reserves-fire-20261129'),
    FIRE53: (FIRE53_SCHEMA, 'research-fire53-salvage-20261129', 'salvage-fire53-20261129'),
}


def inventory(old_release, family=FAMILY):
    schema, task, _ = FAMILIES[family]
    settings, archive = registered_archive(old_release)
    succeeded = matching_runs(archive, settings)
    candidates = defaultdict(dict)
    for installation in sorted(old_release.parent.glob('*/installation.json')):
        metadata = read_json(installation)
        if any(metadata[key] != settings[key] for key in ('store_prefix', 'archive_root', 'key_id')):
            continue
        for path in (installation.parent / 'plans').glob('*.json'):
            plan = read_json(path)
            if (plan['build_sha256'] != metadata['build_sha256'] or plan['runner'] != family
                    or plan['execution'].get('schema') != schema):
                continue
            for run in succeeded.get(canonical_hash(plan), []):
                candidates[plan['trial_id'], plan['definition_sha256']][run] = (installation.parent, plan)
    for (trial, digest), choices in sorted(candidates.items()):
        current = {run: value for run, value in choices.items() if value[0] == old_release}
        baseline = current or choices
        require(len(baseline) == 1, 'fire_cost_unclear_active_baseline')
        run, (release, plan) = next(iter(baseline.items()))
        parts = trial.split(':')
        require(parts[0] == task and len(parts) in (3, 4),
                'fire_cost_unknown_trial_schema')
        yield {
            'old_release': release.name, 'old_run': run, 'old_trial': trial, 'definition_sha256': digest,
            'new_trial': 'LC-' + '-'.join(parts[1:]).replace('_', '-'),
            'idempotency_key': 'live-cost-20261204-' + '-'.join(parts[1:]).lower().replace('cash_start_', ''),
            'logical_accounts': len(plan['accounts']),
        }


def inventory_historical(release, central_inventory):
    """Select the current signed FIRE historical books from frozen central deliveries."""
    builds = defaultdict(list)
    for path in sorted(release.parent.glob('*/installation.json')):
        settings = read_json(path)
        if settings['environment'] == 'engineering':
            builds[settings['build_sha256']].append(path.parent)
    delivered = {}
    for task in read_json(central_inventory)['tasks']:
        if task['lane'] != 'bank_fire_cashflow':
            continue
        for row in task['registered_results']:
            for publication in row['public_references']:
                ref = publication['result_ref']
                path = Path(ref['path']) if ref else None
                if path and 'service-results' in path.parts:
                    delivered.setdefault((task['task_id'], row['comparison_id']), {})[ref['sha256']] = (path, ref)
    effective = []
    for (task, comparison), refs in sorted(delivered.items()):
        candidates = {}
        for digest, (path, ref) in refs.items():
            require(file_hash(path) == digest and path.stat().st_size == ref['bytes'],
                    'fire_history_central_result_bytes_differs')
            result = read_json(path)
            if not result.get('service_supersession'):
                continue
            require(result['delivery_comparison_id'] == comparison and result['lane'] == 'bank_fire_cashflow',
                    'fire_history_central_comparison_differs')
            candidates[result['service_run_id']] = result, ref
        if not candidates:
            continue
        require(len(candidates) == 1, 'fire_history_central_result_ambiguous')
        run, (result, ref) = next(iter(candidates.items()))
        approval = result['service_supersession']['approval']
        for installation in builds[result['build_sha256']]:
            try:
                plan = PlanRegistry([], plan_dir=installation / 'plans').get(
                    comparison, approval['definition_sha256'], 'research')
            except ServiceError as exc:
                if exc.status != 404:
                    raise
                continue
            if canonical_hash(plan) == approval['plan_sha256']:
                break
        else:
            raise ValueError('fire_history_approved_plan_unavailable: ' + comparison)
        if plan['runner'] != 'historical':
            continue
        require(plan['task_id'] == task and result['cohort'] == plan['execution']['cohort'],
                'fire_history_approved_cohort_differs')
        effective.append((task, comparison, installation, plan, run, ref))
    names = [f"LC-{trial.rsplit(':', 1)[-1]}-{plan['execution']['cohort'].replace('_', '-')}"
             for _, trial, _, plan, _, _ in effective]
    duplicates = {name for name, count in Counter(names).items() if count > 1}
    for name, (task, trial, install, plan, run, ref) in zip(names, effective):
        if name in duplicates:
            name += '-' + plan['plan_revision'][:12]
        yield {
            'old_release': install.name, 'old_run': run, 'old_trial': trial,
            'definition_sha256': plan['definition_sha256'], 'new_trial': name,
            'idempotency_key': 'live-cost-20261204-' + name[3:].lower().replace('-cash-start-', '-historical-'),
            'logical_accounts': len(plan['accounts']), 'task_id': task, 'central_result_ref': ref,
        }


def recovery_inventory(prior_release, prior_inventory):
    """Carry only diagnosed historical failures to the corrected build."""
    settings, archive = registered_archive(prior_release)
    frozen = read_json(prior_inventory)
    digest = file_hash(prior_inventory)
    require(frozen['runner'] == HISTORY and frozen['build_sha256'] == settings['build_sha256'],
            'fire_history_recovery_prior_inventory_differs')
    archive.resolve_many([digest], expected_sizes={digest: prior_inventory.stat().st_size})
    jobs = MySQLJobs(archive, settings['environment']).find_submissions(
        'research', [row['idempotency_key'] for row in frozen['units']])
    for row in frozen['units']:
        previous = jobs.get(row['idempotency_key'])
        if previous is None or previous['state'] not in FAILED:
            continue
        require(previous['trial_id'] == row['new_trial'] and previous['definition_sha256'] == row['definition_sha256'],
                'fire_history_recovery_run_differs')
        root = Path(settings['work_root']) / settings['environment'] / previous['run_id']
        expected_log = 'verify' if previous['state'] == 'verification_failed' else 'replay'
        logs = [path for path in root.glob(f'*/fire-history-cost-{expected_log}.log') if path.stat().st_size > 0]
        if len(logs) != 1:
            continue
        tail = logs[0].read_text(encoding='utf-8', errors='replace').splitlines()[-1]
        refresh = 'historical object is absent from the admitted read-only catalog' in tail
        corrected = ('Independent FIRE68 formations do not bind the original historical replay' in tail
                     or 'historical FSTA recovery independently read persisted audit differs' in tail)
        if refresh or corrected:
            yield {**row, 'prior_cost_run': previous['run_id'], 'prior_failure': tail,
                   'prior_failure_log_sha256': file_hash(logs[0]), 'refresh_original_catalog': refresh}


def render_report(rows, jobs, archive, directory, family=FAMILY, *, readme=None, historical=False):
    complete = []
    for row in rows:
        evidence = directory / f"{row['new_trial']}.json"
        job = jobs.get(row['idempotency_key'])
        if not job or job['state'] != 'succeeded' or not evidence.is_file():
            continue
        digest = file_hash(evidence)
        archive.resolve_many([digest], expected_sizes={digest: evidence.stat().st_size})
        report = read_json(evidence)
        require(report['schema'] == 'fire_live_daily_cost_comparison_v1'
                and report['before']['run_id'] == row['old_run'] and report['after']['run_id'] == job['run_id']
                and len(report['by_role_scenario']) == row['logical_accounts'], 'fire_cost_report_pair_differs')
        complete.append((report, evidence, digest))
    if not complete:
        return
    title = '## 历史账户执行成本复测' if historical else '## 实盘执行成本复测'
    text = [
        title, '',
        f'已验签并完成前后对账 {len(complete)} / {len(rows)} 个独立服务计划。'
        '各行累计净收益和最大回撤取普通无提款情景，提款金额取对应普通提款情景。'
        '佣金下限与法定费用按冻结口径处理。各对照、压力与延迟的结果见每行的账表对照。'
        ' [修复规格](../../docs/research-framework/live-execution-cost-remediation-20261204.md)', '',
        '| 策略 | 周期 | 累计净收益 原 → 新 | 最大回撤 原 → 新 | 显性费用 原 → 新（元） | 新滑点（元） | 已付提款 原 → 新（元） | 对账 |',
        '| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |',
    ]
    for report, evidence, digest in complete:
        return_rows = report['by_role_scenario']
        a, b = (return_rows['candidate/normal'][key] for key in ('before', 'after'))
        withdrawal = return_rows.get('candidate/withdrawal')
        paid = '—' if withdrawal is None else (
            f"{withdrawal['before']['paid_withdrawal_cny']:.2f} → {withdrawal['after']['paid_withdrawal_cny']:.2f}")
        item = report['item']
        if 'share-exchange-' in report['after']['trial_id']:
            item += '（' + report['after']['trial_id'].rsplit('-', 1)[-1] + '）'
        text.append(f"| {item} | {report['cohort']} | {a['total_return']:+.4%} → {b['total_return']:+.4%} | "
                    f"{abs(a['max_drawdown']):.4%} → {abs(b['max_drawdown']):.4%} | "
                    f"{a['explicit_fees_cny']:.2f} → {b['explicit_fees_cny']:.2f} | {b['slippage_cny']:.2f} | {paid} | "
                    f"[{digest[:12]}](<{evidence.as_posix()}>) |")
    if readme is None:
        readme = Path('reports') / FAMILIES[family][2] / 'README.md'
    tag = 'fire-historical-live-cost-comparison' if historical else 'fire-live-cost-comparison'
    marker, end = f'<!-- {tag} -->', f'<!-- /{tag} -->'
    block = marker + '\n' + '\n'.join(text) + '\n' + end
    original = readme.read_bytes().decode('utf-8')
    if marker in original:
        require(original.count(marker) == original.count(end) == 1, 'fire_cost_report_markers_differ')
        start, stop = original.index(marker), original.index(end) + len(end)
        updated = original[:start] + block + original[stop:]
    else:
        start = original.find('\n## ')
        if start < 0:
            updated = original.rstrip() + '\n\n' + block + '\n'
        else:
            updated = original[:start].rstrip() + '\n\n' + block + '\n' + original[start:]
    if original != updated:
        readme.write_bytes(updated.encode('utf-8'))
        return readme.resolve()
    print(f'{len(complete)} / {len(rows)}: {readme}', flush=True)


def render_historical(rows, jobs, archive, directory):
    reports = defaultdict(list)
    for row in rows:
        item = row['old_trial'].rsplit(':', 1)[-1]
        if item == 'FIRE53-04':
            name = 'salvage-fire53-20261129'
        elif item == 'FIRE68-04':
            name = 'salvage-trend58-fire68-20261129'
        elif row['task_id'] == 'research-fire-dividend-decomposition-20261118':
            name = row['task_id']
        else:
            name = 'live-execution-cost-20261204'
        reports[name].append(row)
    return [render_report(group, jobs, archive, directory,
                          readme=Path('reports') / name / 'README.md', historical=True)
            for name, group in sorted(reports.items())]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('freeze', 'freeze-recovery', 'submit', 'collect', 'report'))
    parser.add_argument('--release', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--prior-release', type=Path)
    parser.add_argument('--family', choices=(*FAMILIES, HISTORY), default=FAMILY)
    parser.add_argument('--central-inventory', type=Path)
    parser.add_argument('--prior-inventory', type=Path)
    args = parser.parse_args()
    release = args.release.resolve(strict=True)
    settings, archive = registered_archive(release)
    path = args.inventory.resolve()
    require(path.is_relative_to(archive.archive_root.resolve()), 'fire_cost_inventory_outside_engineering')
    if args.action in ('freeze', 'freeze-recovery'):
        if args.action == 'freeze-recovery':
            if args.family != HISTORY or not args.prior_release or not args.prior_inventory:
                parser.error('freeze-recovery requires the historical family, prior release and prior inventory')
            rows = list(recovery_inventory(args.prior_release.resolve(strict=True), args.prior_inventory))
        elif args.family == HISTORY and args.central_inventory is not None:
            rows = list(inventory_historical(release, args.central_inventory))
        elif args.family != HISTORY and args.prior_release is not None:
            rows = list(inventory(args.prior_release.resolve(strict=True), args.family))
        else:
            parser.error('freeze needs --central-inventory for historical or --prior-release for cash-start plans')
        require(rows and len({row['new_trial'] for row in rows}) == len(rows),
                'fire_cost_duplicate_trial')
        payload = {'schema': 'fire_live_daily_replay_inventory_v1', 'build_sha256': settings['build_sha256'],
                   'cost_policy': FIRE_LIVE_DAILY_COST, 'units': rows}
        if args.family != FAMILY:
            payload['runner'] = args.family
        if args.action == 'freeze-recovery':
            payload['prior_inventory_sha256'] = file_hash(args.prior_inventory)
        elif args.family == HISTORY:
            payload['central_inventory_sha256'] = file_hash(args.central_inventory)
        print(len(rows), sum(row['logical_accounts'] for row in rows), archive_json(archive, path, payload))
        return 0
    frozen = read_json(path)
    require(frozen['schema'] == 'fire_live_daily_replay_inventory_v1'
            and frozen['cost_policy'] == FIRE_LIVE_DAILY_COST
            and frozen.get('runner', FAMILY) == args.family
            and frozen['build_sha256'] == settings['build_sha256'], 'fire_cost_wrong_inventory')
    archive.resolve_many([file_hash(path)], expected_sizes={file_hash(path): path.stat().st_size})
    rows = frozen['units']
    jobs = MySQLJobs(archive, settings['environment']).find_submissions('research',
                                                                      [r['idempotency_key'] for r in rows])
    if args.action == 'report':
        if 'prior_inventory_sha256' in frozen:
            render_report(rows, jobs, archive, path.parent,
                          readme=Path('reports/live-execution-cost-20261204/fire-history-recoveries.md'),
                          historical=True)
        elif args.family == HISTORY:
            render_historical(rows, jobs, archive, path.parent)
        else:
            render_report(rows, jobs, archive, path.parent, args.family)
        return 0
    env = {**os.environ, 'QR_BACKTEST_RELEASE_NAME': release.name,
           'QR_BACKTEST_EXPECT_SUBMIT_BUILD': settings['build_sha256']}
    env.pop('QR_BACKTEST_INSTANCE', None)
    outcomes = []
    for row in rows:
        job = jobs.get(row['idempotency_key'])
        trial = row['new_trial']
        old_release = release.parent / row['old_release']
        status = {'trial': trial, 'state': job['state'] if job else 'unsubmitted'}
        if job:
            require((job['trial_id'], job['definition_sha256']) == (trial, row['definition_sha256']),
                    'fire_cost_existing_submission_differs')
            status['run_id'] = job['run_id']
        try:
            if args.action == 'submit' and not job:
                options = ['--historical-exact-baseline'] if args.family == HISTORY else []
                if row.get('refresh_original_catalog'):
                    options.append('--refresh-original-catalog')
                subprocess.run([sys.executable, '-s', '-B', 'ops/backtest_service/admit.py', str(release),
                                'fire-cash-start-cost', '--prior-release', str(old_release),
                                '--prior-run', row['old_run'], '--trial-id', trial, *options], check=True)
                cp = subprocess.run(['powershell.exe', '-NoProfile', '-File', 'ops/backtest_service/client.ps1',
                                     'submit', '--trial-id', trial, '--definition-sha256', row['definition_sha256'],
                                     '--idempotency-key', row['idempotency_key']], env=env, check=True,
                                    encoding='utf-8', stdout=subprocess.PIPE)
                submitted = json.loads(cp.stdout)
                status.update(state=submitted['state'], run_id=submitted['run_id'])
            elif args.action == 'collect' and job and job['state'] == 'succeeded':
                result = path.parent / f'{trial}.json'
                digest = verified_comparison_digest(archive, result, row['old_run'], job['run_id'])
                if digest is None:
                    original_family = 'historical' if args.family == HISTORY else args.family
                    comparison = paired_cash_books(issued_round(old_release, row['old_run'], runner=original_family),
                                                   issued_round(release, job['run_id'], runner=args.family))
                    digest = archive_json(archive, result, comparison)
                status.update(state='verified', comparison_sha256=digest)
        except (ValueError, OSError, AssertionError, subprocess.CalledProcessError) as error:
            status.update(state='failed', error=str(error))
        outcomes.append(status['state'])
        print(json.dumps(status, ensure_ascii=True), flush=True)
    accepted = {'verified'} if args.action == 'collect' else {'queued', 'replaying', 'verifying', 'sealing', 'succeeded'}
    return int(not set(outcomes) <= accepted)


if __name__ == '__main__':
    sys.exit(main())
