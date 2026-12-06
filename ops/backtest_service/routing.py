"""Select the daily Rust service, retaining other lanes and historical runs."""
import json
import os
from pathlib import Path
import subprocess
import sys


from quant_research_backtest_service.daily import RUST_LANES, client_token_path, daily_release, research_submit, request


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
    if args[0] == 'submit' and plan_lane(native, args) is None:
        legacy = Path((base / 'active-release.txt').read_text('utf-8-sig').strip())
        lane = plan_lane(legacy, args)
        if lane in RUST_LANES:
            raise ValueError('Four-lane plan requires Rust order admission before submission')
        if lane:
            return legacy
    return native


def read_default(base, action, run):
    from quant_research_backtest_service.protocol import ServiceError
    release = daily_release(base)
    try:
        return release, request(release, action, run_id=run)
    except ServiceError as exc:
        if (exc.status, exc.code) != (404, 'run_not_available'):
            raise
    legacy = Path((base / 'active-release.txt').read_text('utf-8-sig').strip())
    retired = base/'retired-python-queues.json'
    if retired.is_file():
        settings = json.loads((legacy/'installation.json').read_bytes())
        if settings['store_prefix'] in json.loads(retired.read_text('utf-8-sig')):
            if __package__:
                from .legacy_service import historical_read
            else:
                from legacy_service import historical_read
            return legacy, historical_read(legacy, action, run, token_file=client_token_path(settings))
    return legacy, request(legacy, action, run_id=run)


if __name__ == '__main__':
    clock_start = None
    if sys.argv[1] == '--clock-start':
        clock_start = sys.argv[2]
        del sys.argv[1:3]
    base, args = Path(sys.argv[1]), sys.argv[2:]
    if sys.argv[1] == 'research-submit':
        print(json.dumps(research_submit(*args)))
    elif sys.argv[1] == 'registered-submit':
        import argparse
        from quant_research.adapters.order_timing import submit_timed
        from quant_research_backtest_service.cli import configure, dispatch
        parser = argparse.ArgumentParser()
        configure(parser.add_subparsers(required=True))
        submission = parser.parse_args(['backtest', *args[1:]])
        print(json.dumps(submit_timed(Path(args[0]), submission, dispatch, clock_start)))
    elif args[0] in ('status', 'result') and len(args) == 2:
        print(json.dumps(read_default(base, args[0], args[1])[1]))
    elif args[0] == 'verify' and (len(args) == 4 or len(args) == 5 and args[4] == '--tables'):
        from argparse import Namespace
        from verify import verified_result
        release, response = read_default(base, 'result', args[1])
        print(json.dumps(verified_result(release, response, Namespace(run_id=args[1], trial_id=args[2],
                                                                     definition_sha256=args[3], tables=len(args)==5, clock_start=clock_start),
                                         live_settings=json.loads((release / "installation.json").read_bytes()))))
    elif args[0] in ('status', 'result', 'verify'):
        raise ValueError('Invalid read command arguments')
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
