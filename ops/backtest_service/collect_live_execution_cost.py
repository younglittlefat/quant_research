"""Collect the frozen trend and FIRE queues and commit verified report updates."""

import argparse
from collections import defaultdict
from pathlib import Path
import subprocess
import sys
from time import sleep

from pymysql.err import OperationalError

from quant_research.adapters.storage import file_hash, read_json
from quant_research_backtest_service.jobs import ACTIVE, FAILED, MySQLJobs
from quant_research_backtest_service.protocol import require

from .compare_fire_execution_cost import paired_cash_books
from .compare_trend_execution_cost import compare, compare_historical, issued_round
from .fire_reserve_cost_batch import FAMILY, FIRE53, HISTORY, render_historical, render_report as render_fire
from .same_cost_history_batch import COST_POLICY as SAME_COST, compare_same_cost, render_same_cost
from .trend_execution_cost_batch import (
    HISTORY as TREND_HISTORY, NATIVE_HISTORY as TREND_NATIVE, archive_json, registered_archive, render_history, render_round,
    verified_comparison_digest,
)


def retry_database(action, *args, **kwargs):
    for delay in (5, 15, 30, None):
        try:
            return action(*args, **kwargs)
        except OperationalError as exc:
            if delay is None or exc.args[0] not in (2003, 2006, 2013):
                raise
            print(f'{action.__name__} database connection error {exc.args[0]}, retry in {delay}s', flush=True)
            sleep(delay)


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


def collect(frozen, checked, *, family, compare_result, baseline_family=None):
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
                before = issued_round(release.parent / row['old_release'], row['old_run'],
                                      runner=baseline_family or family)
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
    paths = sorted({str(path.relative_to(workspace)) for path in paths if path is not None})
    if not paths:
        return
    require(all(Path(path).parts[0] == 'reports' for path in paths), 'live_cost_collection_report_scope_differs')
    subprocess.run(['git', 'diff', '--check', '--', *paths], cwd=workspace, check=True)
    subprocess.run(['git', 'commit', '--only', '-m', 'Record independently verified execution-cost comparisons',
                    '--', *paths], cwd=workspace, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    lanes = ('trend', 'trend_history', 'trend_native', 'fire', 'fire53', 'fire_history', 'fire_recovery', 'same_history')
    for lane in lanes:
        option = lane.replace('_', '-')
        parser.add_argument(f'--{option}-release', type=Path)
        parser.add_argument(f'--{option}-inventory', type=Path)
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    workspace = Path.cwd().resolve()
    batches = {}
    for lane in lanes:
        release, inventory = (getattr(args, f'{lane}_{kind}') for kind in ('release', 'inventory'))
        if bool(release) != bool(inventory):
            parser.error(f'{lane} requires both release and inventory')
        if release:
            if lane == 'same_history':
                policy = SAME_COST
            else:
                policy = 'trend_live_daily_20261204' if lane.startswith('trend') else 'fire_live_daily_20261204'
            batches[lane] = retry_database(configured, release, inventory, policy)
    if not batches:
        parser.error('select at least one frozen queue')
    by_round = defaultdict(list)
    if 'trend' in batches:
        for row in batches['trend'][3]:
            by_round[row['round']].append(row)
    checked = {lane: {} for lane in batches}
    fire_counts, rendered = {}, set()
    while True:
        paths = []
        if 'trend' in batches:
            trend = batches['trend']
            retry_database(collect, trend, checked['trend'], family='trend_round', compare_result=compare)
            for number, group in sorted(by_round.items()):
                if number not in rendered and all(checked['trend'].get(row['new_trial']) == 'verified' for row in group):
                    paths.append(retry_database(render_round, number, group, trend[2], trend[1]))
                    rendered.add(number)
        for lane, family, baseline in (('trend_history', TREND_HISTORY, 't43_reconstruction'),
                                       ('trend_native', TREND_NATIVE, 'historical')):
            if lane in batches:
                trend = batches[lane]
                historical = checked[lane]
                retry_database(collect, trend, historical, family=family, baseline_family=baseline,
                               compare_result=compare_historical)
                paths.append(retry_database(render_history, trend[3], historical, trend[2], trend[1],
                                            native=family == TREND_NATIVE))
        for lane, family in (('fire', FAMILY), ('fire53', FIRE53), ('fire_history', HISTORY), ('fire_recovery', HISTORY)):
            if lane not in batches:
                continue
            fire = batches[lane]
            history = family == HISTORY
            jobs = retry_database(collect, fire, checked[lane], family=family, compare_result=paired_cash_books,
                                  baseline_family='historical' if history else None)
            count = sum(value == 'verified' for value in checked[lane].values())
            if count != fire_counts.get(lane):
                if lane == 'fire_recovery':
                    paths.append(retry_database(render_fire, fire[3], jobs, fire[2], fire[1], historical=True,
                        readme=Path('reports/live-execution-cost-20261204/fire-history-recoveries.md')))
                elif history:
                    paths.extend(retry_database(render_historical, fire[3], jobs, fire[2], fire[1]))
                else:
                    paths.append(retry_database(render_fire, fire[3], jobs, fire[2], fire[1], family))
                fire_counts[lane] = count
        if 'same_history' in batches:
            original = batches['same_history']
            reported = checked['same_history']
            retry_database(collect, original, reported, family='historical', compare_result=compare_same_cost)
            paths.append(retry_database(render_same_cost, original[3], reported, original[2], original[1]))
        commit_reports(paths, workspace)
        closed = all(len(checked[lane]) == len(batch[3]) for lane, batch in batches.items())
        if closed or args.once:
            print('collection terminal', {lane: len(box) for lane, box in checked.items()}, flush=True)
            return int(not closed or any(value != 'verified'
                                         for box in checked.values() for value in box.values()))
        sleep(30)


if __name__ == '__main__':
    sys.exit(main())
