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
    parser.add_argument('--prepare-only', action='store_true', help='Register the immutable order plan before queuing an account')
    parser.add_argument('--clock-release', type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--clock-start', help=argparse.SUPPRESS)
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
    validate_spec(spec)
    from contextlib import nullcontext
    register_clock, submit_clock = nullcontext(), nullcontext()
    release = args.clock_release
    if release:
        from quant_research.adapters.order_timing import task_timer, link_job, stage, client_setup
        timer = task_timer(spec['task_id'], spec['lane'], spec['trial_id'])
        client_setup(timer, 'order_register_setup', args.clock_start)
        register_clock, submit_clock = stage(timer, 'order_register'), stage(timer, 'order_submit')
    with register_clock:
        plan = register(endpoint, token, spec, args.spec)
    if args.prepare_only:
        print(json.dumps(plan, ensure_ascii=False))
        return
    default_key = 'orders-' + sha256(canonical_bytes([plan['trial_id'], plan['definition_sha256'], spec['task_id']])).hexdigest()
    with submit_clock:
        result = post(endpoint, token, '/runs', {'trial_id': plan['trial_id'], 'definition_sha256': plan['definition_sha256'],
                            'idempotency_key': args.idempotency_key or default_key}, timeout=600 if 'admission_sha256' in spec else 90)
        if release:
            link_job(timer, release, result['run_id'])
    print(json.dumps({**result, 'trial_id': plan['trial_id'], 'definition_sha256': plan['definition_sha256']}, ensure_ascii=False))


def register(endpoint, token, spec, spec_path):
    return post(endpoint, token, '/order-plans', plan_request(spec, spec_path),
                timeout=600 if 'admission_sha256' in spec else 90)


def validate_spec(spec):
    required = {'trial_id', 'task_id', 'lane', 'accounts'}
    if not isinstance(spec, dict) or not required <= set(spec) <= required | {'admission_sha256', 'use_admitted_inputs', 'opening_clock'}:
        raise ValueError('Specify trial_id, task_id, lane and accounts')


def plan_request(spec, spec_path):
    """Build the Rust wire request from a frozen client spec and its relative files."""
    admission = {}
    if 'admission_sha256' in spec:
        digest = spec['admission_sha256']
        if not isinstance(digest, str) or re.fullmatch(r'[a-f0-9]{64}', digest) is None:
            raise ValueError('Invalid operator admission SHA-256')
        admission = {'admission_sha256': digest}
    if not isinstance(spec['accounts'], list) or not spec['accounts']:
        raise ValueError('At least one account is required')
    use_admitted_inputs = spec.get('use_admitted_inputs', False)
    if type(use_admitted_inputs) is not bool or use_admitted_inputs and not admission:
        raise ValueError('use_admitted_inputs requires an operator admission')
    clock = spec.get("opening_clock")
    if "opening_clock" in spec and clock not in ("legacy_v1", "pre_open_v2"):
        raise ValueError("Unknown opening clock")
    if clock and use_admitted_inputs:
        raise ValueError("Select opening_clock in the frozen account before admission")
    bindings = []
    inputs = {}
    input_names = {}
    input_paths = {}
    legacy_paths = {}
    for account in spec['accounts']:
        if use_admitted_inputs and isinstance(account, dict) and 'orders_ref' in account:
            fields = {'role', 'cohort', 'scenario', 'input_sha256', 'orders_ref'}
            ref = account['orders_ref']
            if (set(account) != fields or not isinstance(ref, dict) or set(ref) != {'bytes', 'sha256'}
                    or type(ref['bytes']) is not int or ref['bytes'] <= 0
                    or not re.fullmatch(r'[0-9a-f]{64}', str(ref['sha256']))
                    or not re.fullmatch(r'[0-9a-f]{64}', str(account['input_sha256']))):
                raise ValueError('Invalid admitted order reference')
            bindings.append(account)
            continue
        required = {'role', 'cohort', 'scenario', 'input_file', 'orders'}
        if not isinstance(account, dict) or not required <= set(account) <= required | {'input_sha256', 'legacy_file', 'legacy_sha256', 'account_identity'}:
            raise ValueError('Each account requires role, cohort, scenario, input_file and orders')
        if 'legacy_sha256' in account and 'legacy_file' not in account:
            raise ValueError('legacy_sha256 requires legacy_file')
        if not isinstance(account['orders'], list):
            raise ValueError('Orders must be a list')
        if use_admitted_inputs:
            if re.fullmatch(r'[a-f0-9]{64}', str(account.get('input_sha256', ''))) is None:
                raise ValueError('Admitted inputs require input_sha256')
            bindings.append({key: account[key] for key in ('role', 'cohort', 'scenario', 'input_sha256', 'orders')})
            continue
        if not isinstance(account['input_file'], str) or not account['input_file']:
            raise ValueError('input_file must be a path')
        input_path = (spec_path.parent / account['input_file']).resolve()
        if input_path not in input_paths:
            raw = input_path.read_bytes()
            content = parse_json(raw)
            clock_added = False
            if clock:
                if content.get("schema") not in (None, "qr-stock-formed-orders-v1", "qr-etf-orders-v1", "qr-etf-formed-orders-v1"):
                    raise ValueError("Unsupported account schema for opening clock")
                body = content.get("account", content)
                if body.get("opening_clock", clock) != clock:
                    raise ValueError("Opening clock differs from the account")
                if clock == "pre_open_v2" and "opening_clock" not in body:
                    body["opening_clock"] = clock
                    clock_added = True
            digest = sha256(canonical_bytes(content)).hexdigest()
            if digest not in input_names:
                name = f'input{len(inputs)}'
                input_names[digest] = name
                inputs[name] = content
            input_paths[input_path] = (input_names[digest], sha256(raw).hexdigest(), clock_added)
        if input_paths[input_path][2] and (admission or 'input_sha256' in account):
            raise ValueError("Set opening_clock before freezing input_sha256")
        if 'input_sha256' in account and account['input_sha256'] != input_paths[input_path][1]:
            raise ValueError('input_file differs from the frozen input_sha256')
        binding = {key: account[key] for key in ('role', 'cohort', 'scenario')}
        binding.update({'input_id': input_paths[input_path][0], 'orders': account['orders']})
        if 'account_identity' in account:
            binding['account_identity'] = account['account_identity']
        if 'legacy_file' in account:
            if not isinstance(account['legacy_file'], str) or not account['legacy_file']:
                raise ValueError('legacy_file must be a path')
            path = (spec_path.parent / account['legacy_file']).resolve()
            if path not in legacy_paths:
                raw = path.read_bytes()
                legacy_paths[path] = (parse_json(raw), sha256(raw).hexdigest())
            if 'legacy_sha256' in account and account['legacy_sha256'] != legacy_paths[path][1]:
                raise ValueError('legacy_file differs from the frozen legacy_sha256')
            binding['legacy'] = legacy_paths[path][0]
        bindings.append(binding)
    plan_request = {key: spec[key] for key in ('trial_id', 'task_id', 'lane')} | {'accounts': bindings} | admission
    if not use_admitted_inputs:
        plan_request['inputs'] = inputs
    return plan_request


def post(endpoint, token, path, value, *, timeout):
    opener = build_opener(ProxyHandler({}), NoRedirect())
    raw = canonical_bytes(value)
    req = Request(endpoint.rstrip('/') + path, data=raw,
                  headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
    with opener.open(req, timeout=timeout) as response:
        return json.load(response)

if __name__ == '__main__':
    try:
        main()
    except HTTPError as exc:
        try:
            receipt = json.load(exc)
            message = (json.dumps(receipt, ensure_ascii=False) if 'formation_authenticated' in receipt
                       else receipt.get('error', 'service_http_error'))
        except (ValueError, OSError):
            message = 'service_http_error'
        print(f'Backtest service rejected the order submission: {message}', file=sys.stderr)
        sys.exit(1)
    except (OSError, ValueError, URLError) as exc:
        print(f'Order submission failed: {exc}', file=sys.stderr)
        sys.exit(1)
