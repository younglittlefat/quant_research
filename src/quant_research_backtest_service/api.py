"""Authenticated loopback intake for a separately hosted backtest worker."""

from hashlib import sha256
from hmac import compare_digest
from http.server import BaseHTTPRequestHandler, HTTPServer
import logging
import re
from urllib.parse import urlsplit

from quant_research.core.experiment import canonical_hash
from .protocol import ServiceError, canonical_bytes, digest, parse_json, require, run_id_valid, submission, token


logger = logging.getLogger(__name__)


class BacktestAPI:
    def __init__(self, jobs, registry, token_hashes, *, prepare_dividend=None, retired_lanes=()):
        require(isinstance(token_hashes, dict) and token_hashes and all(token(name) and digest(value)
                for name, value in token_hashes.items()) and len(set(token_hashes.values())) == len(token_hashes),
                'invalid_authentication_settings')
        self.jobs = jobs
        self.registry = registry
        self.token_hashes = dict(token_hashes)
        self.prepare_dividend = prepare_dividend
        self.retired_lanes = frozenset(retired_lanes)

    def authenticate(self, authorization):
        require(isinstance(authorization, str) and re.fullmatch(r'Bearer [A-Za-z0-9_-]{32,256}', authorization)
                is not None, 'authentication_required', 401)
        value = sha256(authorization[7:].encode('ascii')).hexdigest()
        matches = [principal for principal, expected in self.token_hashes.items() if compare_digest(value, expected)]
        require(bool(matches), 'authentication_required', 401)
        return matches[0]

    @staticmethod
    def _status(job):
        return {key: job[key] for key in ('run_id', 'trial_id', 'definition_sha256', 'state', 'created_at',
                                         'updated_at', 'exposed_at')} | {
            'failure': job['failure'] if job['disclosure'] == 'owner' else ('execution_failed' if job['failure'] else None)}

    def dispatch(self, method, target, authorization, raw_body=b''):
        principal = self.authenticate(authorization)
        endpoint = urlsplit(target)
        require(not (endpoint.query or endpoint.fragment or endpoint.netloc or endpoint.scheme), 'run_not_available', 404)
        if endpoint.path == '/dividend-plans' and method == 'POST':
            require(self.prepare_dividend is not None, 'run_not_available', 404)
            return 200, self.prepare_dividend(raw_body, principal)
        if endpoint.path == '/runs' and method == 'POST':
            body = submission(parse_json(raw_body))
            existing = self.jobs.find_submission(principal, body['idempotency_key'])
            if existing is not None:
                require(existing['request_sha256'] == canonical_hash(body), 'idempotency_conflict', 409)
                return 200, self._status(existing)
            plan = self.registry.get(body['trial_id'], body['definition_sha256'], principal)
            require(plan['lane'] not in self.retired_lanes, 'lane_uses_rust_orders', 409)
            job, created = self.jobs.submit(principal, body, canonical_hash(plan), plan['disclosure'])
            return (202 if created else 200), self._status(job)
        parts = endpoint.path.split('/')
        require(method == 'GET' and len(parts) in (3, 4) and parts[:2] == ['', 'runs']
                and run_id_valid(parts[2]), 'run_not_available', 404)
        run_id = parts[2]
        if len(parts) == 4:
            require(parts[3] == 'result', 'run_not_available', 404)
            return 200, self.jobs.result_for(run_id, principal)
        job = self.jobs.get(run_id)
        require(job is not None and job['principal'] == principal, 'run_not_available', 404)
        return 200, self._status(job)


def serve(api, port):
    """Local origin for a protected reverse proxy. The worker runs independently."""
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(10)
            super().setup()

        def _response(self, status, payload):
            body = canonical_bytes(payload)
            self.send_response(status)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            if status == 401:
                self.send_header('WWW-Authenticate', 'Bearer')
            self.end_headers()
            self.wfile.write(body)

        def _handle(self):
            try:
                authorization = self.headers.get_all('Authorization') or []
                require(len(authorization) == 1, 'authentication_required', 401)
                body = b''
                if self.command == 'POST':
                    require(self.headers.get('Transfer-Encoding') is None, 'unsupported_transfer_encoding')
                    lengths = self.headers.get_all('Content-Length') or []
                    require(len(lengths) == 1 and re.fullmatch(r'\d{1,5}', lengths[0]) is not None,
                            'invalid_request_size')
                    length = int(lengths[0])
                    require(length <= 8192, 'request_too_large', 413)
                    require(self.headers.get_content_type() == 'application/json', 'json_required', 415)
                    body = self.rfile.read(length)
                    require(len(body) == length, 'incomplete_request')
                status, response = api.dispatch(self.command, self.path, authorization[0], body)
            except ServiceError as exc:
                status, response = exc.status, {'error': exc.code}
            except OSError as exc:
                logger.warning('Backtest request interrupted (%s)', type(exc).__name__)
                status, response = 503, {'error': 'service_unavailable'}
            except Exception:
                logger.exception('Backtest request failed')
                status, response = 503, {'error': 'service_unavailable'}
            self._response(status, response)

        do_GET = _handle
        do_POST = _handle

        def log_message(self, format, *args):
            # Avoid storing untrusted request lines and query values in operator logs.
            return

    with HTTPServer(('127.0.0.1', port), Handler) as server:
        server.serve_forever()
