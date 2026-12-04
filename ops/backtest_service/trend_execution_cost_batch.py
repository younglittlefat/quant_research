"""Freeze, admit and collect old/new cost comparisons using issued trend rounds."""

import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research_backtest_service.jobs import MySQLJobs
from quant_research_backtest_service.protocol import plan_filename, require
from quant_research_backtest_service.trend_round import COHORTS, LIVE_DAILY_COST

from .admit import _trend_source_refs
from .compare_trend_execution_cost import compare, compare_historical, issued_round
from .historical_cost_baselines import current_plans


HISTORY = 'trend_historical_cost'
NATIVE_HISTORY = 'trend_historical_native_cost'


def history_inventory(release, central_inventory, *, native=False):
    from quant_research_backtest_service.t43_reconstruction import CLASSIC, DEFINITIONS, TREND58_ITEM

    rows = []
    for task, trial, installed, plan, run, ref in current_plans(
            release, central_inventory, 'trend_following', items=None if native else DEFINITIONS):
        item = trial.rsplit(':', 1)[-1]
        execution = plan['execution']
        if native:
            if plan['runner'] != 'historical':
                continue
            require('archive_catalog_ref' in execution, 'trend_cost_native_baseline_has_no_source_catalog')
        else:
            require(plan['runner'] == 't43_reconstruction' and execution['t43_opening_policy'] == CLASSIC
                    and plan['definition_sha256'] == DEFINITIONS[item], 'trend_cost_historical_baseline_scope_differs')
        cohort = execution['cohort']
        name = 'LC-' + item + '-' + cohort.replace('_', '-')
        key = 'live-cost-20261204-' + name[3:].lower()
        if item == TREND58_ITEM and cohort == 'cash_start_2026':
            key = 'live-cost-20261204-trend58-historical-cash-2026'
        rows.append({'item': item, 'cohort': cohort, 'new_trial': name, 'idempotency_key': key,
                     'old_release': installed.name, 'old_trial': trial, 'old_run': run, 'central_result_ref': ref,
                     'task_id': task, 'definition_sha256': plan['definition_sha256'],
                     'plan_sha256': canonical_hash(plan), 'logical_accounts': len(plan['accounts'])})
    if native:
        counts = Counter(row['new_trial'] for row in rows)
        for row in rows:
            if counts[row['new_trial']] > 1:
                suffix = '-' + row['plan_sha256'][:12]
                row['new_trial'] += suffix
                row['idempotency_key'] += suffix
    else:
        require(len(rows) == len(DEFINITIONS) * len(COHORTS)
                and {(row['item'], row['cohort']) for row in rows} == {(item, c) for item in DEFINITIONS for c in COHORTS},
                'trend_cost_historical_missing_cohorts')
    return rows


def registered_archive(release):
    settings = read_json(release / 'installation.json')
    require(settings['environment'] == 'engineering', 'trend_cost_nonengineering_release')
    return settings, CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root'])


def matching_runs(store, settings):
    table = MySQLJobs(store, settings['environment']).job_table
    with store.connection() as connection, connection.cursor() as cursor:
        cursor.execute(
            f"SELECT run_id, JSON_UNQUOTE(JSON_EXTRACT(body,'$.plan_sha256')) FROM {table} "
            "WHERE environment=%s AND state='succeeded'", (settings['environment'],),
        )
        result = defaultdict(list)
        for run, plan in cursor.fetchall():
            result[plan].append(run)
    return result


def _verified_json(ref):
    path = Path(ref['path'])
    require(file_hash(path) == ref['sha256'], 'trend_cost_current_delivery_hash_differs')
    return read_json(path)


def active_baseline(task, competing):
    body, _ = CentralStore().get('research_session', f'trend_following/{task}')
    observed = set()
    for delivery in body['deliveries']:
        if delivery['status'] == 'completed' and delivery.get('result_ref'):
            signed = _verified_json(delivery['result_ref']).get('signed_service')
            if signed is not None:
                observed.add(_verified_json(signed['envelope_ref'])['manifest']['run_id'])
    return competing & observed


