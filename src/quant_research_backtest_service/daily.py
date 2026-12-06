"""Locate and call the installed daily service from a research client."""
import json
import os
from argparse import Namespace
from pathlib import Path

RUST_LANES = frozenset(json.loads((Path(__file__).resolve().parents[1] /
    'quant_research/data/rust_order_lanes.json').read_bytes()))


def daily_release(base=None):
    base = base or Path(os.environ['LOCALAPPDATA']) / 'QuantResearch/BacktestEngineering'
    path = Path((base / 'active-release-four-lane.txt').read_text('utf-8-sig').strip()).resolve(strict=True)
    if path.parent != (base / 'releases').resolve() or not (path / 'qr-backtest.exe').is_file():
        raise ValueError('Daily four-lane Rust installation is missing')
    return path


def client_token_path(settings):
    if 'client_token_file' in settings:
        token_file = Path(settings['client_token_file'])
        if not token_file.is_absolute():
            raise ValueError('Installed client token file requires an absolute path')
    else:
        token_file = Path(settings['key_file']).with_name('client.token')
    return token_file


def request(release, action, **params):
    from .cli import _client
    settings = json.loads((release / 'installation.json').read_bytes())
    return _client(Namespace(action=action, url=f"http://127.0.0.1:{settings['port']}", **params),
                   token_file=client_token_path(settings))


def research_submit(lane, task, trial, definition, key):
    from quant_research.adapters.order_timing import stage, task_timer, link_job
    timer = task_timer(task, lane, trial)
    with stage(timer, 'order_submit'):
        native, job = _submit(lane, task, trial, definition, key)
        link_job(timer, native, job['run_id'])
        return job


def _submit(lane, task, trial, definition, key):
    from quant_research_backtest_service.protocol import PlanRegistry
    native = daily_release()
    config = json.loads((native / 'installation.json').read_bytes())
    plan = PlanRegistry([], plan_dir=native / 'plans').get(trial, definition, 'research')
    if (lane not in RUST_LANES or (plan['lane'], plan['task_id'], plan['build_sha256']) !=
            (lane, task, config['build_sha256']) or not plan['execution'].get('formation_contract')):
        raise ValueError('Rust order plan differs from active lane, task, build or formation contract')
    return native, request(native, 'submit', trial_id=trial, definition_sha256=definition, idempotency_key=key)
