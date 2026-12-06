"""HTTP client and protected service-host commands."""

from pathlib import Path
import logging
import os
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .protocol import (PlanRegistry, ServiceError, canonical_bytes, exact_fields, parse_json, require, run_id_valid,
                       submission, token)


def configure(sub):
    backtest = sub.add_parser('backtest', help='Submit approved runs and query their service receipts')
    actions = backtest.add_subparsers(dest='action', required=True)
    for action in ('submit', 'status', 'result', 'prepare-dividend'):
        command = actions.add_parser(action)
        command.add_argument('--url', default=os.environ.get('QR_BACKTEST_URL'))
        if action == 'submit':
            command.add_argument('--trial-id', required=True)
            command.add_argument('--definition-sha256', required=True)
            command.add_argument('--idempotency-key', required=True)
        elif action == 'prepare-dividend':
            command.add_argument('--definition', required=True, type=Path)
        else:
            command.add_argument('run_id')
    for action in ('initialize', 'serve', 'worker', 'retry'):
        command = actions.add_parser(action, help='Protected operator command on the service host')
        command.add_argument('--config', type=Path, required=True)
        if action == 'serve':
            command.add_argument('--port', type=int, default=8765)
        if action == 'worker':
            command.add_argument('--work-root', type=Path, required=True)
            command.add_argument('--key-id', required=True)
            command.add_argument('--private-key-file', type=Path, required=True)
            command.add_argument('--once', action='store_true')
        if action == 'retry':
            command.add_argument('run_id')
    actions.add_parser('build-id', help='Hash the source and package data of this service installation')


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _client(args, *, token_file=None):
    if args.url is None:
        client = Path(__file__).resolve().parents[2] / 'ops/backtest_service/client.ps1'
        base = Path(os.environ.get('LOCALAPPDATA', '.')) / 'QuantResearch/BacktestEngineering'
        if os.name == 'nt' and client.is_file() and (base / 'active-release-four-lane.txt').is_file():
            import subprocess
            argv = [args.action]
            if args.action == 'submit':
                argv.extend(['--trial-id', args.trial_id, '--definition-sha256', args.definition_sha256,
                             '--idempotency-key', args.idempotency_key])
            elif args.action == 'prepare-dividend':
                argv.extend(['--definition', str(args.definition)])
            else:
                argv.append(args.run_id)
            return parse_json(subprocess.check_output(['powershell', '-NoProfile', '-File', str(client), *argv]))
        args.url = 'http://127.0.0.1:8765'
    auth = os.environ.get('QR_BACKTEST_TOKEN')
    token_file = token_file or os.environ.get('QR_BACKTEST_TOKEN_FILE')
    if not auth and token_file:
        try:
            auth = Path(token_file).read_text(encoding='ascii').strip()
        except (OSError, UnicodeError) as exc:
            raise ServiceError('token_file_unavailable', 401) from exc
    require(isinstance(auth, str) and re.fullmatch(r'[A-Za-z0-9_-]{32,256}', auth) is not None,
            'invalid_service_token', 401)
    endpoint = urlsplit(args.url)
    require(endpoint.hostname and not (endpoint.username or endpoint.password or endpoint.query or endpoint.fragment)
            and (endpoint.scheme == 'https' or (endpoint.scheme == 'http' and endpoint.hostname in ('127.0.0.1', '::1', 'localhost'))),
            'invalid_service_url')
    route, data = '/runs', None
    if args.action == 'submit':
        data = canonical_bytes(submission(dict(trial_id=args.trial_id, definition_sha256=args.definition_sha256,
                                               idempotency_key=args.idempotency_key)))
    elif args.action == 'prepare-dividend':
        route = '/dividend-plans'
        try:
            with args.definition.open('rb') as stream:
                data = stream.read(8193)
        except OSError as exc:
            raise ServiceError('dividend_definition_unavailable') from exc
        require(0 < len(data) <= 8192, 'invalid_dividend_definition_size')
    else:
        require(run_id_valid(args.run_id), 'invalid_run_id')
        route += '/' + args.run_id + ('/result' if args.action == 'result' else '')
    req = Request(args.url.rstrip('/') + route, data=data,
                  headers={'Authorization': 'Bearer ' + auth, 'Content-Type': 'application/json'})
    try:
        # Submission includes server-side preflight of the full frozen account matrix.
        with build_opener(_NoRedirect()).open(req, timeout=600 if args.action == 'submit' else 60) as response:
            return parse_json(response.read())
    except HTTPError as exc:
        try:
            body = parse_json(exc.read(8192))
            error = body.get('error') if isinstance(body, dict) else None
        except ServiceError:
            error = None
        raise ServiceError(error if token(error) else 'service_http_error', exc.code) from exc
    except (URLError, TimeoutError) as exc:
        raise ServiceError('service_unavailable', 503) from exc


def dispatch(args):
    if args.action in ('submit', 'status', 'result', 'prepare-dividend'):
        return _client(args)
    if args.action == 'build-id':
        from .worker import runtime_build_sha256
        return {'build_sha256': runtime_build_sha256()}
    from quant_research.adapters.central import CentralStore
    from .api import BacktestAPI, serve
    from .jobs import MySQLJobs
    settings = parse_json(args.config.read_bytes())
    keys = ('schema', 'environment', 'store_prefix', 'plans', 'tokens')
    optional = tuple(key for key in ('plan_dir', 'dividend_prepare') if isinstance(settings, dict) and key in settings)
    exact_fields(settings, (*keys, *optional), 'invalid_service_settings')
    require(settings['schema'] == 'qr-backtest-service-v1', 'invalid_service_settings')
    require(os.environ.get('QR_STORAGE_BACKEND') != 'offline', 'service_requires_central_storage')
    archive = CentralStore(prefix=settings['store_prefix'])
    jobs = MySQLJobs(archive, settings['environment'])
    registry = PlanRegistry(settings['plans'], plan_dir=settings.get('plan_dir'))
    if args.action == 'initialize':
        jobs.initialize()
        return {'environment': jobs.environment, 'tables': [jobs.job_table, jobs.event_table]}
    if args.action == 'retry':
        require(run_id_valid(args.run_id), 'invalid_run_id')
        return BacktestAPI._status(jobs.retry(args.run_id))
    if args.action == 'serve':
        require(0 < args.port <= 65535, 'invalid_service_port')
        lanes_file = Path(__file__).resolve().parents[1] / 'quant_research/data/rust_order_lanes.json'
        serve(BacktestAPI(jobs, registry, settings['tokens'], retired_lanes=parse_json(lanes_file.read_bytes())),
              args.port)
        return None
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from quant_research.adapters import placement
    from .worker import Worker, runtime_build_sha256
    try:
        raw_key = bytes.fromhex(args.private_key_file.read_text(encoding='ascii').strip())
        signer = Ed25519PrivateKey.from_private_bytes(raw_key)
    except (UnicodeError, ValueError) as exc:
        raise ServiceError('invalid_worker_signing_key') from exc
    worker = Worker(jobs, registry, archive, work_root=args.work_root, build_sha256=runtime_build_sha256(),
                    key_id=args.key_id, signing_key=signer, compute_placement=placement.apply())
    if args.once:
        job = worker.step()
        return BacktestAPI._status(job) if job else {'state': 'idle'}
    while True:
        try:
            if worker.step() is not None:
                continue
        except Exception:
            logging.exception('Backtest queue or archive is temporarily unavailable')
        time.sleep(2)