def make_inventory(prior_release, first, last):
    settings, store = registered_archive(prior_release)
    succeeded = matching_runs(store, settings)
    units = defaultdict(dict)
    for retained in sorted(prior_release.parent.glob('*/installation.json')):
        old = read_json(retained)
        if old['store_prefix'] != settings['store_prefix'] or old['archive_root'] != settings['archive_root']:
            continue
        for path in (retained.parent / 'plans').glob('*.json'):
            plan = read_json(path)
            if plan['runner'] != 'trend_round' or plan['build_sha256'] != old['build_sha256']:
                continue
            execution = plan['execution']
            found = re.fullmatch(r'TS(\d+)-batch', execution['candidate'])
            if not found or not first <= int(found[1]) <= last or 'cost_policy' in execution:
                continue
            cohort = execution['cohort']
            plan_hash = canonical_hash(plan)
            for run in succeeded.get(plan_hash, []):
                units[int(found[1]), cohort][run] = {
                    'old_release': retained.parent.name, 'old_trial': plan['trial_id'], 'old_run': run,
                    'plan_sha256': plan_hash, 'definition_sha256': plan['definition_sha256'],
                    'task_id': plan['task_id'], 'cohort': cohort, 'logical_accounts': len(plan['accounts']),
                }
    require(set(units) == {(number, cohort) for number in range(first, last + 1) for cohort in COHORTS},
            'trend_cost_missing_signed_cohort')
    selected = {}
    for (number, cohort), rows in sorted(units.items()):
        require(len({row['task_id'] for row in rows.values()}) == 1, 'trend_cost_competing_tasks')
        if len(rows) > 1:
            task = next(iter(rows.values()))['task_id']
            if task not in selected:
                selected[task] = active_baseline(
                    task, {run for other in units.values() for run, row in other.items() if row['task_id'] == task})
            active = selected[task] & rows.keys()
            require(len(active) == 1, 'trend_cost_competing_baselines')
            chosen = rows[active.pop()]
        else:
            chosen = next(iter(rows.values()))
        yield {**chosen, 'round': number, 'new_trial': 'LC-' + chosen['old_trial'],
               'idempotency_key': 'live-cost-20261204-' + chosen['old_trial'].lower()}


def stage_inputs(old, new, execution, copied):
    runtime_ref, definition_ref = execution['runtime_ref'], execution['definition_ref']
    codes = runtime_ref['sha256'], definition_ref['sha256']
    refs = {ref['sha256']: ref['bytes'] for ref in (runtime_ref, definition_ref)}
    old_paths = old.resolve_many(codes, expected_sizes=refs)
    runtime, definition = (read_json(old_paths[code]) for code in codes)
    sources = list(_trend_source_refs(runtime, definition).values())
    if 'source_manifest_ref' in runtime:
        sources.append(runtime['source_manifest_ref'])
    if 'trend_attribution' in runtime:
        registry = runtime['trend_attribution']['registry_ref']
        obj = old.resolve_many([registry['sha256']], expected_sizes={registry['sha256']: registry['bytes']})
        sources.extend((registry, read_json(obj[registry['sha256']])['labels_ref']))
    sizes = {ref['sha256']: ref['bytes'] for ref in sources if ref['sha256'] not in copied}
    if sizes:
        paths = old.resolve_many(sizes, expected_sizes=sizes, io_workers=4)
        new.register_objects([new.stage_object(path, digest) for digest, path in paths.items()])
        new.resolve_many(sizes, expected_sizes=sizes, io_workers=4)
        copied.update(sizes)
    return [old_paths[code] for code in codes], codes


def dispatch_batch(units, release, settings, archive, *, historical_action=None):
    copied = set()
    env = {**os.environ, 'QR_BACKTEST_RELEASE_NAME': release.name,
           'QR_BACKTEST_EXPECT_SUBMIT_BUILD': settings['build_sha256']}
    env.pop('QR_BACKTEST_INSTANCE', None)
    service = MySQLJobs(archive, settings['environment'])
    existing = service.find_submissions('research', [row['idempotency_key'] for row in units])
    failed = False
    for row in units:
        if job := existing.get(row['idempotency_key']):
            require((job['trial_id'], job['definition_sha256']) == (row['new_trial'], row['definition_sha256']),
                    'trend_cost_existing_submission_differs')
            print(row['new_trial'], job['run_id'], job['state'], flush=True)
            continue
        try:
            old_release = release.parent / row['old_release']
            _, old = registered_archive(old_release)
            plan = read_json(old_release / 'plans' / plan_filename(row['old_trial'], row['definition_sha256']))
            require(canonical_hash(plan) == row['plan_sha256'], 'trend_cost_old_plan_changed')
            definition_sha = plan['definition_sha256']
            if historical_action is not None:
                admit = [historical_action, '--prior-release', str(old_release), '--prior-run', row['old_run']]
            else:
                execution = plan['execution']
                (runtime, definition), (runtime_sha, _) = stage_inputs(old, archive, execution, copied)
                admit = ['trend-round', '--runtime', str(runtime), '--runtime-sha256', runtime_sha,
                         '--definition', str(definition), '--definition-sha256', definition_sha,
                         '--candidate', execution['candidate'], '--cohort', row['cohort'], '--task-id', row['task_id'],
                         '--live-daily-cost']
            subprocess.run([sys.executable, '-s', '-B', 'ops/backtest_service/admit.py', str(release),
                            *admit, '--trial-id', row['new_trial']], check=True)
            job = subprocess.run(['powershell.exe', '-NoProfile', '-File', 'ops/backtest_service/client.ps1', 'submit',
                                  '--trial-id', row['new_trial'], '--definition-sha256', definition_sha,
                                  '--idempotency-key', row['idempotency_key']], env=env, check=True,
                                 stdout=subprocess.PIPE, text=True, encoding='utf-8')
            print(row['new_trial'], json.loads(job.stdout)['run_id'], 'submitted', flush=True)
        except (OSError, ValueError, subprocess.CalledProcessError) as error:
            print(row['new_trial'], 'blocked', str(error), file=sys.stderr, flush=True)
            failed = True
    return int(failed)


