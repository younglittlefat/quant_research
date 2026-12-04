"""Reprice the issued FIRE reserve cash-start cohort plans."""

import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import subprocess
import sys

from quant_research.adapters.storage import file_hash, read_json
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.historical_fire53 import FIRE_LIVE_DAILY_COST
from quant_research_backtest_service.historical_fire_reserve import FRESH_SCHEMA
from quant_research_backtest_service.jobs import MySQLJobs
from quant_research_backtest_service.protocol import require

from .compare_fire_execution_cost import paired_cash_books
from .compare_trend_execution_cost import issued_round
from .trend_execution_cost_batch import archive_json, matching_runs, registered_archive


FAMILY = 'fire_reserve_reconstruction'


def inventory(old_release):
    settings, archive = registered_archive(old_release)
    succeeded = matching_runs(archive, settings)
    candidates = defaultdict(dict)
    for installation in sorted(old_release.parent.glob('*/installation.json')):
        metadata = read_json(installation)
        if any(metadata[key] != settings[key] for key in ('store_prefix', 'archive_root', 'key_id')):
            continue
        for path in (installation.parent / 'plans').glob('*.json'):
            plan = read_json(path)
            if (plan['build_sha256'] != metadata['build_sha256'] or plan['runner'] != FAMILY
                    or plan['execution']['schema'] != FRESH_SCHEMA):
                continue
            for run in succeeded.get(canonical_hash(plan), []):
                candidates[plan['trial_id'], plan['definition_sha256']][run] = (installation.parent, plan)
    for (trial, digest), choices in sorted(candidates.items()):
        current = {run: value for run, value in choices.items() if value[0] == old_release}
        baseline = current or choices
        require(len(baseline) == 1, 'fire_cost_unclear_active_baseline')
        run, (release, plan) = next(iter(baseline.items()))
        parts = trial.split(':')
        require(parts[0] == 'research-fire-reserves-salvage-20261129' and len(parts) in (3, 4),
                'fire_cost_unknown_trial_schema')
        yield {
            'old_release': release.name, 'old_run': run, 'old_trial': trial, 'definition_sha256': digest,
            'new_trial': 'LC-' + '-'.join(parts[1:]).replace('_', '-'),
            'idempotency_key': 'live-cost-20261204-' + '-'.join(parts[1:]).lower().replace('cash_start_', ''),
            'logical_accounts': len(plan['accounts']),
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('freeze', 'submit', 'collect'))
    parser.add_argument('--release', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--prior-release', type=Path)
    args = parser.parse_args()
    release = args.release.resolve(strict=True)
    settings, archive = registered_archive(release)
    path = args.inventory.resolve()
    require(path.is_relative_to(archive.archive_root.resolve()), 'fire_cost_inventory_outside_engineering')
    if args.action == 'freeze':
        if args.prior_release is None:
            parser.error('--prior-release is required to freeze historical plans')
        rows = list(inventory(args.prior_release.resolve(strict=True)))
        require(rows and len({row['new_trial'] for row in rows}) == len(rows),
                'fire_cost_duplicate_trial')
        payload = {'schema': 'fire_live_daily_replay_inventory_v1', 'build_sha256': settings['build_sha256'],
                   'cost_policy': FIRE_LIVE_DAILY_COST, 'units': rows}
        print(len(rows), sum(row['logical_accounts'] for row in rows), archive_json(archive, path, payload))
        return 0
    frozen = read_json(path)
    require(frozen['schema'] == 'fire_live_daily_replay_inventory_v1'
            and frozen['cost_policy'] == FIRE_LIVE_DAILY_COST
            and frozen['build_sha256'] == settings['build_sha256'], 'fire_cost_wrong_inventory')
    archive.resolve_many([file_hash(path)], expected_sizes={file_hash(path): path.stat().st_size})
    rows = frozen['units']
    jobs = MySQLJobs(archive, settings['environment']).find_submissions('research',
                                                                      [r['idempotency_key'] for r in rows])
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
                subprocess.run([sys.executable, '-s', '-B', 'ops/backtest_service/admit.py', str(release),
                                'fire-reserve-cost', '--prior-release', str(old_release),
                                '--prior-run', row['old_run'], '--trial-id', trial], check=True)
                cp = subprocess.run(['powershell.exe', '-NoProfile', '-File', 'ops/backtest_service/client.ps1',
                                     'submit', '--trial-id', trial, '--definition-sha256', row['definition_sha256'],
                                     '--idempotency-key', row['idempotency_key']], env=env, check=True,
                                    encoding='utf-8', stdout=subprocess.PIPE)
                submitted = json.loads(cp.stdout)
                status.update(state=submitted['state'], run_id=submitted['run_id'])
            elif args.action == 'collect' and job and job['state'] == 'succeeded':
                comparison = paired_cash_books(issued_round(old_release, row['old_run'], runner=FAMILY),
                                               issued_round(release, job['run_id'], runner=FAMILY))
                result = path.parent / f'{trial}.json'
                status.update(state='verified', comparison_sha256=archive_json(archive, result, comparison))
        except (ValueError, OSError, AssertionError, subprocess.CalledProcessError) as error:
            status.update(state='failed', error=str(error))
        outcomes.append(status['state'])
        print(json.dumps(status, ensure_ascii=True), flush=True)
    accepted = {'verified'} if args.action == 'collect' else {'queued', 'replaying', 'verifying', 'sealing', 'succeeded'}
    return int(not set(outcomes) <= accepted)


if __name__ == '__main__':
    sys.exit(main())
