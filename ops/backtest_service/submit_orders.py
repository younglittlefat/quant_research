"""Upload strategy orders and submit a lane-independent cash backtest."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from quant_research_backtest_service.protocol import canonical_bytes, parse_json


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, file, code, message, headers, newurl):
        return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--spec', required=True, type=Path)
    parser.add_argument('--idempotency-key', default=None)
    args = parser.parse_args()
    endpoint = os.environ.get('QR_BACKTEST_URL', 'http://127.0.0.1:8765')
    parsed = urlsplit(endpoint)
    if (parsed.scheme != 'http' or parsed.hostname not in ('127.0.0.1', 'localhost', '::1')
            or parsed.username or parsed.password or parsed.query or parsed.fragment):
        raise ValueError('Backtest service URL must be local')
    token = os.environ.get('QR_BACKTEST_TOKEN')
    if not token and os.environ.get('QR_BACKTEST_TOKEN_FILE'):
        token = Path(os.environ['QR_BACKTEST_TOKEN_FILE']).read_text(encoding='ascii').strip()
    if not isinstance(token, str) or re.fullmatch(r'[A-Za-z0-9_-]{32,256}', token) is None:
        raise ValueError('Backtest service token is unavailable')
    spec = parse_json(args.spec.read_bytes())
    if not isinstance(spec, dict) or set(spec) != {'trial_id', 'task_id', 'lane', 'accounts'}:
        raise ValueError('Specify trial_id, task_id, lane and accounts')
    if not isinstance(spec['accounts'], list) or not spec['accounts']:
        raise ValueError('At least one account is required')
    opener = build_opener(ProxyHandler({}), NoRedirect())

    def post(path, value):
        raw = canonical_bytes(value)
        req = Request(endpoint.rstrip('/') + path, data=raw,
                      headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
        with opener.open(req, timeout=90) as response:
            return json.load(response)

    bindings = []
    inputs = {}
    input_names = {}
    input_paths = {}
    legacy_paths = {}
    for account in spec['accounts']:
        required = {'role', 'cohort', 'scenario', 'input_file', 'orders'}
        if not isinstance(account, dict) or not required <= set(account) <= required | {'input_sha256', 'legacy_file', 'legacy_sha256'}:
            raise ValueError('Each account requires role, cohort, scenario, input_file and orders')
        if 'legacy_sha256' in account and 'legacy_file' not in account:
            raise ValueError('legacy_sha256 requires legacy_file')
        if not isinstance(account['orders'], list):
            raise ValueError('Orders must be a list')
        if not isinstance(account['input_file'], str) or not account['input_file']:
            raise ValueError('input_file must be a path')
        input_path = (args.spec.parent / account['input_file']).resolve()
        if input_path not in input_paths:
            raw = input_path.read_bytes()
            content = parse_json(raw)
            digest = sha256(canonical_bytes(content)).hexdigest()
            if digest not in input_names:
                name = f'input{len(inputs)}'
                input_names[digest] = name
                inputs[name] = content
            input_paths[input_path] = (input_names[digest], sha256(raw).hexdigest())
        if 'input_sha256' in account and account['input_sha256'] != input_paths[input_path][1]:
            raise ValueError('input_file differs from the frozen input_sha256')
        binding = {key: account[key] for key in ('role', 'cohort', 'scenario')}
        binding.update({'input_id': input_paths[input_path][0], 'orders': account['orders']})
        if 'legacy_file' in account:
            if not isinstance(account['legacy_file'], str) or not account['legacy_file']:
                raise ValueError('legacy_file must be a path')
            path = (args.spec.parent / account['legacy_file']).resolve()
            if path not in legacy_paths:
                raw = path.read_bytes()
                legacy_paths[path] = (parse_json(raw), sha256(raw).hexdigest())
            if 'legacy_sha256' in account and account['legacy_sha256'] != legacy_paths[path][1]:
                raise ValueError('legacy_file differs from the frozen legacy_sha256')
            binding['legacy'] = legacy_paths[path][0]
        bindings.append(binding)
    plan = post('/order-plans', {key: spec[key] for key in ('trial_id', 'task_id', 'lane')}
                | {'inputs': inputs, 'accounts': bindings})
    default_key = 'orders-' + sha256(canonical_bytes([plan['trial_id'], plan['definition_sha256'], spec['task_id']])).hexdigest()
    result = post('/runs', {'trial_id': plan['trial_id'], 'definition_sha256': plan['definition_sha256'],
                            'idempotency_key': args.idempotency_key or default_key})
    print(json.dumps({**result, 'trial_id': plan['trial_id'], 'definition_sha256': plan['definition_sha256']}, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except HTTPError as exc:
        try:
            message = json.load(exc).get('error', 'service_http_error')
        except (ValueError, OSError):
            message = 'service_http_error'
        print(f'Backtest service rejected the order submission: {message}', file=sys.stderr)
        sys.exit(1)
    except (OSError, ValueError, URLError) as exc:
        print(f'Order submission failed: {exc}', file=sys.stderr)
        sys.exit(1)