def archive_json(archive, path, payload):
    if path.exists():
        require(read_json(path) == payload, 'trend_cost_existing_evidence_differs')
    else:
        write_json(path, payload)
    item = archive.stage_object(path, file_hash(path))
    archive.register_objects([item])
    archive.resolve_many([item['sha256']], expected_sizes={item['sha256']: item['byte_size']})
    return item['sha256']


def verified_comparison_digest(archive, path, before, after):
    if not path.exists():
        return None
    digest = file_hash(path)
    try:
        archive.resolve_many([digest], expected_sizes={digest: path.stat().st_size})
    except EvidenceError as error:
        if (error.layer, error.reason) != ('central_storage', 'object is not registered'):
            raise
        # A database outage can interrupt after the report file is written. Rebuild the
        # signed comparison before registering the existing bytes through archive_json.
        return None
    data = read_json(path)
    require(data['before']['run_id'] == before and data['after']['run_id'] == after,
            'cost_existing_comparison_run_pair_differs')
    return digest


def collect_batch(units, release, settings, archive, output, *, history_runner=None):
    service = MySQLJobs(archive, settings['environment'])
    jobs = service.find_submissions('research', [row['idempotency_key'] for row in units])
    statuses = []
    for row in units:
        job = jobs.get(row['idempotency_key'])
        state = job['state'] if job else 'unsubmitted'
        status = {'trial': row['new_trial'], 'state': state, 'run_id': job['run_id'] if job else None}
        if state == 'succeeded':
            try:
                path = output / f"{row['new_trial']}.json"
                digest = verified_comparison_digest(archive, path, row['old_run'], job['run_id'])
                if digest is None:
                    new_family = history_runner or 'trend_round'
                    old_family = {HISTORY: 't43_reconstruction', NATIVE_HISTORY: 'historical'}.get(new_family, new_family)
                    old = issued_round(release.parent / row['old_release'], row['old_run'], runner=old_family)
                    new = issued_round(release, job['run_id'], runner=new_family)
                    compare_pair = compare_historical if history_runner else compare
                    digest = archive_json(archive, path, compare_pair(old, new))
                status.update(state='verified', comparison_sha256=digest, comparison_path=str(path))
            except (OSError, ValueError, AssertionError) as error:
                status.update(state='comparison_failed', error=str(error))
        statuses.append(status)
        print(json.dumps(status, ensure_ascii=True), flush=True)
    return int(any(row['state'] != 'verified' for row in statuses))


