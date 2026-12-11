"""Review Root-released, already completed R108 accounts without submitting jobs."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
for path in (ROOT, ROOT / 'src'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import numpy as np

from ops.backtest_service.admit_research_orders import store_for
from ops.backtest_service.service_client import ServiceClient
from quant_research.adapters.readback import FrozenReadback
from quant_research_backtest_service.daily import daily_release


def load_helper(name):
    path = ROOT / 'tools/research/blind-oracle-r107-20261211' / name
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


HELPER = load_helper('review_a_accounts.py')
TARGETS = load_helper('review_b_accounts.py')
LEDGERS = HELPER.LEDGERS


def checked_json(path, digest):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f'Handoff SHA mismatch: {path}')
    return json.loads(raw)


def validate_handoff(handoff):
    if handoff['schema'] != 'qr-r108-account-review-handoff-v1' or handoff['release'] != 'root-authorized':
        raise ValueError('Root-authorized R108 handoff required')
    if handoff['base_policy'] != 'broad_liquid_20' or handoff['initial_cash_cny'] != 50000:
        raise ValueError('Frozen Base or starting capital differs')
    seen = set()
    for item in handoff['candidates']:
        window = item['window']
        key = (item['campaign_id'], item['trial_id'], window['start'], window['end'])
        if key in seen:
            raise ValueError(f'Duplicate candidate window: {key}')
        seen.add(key)
        if item['exposure_class'] != 'contaminated_retest':
            raise ValueError(f'Historical exposure incorrectly classified: {key}')
        if set(item['accounts']) != {'candidate', 'parent', 'base'}:
            raise ValueError(f'Candidate, exact parent and Base identities required: {key}')
        if set(item['accounts']['candidate']) != {'normal', 'cost', 'delay'}:
            raise ValueError(f'Explicit candidate scenarios required, including unavailable: {key}')
        if item['accounts']['candidate']['normal'] is None:
            raise ValueError(f'Successful candidate normal account required: {key}')
        for accounts in item['accounts'].values():
            if set(accounts) != {'normal', 'cost', 'delay'}:
                raise ValueError(f'Explicit matching scenario identities required: {key}')
    return handoff


def read_source(client, store, readback, source, window, cache):
    run = source['run_id']
    if run not in cache:
        job = client.status(run)
        if job['state'] != 'succeeded':
            raise ValueError(f'Original job is not succeeded: {run}')
        receipt = client.verify(run, job['trial_id'], job['definition_sha256'], tables=True, include_plan=True)
        if (receipt['run_id'] != run or receipt['scope'] != 'engineering'
                or receipt['formation_authenticated'] is not True
                or receipt['verified_accounts'] != len(receipt['accounts'])):
            raise ValueError(f'Incomplete or unauthenticated receipt: {run}')
        admission = json.loads(HELPER.resolved_bytes(store, receipt['verified_plan']['execution']['admission_ref']))
        formation, frames = HELPER.read_frozen_targets(store, admission)
        cache[run] = (receipt, admission, formation, frames)
    receipt, admission, formation, frames = cache[run]
    if receipt['artifact']['sha256'] != source['artifact_sha256']:
        raise ValueError(f'Artifact differs from locked identity: {run}')
    account, = [a for a in receipt['accounts'] if all(a[k] == source[k]
                for k in ('role', 'scenario', 'cohort', 'computation_id'))]
    plan_account, = [a for a in receipt['verified_plan']['execution']['accounts']
                     if all(a[k] == account[k] for k in ('role', 'scenario', 'cohort'))]
    target_check = HELPER.validate_target_input(store, account['role'], account['scenario'],
                                               plan_account['input_ref'], frames, formation['roles'])
    book = {}
    for name in LEDGERS:
        table, = [t for t in account['tables'] if t['name'] == name + '.parquet']
        book[name] = readback.local_table(table).to_pandas(use_threads=False)
    daily, _, _, _, stats = HELPER.read_book(book, window['start'])
    if stats['end'] != window['end'] or len(daily) != window['sessions']:
        raise ValueError(f'Account window differs: {run}/{account["role"]}')
    if target_check['initial_cash_cny'] != 50000:
        raise ValueError(f'Account starting capital differs: {run}')
    filled = book['order_ledger'].loc[book['order_ledger'].filled_shares.ne(0)].copy()
    filled['notional'] = (filled.filled_shares * filled.execution_price).abs()
    daily_notional = filled.groupby('trade_date').notional.sum().reindex(daily.index, fill_value=0.0)
    stats['gross_turnover_sum'] = float((daily_notional / daily.nav_cny).sum())
    return {
        'ref': {**source, 'artifact_bytes': receipt['artifact']['bytes'], 'scope': receipt['scope'],
                'formation_authenticated': True, 'build_sha256': receipt['build_sha256'],
                'tables': [{k: t[k] for k in ('name', 'sha256', 'bytes')} for t in account['tables']]},
        'market_ref': admission['market_ref'], 'target_check': target_check, 'summary': stats,
        '_daily': daily, '_targets': frames[account['role']],
        '_weights': HELPER.account_weights(book, daily), '_orders': HELPER.order_events(book),
    }


def compare(left, right):
    if not left['_daily'].index.equals(right['_daily'].index):
        raise ValueError('Candidate and comparator calendars differ')
    if left['market_ref'] != right['market_ref']:
        raise ValueError('Candidate and comparator market identities differ')
    for key in ('initial_cash_cny', 'execution_lag', 'cost_bps', 'opening_clock'):
        if left['target_check'][key] != right['target_check'][key]:
            raise ValueError(f'Candidate and comparator execution differs: {key}')
    left_targets, right_targets = left['_targets'], right['_targets']
    if not left_targets.index.equals(right_targets.index):
        raise ValueError('Candidate and comparator target calendars differ')
    columns = sorted(set(left_targets.columns) | set(right_targets.columns))
    left_targets = left_targets.reindex(columns=columns, fill_value=0.0)
    right_targets = right_targets.reindex(columns=columns, fill_value=0.0)
    return {
        'target_distinctness': TARGETS.compare_target_frames(left_targets, right_targets),
        'realized_holdings_and_orders': HELPER.overlap(left['_weights'], right['_weights'],
                                                       left['_orders'], right['_orders']),
        'candidate_minus_control_cagr': left['summary']['annual_return'] - right['summary']['annual_return'],
    }


def clean(value):
    if isinstance(value, dict):
        return {str(key): clean(item) for key, item in value.items()
                if not (isinstance(key, str) and key.startswith('_'))}
    if isinstance(value, list):
        return [clean(item) for item in value]
    if isinstance(value, (float, np.floating)) and not np.isfinite(value):
        return None
    if isinstance(value, np.generic):
        return value.item()
    return value


def main(args):
    started = datetime.now(timezone.utc).isoformat()
    clock = time.perf_counter()
    handoff = validate_handoff(checked_json(args.handoff, args.handoff_sha256))
    settings = json.loads((daily_release() / 'installation.json').read_bytes())
    store = store_for(settings)
    readback = FrozenReadback(lambda ref: ref['path'])
    cache = {}
    results = []
    with ServiceClient(daily_release()) as client:
        for candidate in handoff['candidates']:
            accounts = {}
            for role, scenarios in candidate['accounts'].items():
                accounts[role] = {}
                for scenario, source in scenarios.items():
                    if source is None:
                        accounts[role][scenario] = None
                    else:
                        if source['scenario'] != scenario:
                            raise ValueError('Handoff scenario identity differs')
                        accounts[role][scenario] = read_source(client, store, readback, source,
                                                               candidate['window'], cache)
            comparisons = {}
            for role in ('parent', 'base'):
                comparisons[role] = {}
                for scenario in ('normal', 'cost', 'delay'):
                    left, right = accounts['candidate'][scenario], accounts[role][scenario]
                    comparisons[role][scenario] = (compare(left, right) if left and right else None)
            results.append({'identity': {k: v for k, v in candidate.items() if k != 'accounts'},
                            'accounts': accounts, 'comparisons': comparisons})
    output = clean({'schema': 'qr-r108-account-review-v1', 'handoff_sha256': args.handoff_sha256,
                    'started_at': started, 'completed_at': datetime.now(timezone.utc).isoformat(),
                    'wall_seconds': time.perf_counter() - clock, 'verified_unique_runs': len(cache),
                    'candidate_windows': len(results), 'results': results})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False).encode('utf-8') + b'\n'
    if args.output.exists() and args.output.read_bytes() != raw:
        raise ValueError(f'Refusing to overwrite existing review: {args.output}')
    args.output.write_bytes(raw)
    print(json.dumps({'output': str(args.output), 'sha256': sha256(raw).hexdigest(),
                      'bytes': len(raw), 'verified_unique_runs': len(cache)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--handoff', type=Path, required=True)
    parser.add_argument('--handoff-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    main(parser.parse_args())
