"""Collect the frozen trend and FIRE queues and commit verified report updates."""

import argparse
from collections import defaultdict
from pathlib import Path
import subprocess
import sys
from time import sleep

from quant_research.adapters.storage import file_hash, read_json
from quant_research_backtest_service.jobs import ACTIVE, FAILED, MySQLJobs
from quant_research_backtest_service.protocol import require

from .compare_fire_execution_cost import paired_cash_books
from .compare_trend_execution_cost import compare, issued_round
from .fire_reserve_cost_batch import FAMILY, render_report as render_fire
from .trend_execution_cost_batch import archive_json, registered_archive, render_round, verified_comparison_digest


def configured(release, inventory, policy):
    release = release.resolve(strict=True)
    inventory = inventory.resolve(strict=True)
    settings, archive = registered_archive(release)
    frozen = read_json(inventory)
    require(frozen['cost_policy'] == policy and frozen['build_sha256'] == settings['build_sha256'],
            'live_cost_collection_inventory_scope_differs')
    archive.resolve_many([file_hash(inventory)], expected_sizes={file_hash(inventory): inventory.stat().st_size})
    rows = frozen['units']
    jobs = MySQLJobs(archive, settings['environment'])
    return release, inventory.parent, archive, rows, jobs


def collect(frozen, checked, *, family, compare_result):
    release, folder, archive, rows, jobs = frozen
    offered = jobs.find_submissions('research', [row['idempotency_key'] for row in rows])
    for row in rows:
        trial = row['new_trial']
        if trial in checked:
            continue
        job = offered.get(row['idempotency_key'])
        require(job is not None and job['trial_id'] == trial and job['definition_sha256'] == row['definition_sha256'],
                'live_cost_collection_job_missing')
        state = job['state']
        if state in ACTIVE:
            continue
        if state in FAILED:
            checked[trial] = state
            print(trial, job['run_id'], state, job['failure'], flush=True)
            continue
        require(state == 'succeeded', 'live_cost_collection_unexpected_terminal_state')
        destination = folder / f'{trial}.json'
        try:
            digest = verified_comparison_digest(archive, destination, row['old_run'], job['run_id'])
            if digest is None:
                before = issued_round(release.parent / row['old_release'], row['old_run'], runner=family)
                after = issued_round(release, job['run_id'], runner=family)
                digest = archive_json(archive, destination, compare_result(before, after))
        except (ValueError, AssertionError) as exc:
            checked[trial] = 'comparison_failed'
            print(trial, job['run_id'], 'comparison_failed', str(exc), flush=True)
            continue
        checked[trial] = 'verified'
        print(trial, job['run_id'], 'verified', digest, flush=True)
    return offered


def commit_reports(paths, workspace):
    paths = [str(path.relative_to(workspace)) for path in paths if path is not None]
    if not paths:
        return
    require(all(Path(path).parts[0] == 'reports' for path in paths), 'live_cost_collection_report_scope_differs')
    subprocess.run(['git', 'diff', '--check', '--', *paths], cwd=workspace, check=True)
    subprocess.run(['git', 'commit', '--only', '-m', 'Record independently verified execution-cost comparisons',
                    '--', *paths], cwd=workspace, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for lane in ('trend', 'fire'):
        parser.add_argument(f'--{lane}-release', type=Path, required=True)
        parser.add_argument(f'--{lane}-inventory', type=Path, required=True)
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    workspace = Path.cwd().resolve()
    trend = configured(args.trend_release, args.trend_inventory, 'trend_live_daily_20261204')
    fire = configured(args.fire_release, args.fire_inventory, 'fire_live_daily_20261204')
    by_round = defaultdict(list)
    for row in trend[3]:
        by_round[row['round']].append(row)
    checked_trend, checked_fire, rendered = {}, {}, set()
    fire_count = -1
    while True:
        paths = []
        collect(trend, checked_trend, family='trend_round', compare_result=compare)
        for number, group in sorted(by_round.items()):
            if number not in rendered and all(checked_trend.get(row['new_trial']) == 'verified' for row in group):
                paths.append(render_round(number, group, trend[2], trend[1]))
                rendered.add(number)
        fire_jobs = collect(fire, checked_fire, family=FAMILY, compare_result=paired_cash_books)
        count = sum(value == 'verified' for value in checked_fire.values())
        if count != fire_count:
            paths.append(render_fire(fire[3], fire_jobs, fire[2], fire[1]))
            fire_count = count
        commit_reports(paths, workspace)
        closed = len(checked_trend) == len(trend[3]) and len(checked_fire) == len(fire[3])
        if closed or args.once:
            print('collection terminal', len(checked_trend), len(checked_fire), flush=True)
            return int(not closed or any(value != 'verified'
                                         for box in (checked_trend, checked_fire) for value in box.values()))
        sleep(30)


if __name__ == '__main__':
    sys.exit(main())