def render_round(number, rows, archive, directory):
    """Write a complete cohort comparison into the central task's Git report."""
    require({row['cohort'] for row in rows} == COHORTS and len(rows) == len(COHORTS),
            'trend_cost_report_requires_eight_cohorts')
    task_id, = {row['task_id'] for row in rows}
    body, _ = CentralStore().get('research_session', f'trend_following/{task_id}')
    workspace = Path.cwd().resolve()
    readme = (workspace / body['report_directory'] / 'README.md').resolve(strict=True)
    require(readme.is_relative_to(workspace / 'reports'), 'trend_cost_report_outside_workspace')
    ordered = sorted(rows, key=lambda row: (row['cohort'] != 'continuous', row['cohort']))
    sources = []
    for row in ordered:
        path = directory / f"{row['new_trial']}.json"
        digest = file_hash(path)
        archive.resolve_many([digest], expected_sizes={digest: path.stat().st_size})
        report = read_json(path)
        require(report['schema'] == 'trend_live_daily_cost_comparison_v1'
                and report['before']['run_id'] == row['old_run'] and report['after']['trial_id'] == row['new_trial']
                and report['task_id'] == task_id and report['cohort'] == row['cohort']
                and len(report['by_role_scenario']) == row['logical_accounts'], 'trend_cost_report_pair_differs')
        sources.append((row['cohort'], path, digest, report))
    lines = [
        '## 实盘执行成本复测', '',
        f'第 {number} 轮八个周期已独立复跑并验签，新旧各 {sum(row["logical_accounts"] for row in rows)} 个逻辑账户。'
        '表中累计净收益及回撤均来自普通情景。相对同一原始开盘价，单边不利偏差从 5 bps 调至 25 bps。'
        '每个周期均沿用原本金、信号、真实基准和控制。压力与延迟的逐角色结果见各期签名对账。'
        ' [执行成本规格](../../docs/research-framework/live-execution-cost-remediation-20261204.md)', '',
        '| 周期 | 策略 | 累计净收益 原 → 新 | 变化（百分点） | 最大回撤 原 → 新 | 佣金 原 → 新（元） | 滑点 原 → 新（元） |',
        '| --- | --- | ---: | ---: | ---: | ---: | ---: |',
    ]
    for cohort, _, _, report in sources:
        for item, role in sorted(report['candidate_roles'].items()):
            account = report['by_role_scenario'][role + '/normal']
            old, new = account['before'], account['after']
            lines.append(
                f"| {cohort} | {item} | {old['total_return']:+.4%} → {new['total_return']:+.4%} | "
                f"{100*account['delta']['total_return']:+.4f} | "
                f"{abs(old['max_drawdown']):.4%} → {abs(new['max_drawdown']):.4%} | "
                f"{old['commission_cny']:.2f} → {new['commission_cny']:.2f} | "
                f"{old['slippage_cny']:.2f} → {new['slippage_cny']:.2f} |")
    lines.extend(['', '| 周期 | 新服务运行 | 签名产物 SHA256 | 已核验前后对账 |',
                  '| --- | --- | --- | --- |'])
    for cohort, path, digest, report in sources:
        new = report['after']
        lines.append(f"| {cohort} | `{new['run_id']}` | `{new['artifact_ref']['sha256']}` | "
                     f"[{digest[:12]}](<{path.as_posix()}>) |")
    marker = '<!-- trend-live-cost-comparison -->'
    end = '<!-- /trend-live-cost-comparison -->'
    paragraph = marker + '\n' + '\n'.join(lines) + '\n' + end
    old = readme.read_bytes().decode('utf-8')
    if marker in old:
        require(old.count(marker) == old.count(end) == 1, 'trend_cost_report_marker_differs')
        start = old.index(marker)
        stop = old.index(end, start) + len(end)
        contents = old[:start] + paragraph + old[stop:]
    else:
        first_section = old.find('\n## ')
        if first_section < 0:
            contents = old.rstrip() + '\n\n' + paragraph + '\n'
        else:
            contents = old[:first_section].rstrip() + '\n\n' + paragraph + '\n' + old[first_section:]
    if contents != old:
        readme.write_bytes(contents.encode('utf-8'))
        return readme
    print(f"round {number}: {readme}", flush=True)


