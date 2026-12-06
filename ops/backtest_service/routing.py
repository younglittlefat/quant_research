"""Select the daily Rust service, retaining other lanes and historical runs."""
import json
import os
from pathlib import Path
import subprocess
import sys


RUST_LANES = frozenset(json.loads((Path(__file__).resolve().parents[2] /
    'src/quant_research/data/rust_order_lanes.json').read_bytes()))


def daily_release(base=None):
    base = base or Path(os.environ['LOCALAPPDATA']) / 'QuantResearch/BacktestEngineering'
    path = Path((base / 'active-release-four-lane.txt').read_text('utf-8-sig').strip()).resolve(strict=True)
    if path.parent != (base / 'releases').resolve() or not (path / 'qr-backtest.exe').is_file():
        raise ValueError('Daily four-lane Rust installation is missing')
    return path


def option(args, name):
    return args[args.index(name) + 1] if name in args else None


def plan_lane(release, args):
    from quant_research_backtest_service.protocol import PlanRegistry, ServiceError
    config = json.loads((release / 'config.json').read_bytes())
    registry = PlanRegistry(config['plans'], plan_dir=config.get('plan_dir'))
    try:
        return registry.get(option(args, '--trial-id'), option(args, '--definition-sha256'), 'research')['lane']
    except ServiceError as exc:
        if exc.status != 404:
            raise
    return None


def route(base, args):
    native = daily_release(base)
    legacy = Path((base / 'active-release.txt').read_text('utf-8-sig').strip())
    if args[0] == 'submit' and plan_lane(native, args) is None:
        lane = plan_lane(legacy, args)
        if lane in RUST_LANES:
            raise ValueError('Four-lane plan requires Rust order admission before submission')
        if lane:
            return legacy
    if args[0] in ('verify', 'status', 'result'):
        from quant_research.adapters.central import CentralStore
        from quant_research_backtest_service.jobs import MySQLJobs
        settings = json.loads((native / 'installation.json').read_bytes())
        jobs = MySQLJobs(CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root']),
                         settings['environment'])
        if not jobs.states('research', [args[1]]):
            return legacy
    return native


def research_submit(lane, task, trial, definition, key):
    from quant_research_backtest_service.protocol import PlanRegistry
    native = daily_release()
    config = json.loads((native / 'installation.json').read_bytes())
    plan = PlanRegistry([], plan_dir=native / 'plans').get(trial, definition, 'research')
    if (lane not in RUST_LANES or (plan['lane'], plan['task_id'], plan['build_sha256']) !=
            (lane, task, config['build_sha256']) or not plan['execution'].get('formation_contract')):
        raise ValueError('Rust order plan differs from active lane, task, build or formation contract')
    env = dict(os.environ, QR_BACKTEST_RELEASE_NAME=native.name, QR_BACKTEST_EXPECT_SUBMIT_BUILD=config['build_sha256'])
    env.pop('QR_BACKTEST_INSTANCE', None)
    reply = subprocess.check_output(['powershell', '-NoProfile', '-File', str(Path(__file__).with_name('client.ps1')),
        'submit', '--trial-id', trial, '--definition-sha256', definition, '--idempotency-key', key], env=env)
    return json.loads(reply)


if __name__ == '__main__':
    base, args = Path(sys.argv[1]), sys.argv[2:]
    if sys.argv[1] == 'research-submit':
        print(json.dumps(research_submit(*args)))
    elif args[0] == 'list-default':
        native = daily_release(base)
        old = Path((base / 'active-release.txt').read_text('utf-8-sig').strip())
        active = json.loads(subprocess.check_output([native / 'qr-backtest.exe', 'plans', native, *args[1:]]))
        history = json.loads(subprocess.check_output([sys.executable, '-s', '-B', Path(__file__).with_name('plans.py'),
                                                     old, *args[1:]]))
        for row in history:
            if row['lane'] in RUST_LANES:
                row['submission'] = 'historical_read_only'
        print(json.dumps(active + history))
    else:
        print(route(base, args))