def render_history(rows, checked, archive, directory, *, native=False):
    complete = [row for row in rows if checked.get(row['new_trial']) == 'verified']
    if not complete:
        return None
    name = 'trend-native-history.md' if native else 'trend-history.md'
    readme = Path('reports/live-execution-cost-20261204') / name
    title = '# 原生趋势账户的历史执行成本复测' if native else '# T43 与 TREND58 的历史执行成本复测'
    text = [title, '',
            f'已验签并核对 {len(complete)} / {len(rows)} 格。实盘成本仅改变原开盘价上的不利方向偏差，'
            '普通和延迟为单边 25 bps，压力为 50 bps。原候选、真实 Base 与控制共用各格政策。'
            '全部角色及压力和延迟数据可从签名对账读回。 '
            '[修复规格](../../docs/research-framework/live-execution-cost-remediation-20261204.md)', '',
            '| 策略 | 周期 | 累计净收益 原 → 新 | 最大回撤 原 → 新 | 佣金 原 → 新（元） | 滑点 原 → 新（元） | 对账 |',
            '| --- | --- | ---: | ---: | ---: | ---: | --- |']
    for row in sorted(complete, key=lambda r: (r['item'], r['cohort'] != 'continuous', r['cohort'])):
        file = directory / (row['new_trial'] + '.json')
        digest = file_hash(file)
        archive.resolve_many([digest], expected_sizes={digest: file.stat().st_size})
        result = read_json(file)
        require(result['schema'] == 'trend_historical_cost_comparison_v1' and result['item'] == row['item']
                and result['cohort'] == row['cohort'] and result['before']['run_id'] == row['old_run']
                and len(result['by_role_scenario']) == row['logical_accounts'], 'trend_cost_historical_report_differs')
        normal = result['by_role_scenario']['candidate/normal']
        a, b = normal['before'], normal['after']
        text.append(f"| {row['item']} | {row['cohort']} | {a['total_return']:+.4%} → {b['total_return']:+.4%} | "
                    f"{abs(a['max_drawdown']):.4%} → {abs(b['max_drawdown']):.4%} | "
                    f"{a['commission_cny']:.2f} → {b['commission_cny']:.2f} | "
                    f"{a['slippage_cny']:.2f} → {b['slippage_cny']:.2f} | [{digest[:12]}](<{file.as_posix()}>) |")
    raw = ('\n'.join(text) + '\n').encode('utf8')
    if not readme.exists() or readme.read_bytes() != raw:
        readme.write_bytes(raw)
        return readme.resolve()
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('freeze', 'submit', 'collect', 'report'))
    parser.add_argument('--release', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--prior-release', type=Path)
    parser.add_argument('--historical-central-inventory', type=Path)
    parser.add_argument('--native-history', action='store_true')
    parser.add_argument('--first', type=int, default=63)
    parser.add_argument('--last', type=int, default=85)
    args = parser.parse_args()
    release = args.release.resolve(strict=True)
    settings, archive = registered_archive(release)
    inventory = args.inventory.resolve()
    require(inventory.is_relative_to(archive.archive_root.resolve()), 'trend_cost_inventory_outside_engineering')
    if args.action == 'freeze':
        if args.historical_central_inventory:
            units = history_inventory(release, args.historical_central_inventory, native=args.native_history)
        elif args.prior_release is not None:
            units = list(make_inventory(args.prior_release.resolve(strict=True), args.first, args.last))
        else:
            parser.error('freeze requires --prior-release or --historical-central-inventory')
        payload = {'schema': 'trend_live_daily_replay_inventory_v1', 'build_sha256': settings['build_sha256'],
                   'cost_policy': LIVE_DAILY_COST, 'units': units}
        if args.historical_central_inventory:
            payload.update(runner=NATIVE_HISTORY if args.native_history else HISTORY,
                           central_inventory_sha256=file_hash(args.historical_central_inventory))
        print(len(units), sum(row['logical_accounts'] for row in units), archive_json(archive, inventory, payload))
        return 0
    payload = read_json(inventory)
    require(payload['schema'] == 'trend_live_daily_replay_inventory_v1'
            and payload['build_sha256'] == settings['build_sha256'] and payload['cost_policy'] == LIVE_DAILY_COST,
            'trend_cost_inventory_build_differs')
    digest = file_hash(inventory)
    archive.resolve_many([digest], expected_sizes={digest: inventory.stat().st_size})
    history_runner = payload.get('runner')
    historical = history_runner in (HISTORY, NATIVE_HISTORY)
    units = payload['units'] if historical else [row for row in payload['units'] if args.first <= row['round'] <= args.last]
    require(units, 'trend_cost_no_plans_in_range')
    if args.action == 'submit':
        return dispatch_batch(units, release, settings, archive,
                              historical_action='trend-historical-cost' if historical else None)
    if args.action == 'report':
        if historical:
            jobs = MySQLJobs(archive, settings['environment']).find_submissions('research',
                                                                             [r['idempotency_key'] for r in units])
            verified = {row['new_trial']: 'verified' for row in units if jobs.get(row['idempotency_key'])
                        and jobs[row['idempotency_key']]['state'] == 'succeeded'
                        and verified_comparison_digest(archive, inventory.parent / f"{row['new_trial']}.json",
                                                       row['old_run'], jobs[row['idempotency_key']]['run_id']) is not None}
            render_history(units, verified, archive, inventory.parent, native=history_runner == NATIVE_HISTORY)
            return 0
        for number in range(args.first, args.last + 1):
            rows = [row for row in units if row['round'] == number]
            if rows and all((inventory.parent / f"{row['new_trial']}.json").is_file() for row in rows):
                render_round(number, rows, archive, inventory.parent)
        return 0
    return collect_batch(units, release, settings, archive, inventory.parent, history_runner=history_runner)


if __name__ == '__main__':
    sys.exit(main())
