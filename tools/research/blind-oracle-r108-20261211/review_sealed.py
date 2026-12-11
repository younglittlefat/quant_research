"""Reconcile a Root-released sealed campaign and its original V1/V2 accounts."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import time

from review_accounts import HELPER, LEDGERS, TARGETS, clean
from ops.backtest_service.admit_research_orders import store_for
from ops.backtest_service.service_client import ServiceClient
from quant_research.adapters.readback import FrozenReadback
from quant_research_backtest_service.daily import daily_release
from quant_research_blind_oracle.ledger import Ledger, identity


WINDOW = {'start': '2018-01-02', 'end': '2024-12-31', 'sessions': 1699}


def checked_bytes(store, ref):
    raw = store.resolve(ref['sha256']).read_bytes()
    if len(raw) != ref['bytes'] or sha256(raw).hexdigest() != ref['sha256']:
        raise ValueError('Sealed audit bytes do not match Root acceptance')
    return raw


def bind_audit(acceptance, audit, parents):
    cid = acceptance['campaign_id']
    route = cid[4].upper()
    if route not in ('A', 'B', 'D'):
        raise ValueError('Route not authorized')
    state = audit['campaign']
    if state['phase'] != 'sealed' or state['counts'] != acceptance['counts']:
        raise ValueError('Central audit is not the Root-sealed state')
    if state['finalists'] != [item['trial_id'] for item in acceptance['finalists']]:
        raise ValueError('Central finalist ordering differs from Root acceptance')
    config = state['config']
    if (config['base_policy'] != 'broad_liquid_20' or config['c5_baseline'] != 655
            or config['finalist_rank_by'] != 'excess_cagr_band'):
        raise ValueError('Frozen research contract differs')
    rows = audit['trials']
    if any(identity(row['spec']) != row['definition'] for row in rows):
        raise ValueError('Trial definition digest differs from its canonical full specification')
    v1 = [row for row in rows if row['vault'] == 'V1']
    v2 = [row for row in rows if row['vault'] == 'V2']
    if len(v1) != state['counts']['V1'] or len(v2) != state['counts']['V2']:
        raise ValueError('Trial counts differ')
    if len(v1) != len({row['definition'] for row in v1}) or len(v2) != len({row['definition'] for row in v2}):
        raise ValueError('Duplicate V1 or V2 definition')
    if any(row['status'] != 'done' or not row.get('receipt') for row in rows):
        raise ValueError('Root release expected completed receipts')
    indexed = {row['definition']: row for row in v1}
    for row in v2:
        original = indexed.get(row['definition'])
        if original is None or original['spec'] != row['spec']:
            raise ValueError('V2 is not an exact V1 replay')
    parent_id = acceptance.get('parent_control', acceptance.get('v1_control'))
    if len(v1) - 1 != acceptance.get('new_v1_definitions', acceptance.get('v1_new_definitions')):
        raise ValueError('New definition count differs from Root acceptance')
    parent, = [row for row in v1 if row['id'] == parent_id]
    parent_freeze = parents['D' if route == 'D' else 'A']
    if parent['definition'] != parent_freeze['definition'] or parent['spec'] != parent_freeze['spec']:
        raise ValueError('Parent does not match frozen exact parent specification')
    for item in acceptance['finalists']:
        match, = [row for row in v1 if row['id'] == item['trial_id']]
        if match['definition'] != item['definition']:
            raise ValueError('Finalist identity differs from Root acceptance')
        expected_kind = 'inherited_control' if item['trial_id'] == parent_id else 'candidate'
        if item['kind'] != expected_kind:
            raise ValueError('Finalist control classification differs from Root acceptance')
    passed = {row['definition'] for row in v2 if row.get('feedback') == {'threshold': 'pass'}}
    passed.difference_update(state.get('qualification_exclusions', {}))
    ranked = sorted((row for row in v1 if row['definition'] in passed),
                    key=lambda row: (-row['feedback']['metrics']['excess_cagr_band'][0],
                                     -row['feedback']['metrics']['excess_sharpe'][0],
                                     row['definition'], row['id']))
    if [row['id'] for row in ranked[:config['finalist_limit']]] != state['finalists']:
        raise ValueError('Central eligible ranking does not reproduce the sealed order')
    return parent, rows


def read_run(client, store, readback, row):
    run, artifact = row['receipt'].split('/')
    job = client.status(run)
    if job['state'] != 'succeeded':
        raise ValueError(f'Original job not succeeded: {run}')
    receipt = client.verify(run, job['trial_id'], job['definition_sha256'], tables=True, include_plan=True)
    if (receipt['run_id'] != run or receipt['artifact']['sha256'] != artifact
            or receipt['scope'] != 'engineering' or receipt['formation_authenticated'] is not True
            or receipt['verified_accounts'] != len(receipt['accounts'])):
        raise ValueError(f'Original receipt mismatch: {run}')
    plan = receipt['verified_plan']
    admission = json.loads(HELPER.resolved_bytes(store, plan['execution']['admission_ref']))
    strategy = json.loads(HELPER.resolved_bytes(store, admission['strategy_ref']))
    formation, targets = HELPER.read_frozen_targets(store, admission)
    HELPER.validate_strategy_formation(strategy, row, targets)
    expected_roles = {'candidate', 'base', 'neighbor'} if row['vault'] == 'V1' else {'candidate'}
    if set(targets) != expected_roles:
        raise ValueError(f'Unexpected target roles: {run}')
    accounts = {}
    for account in receipt['accounts']:
        role, scenario = account['role'], account['scenario']
        plan_account, = [a for a in plan['execution']['accounts'] if all(a[k] == account[k]
                          for k in ('role', 'scenario', 'cohort'))]
        check = HELPER.validate_target_input(store, role, scenario, plan_account['input_ref'],
                                             targets, formation['roles'])
        book = {}
        for name in LEDGERS:
            table, = [t for t in account['tables'] if t['name'] == name + '.parquet']
            book[name] = readback.local_table(table).to_pandas(use_threads=False)
        daily, _, _, _, summary = HELPER.read_book(book, WINDOW['start'])
        if summary['end'] != WINDOW['end'] or len(daily) != WINDOW['sessions'] or check['initial_cash_cny'] != 50000:
            raise ValueError(f'Account start, end or capital differs: {run}/{role}/{scenario}')
        orders = HELPER.order_events(book)
        filled = book['order_ledger'].loc[book['order_ledger'].filled_shares.ne(0)].copy()
        filled['notional'] = (filled.filled_shares * filled.execution_price).abs()
        summary['gross_turnover_sum'] = float((filled.groupby('trade_date').notional.sum()
                                               .reindex(daily.index, fill_value=0.0) / daily.nav_cny).sum())
        accounts[role + ':' + scenario] = {
            'ref': {'run_id': run, 'artifact_sha256': artifact, 'artifact_bytes': receipt['artifact']['bytes'],
                    'role': role, 'scenario': scenario, 'cohort': account['cohort'],
                    'computation_id': account['computation_id'], 'tables': [
                        {k: table[k] for k in ('name', 'sha256', 'bytes')} for table in account['tables']]},
            'summary': summary, 'target_check': check,
            '_daily': daily, '_targets': targets[role], '_weights': HELPER.account_weights(book, daily),
            '_orders': orders,
        }
    expected_accounts = ({'candidate:normal', 'candidate:cost', 'candidate:delay', 'base:normal', 'neighbor:normal'}
                         if row['vault'] == 'V1' else {'candidate:normal'})
    if set(accounts) != expected_accounts:
        raise ValueError(f'Original account matrix differs: {run}')
    return {'run_id': run, 'artifact': receipt['artifact'], 'job_trial_id': job['trial_id'],
            'job_definition_sha256': job['definition_sha256'], 'build_sha256': receipt['build_sha256'],
            'market_ref': admission['market_ref'], 'strategy_ref': admission['strategy_ref'],
            'formation_ref': admission['formation_ref'], 'accounts': accounts,
            '_targets': targets, '_strategy': strategy}


def pair(left, right, left_market, right_market):
    if left_market != right_market or not left['_daily'].index.equals(right['_daily'].index):
        raise ValueError('Comparator market or calendar differs')
    for key in ('initial_cash_cny', 'execution_lag', 'cost_bps', 'opening_clock'):
        if left['target_check'][key] != right['target_check'][key]:
            raise ValueError(f'Comparator execution differs: {key}')
    lt, rt = left['_targets'], right['_targets']
    if not lt.index.equals(rt.index):
        raise ValueError('Comparator target calendar differs')
    cols = sorted(set(lt.columns) | set(rt.columns))
    return {'target_distinctness': TARGETS.compare_target_frames(lt.reindex(columns=cols, fill_value=0),
                                                                 rt.reindex(columns=cols, fill_value=0)),
            'realized': HELPER.overlap(left['_weights'], right['_weights'], left['_orders'], right['_orders']),
            'cagr_delta': left['summary']['annual_return'] - right['summary']['annual_return'],
            'total_return_delta': left['summary']['total_return'] - right['summary']['total_return']}


def main(args):
    start, clock = datetime.now(timezone.utc).isoformat(), time.perf_counter()
    raw = args.acceptance.read_bytes()
    if sha256(raw).hexdigest() != args.acceptance_sha256:
        raise ValueError('Root acceptance bytes changed')
    acceptance = json.loads(raw)
    settings = json.loads((daily_release() / 'installation.json').read_bytes())
    store = store_for(settings)
    audit = json.loads(checked_bytes(store, acceptance['refs']['sealed_audit']))
    if Ledger(store).audit(acceptance['campaign_id']) != audit:
        raise ValueError('Current central audit differs from Root sealed snapshot')
    parents = json.loads(args.parents.read_bytes())
    parent, trials = bind_audit(acceptance, audit, parents)
    readback = FrozenReadback(lambda ref: ref['path'])
    runs, results = {}, []
    with ServiceClient() as client:
        for row in sorted(trials, key=lambda t: (t['vault'], t['id'])):
            run = row['receipt'].split('/')[0]
            if run not in runs:
                runs[run] = read_run(client, store, readback, row)
            result = runs[run]
            # A run can be shared by behavioral aliases; verify each frozen spec against its formed grid.
            HELPER.validate_strategy_formation(result['_strategy'], row, result['_targets'])
            results.append({'trial_id': row['id'], 'definition': row['definition'], 'vault': row['vault'],
                            'spec': row['spec'], 'feedback': row['feedback'], 'run_id': run})
            print(f"verified {row['vault']} {row['id']} {run}", flush=True)
    parent_run = runs[parent['receipt'].split('/')[0]]
    for item in results:
        run = runs[item['run_id']]
        item['accounts'] = run['accounts']
        if item['vault'] == 'V1':
            item['comparisons'] = {}
            for scenario in ('normal', 'cost', 'delay'):
                item['comparisons']['parent:' + scenario] = pair(
                    run['accounts']['candidate:' + scenario], parent_run['accounts']['candidate:' + scenario],
                    run['market_ref'], parent_run['market_ref'])
            item['comparisons']['base:normal'] = pair(run['accounts']['candidate:normal'],
                                                      run['accounts']['base:normal'], run['market_ref'], run['market_ref'])
    output = clean({'schema': 'qr-r108-sealed-original-review-v1', 'campaign_id': acceptance['campaign_id'],
                    'acceptance_sha256': args.acceptance_sha256, 'sealed_audit_ref': acceptance['refs']['sealed_audit'],
                    'parent_trial_id': parent['id'], 'finalists': acceptance['finalists'], 'window': WINDOW,
                    'started_at': start, 'completed_at': datetime.now(timezone.utc).isoformat(),
                    'wall_seconds': time.perf_counter() - clock, 'trial_count': len(results),
                    'unique_runs': len(runs), 'runs': runs, 'trials': results})
    raw_output = json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False).encode('utf-8') + b'\n'
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('xb') as stream:
        stream.write(raw_output)
    print(json.dumps({'output': str(args.output), 'sha256': sha256(raw_output).hexdigest(),
                      'bytes': len(raw_output), 'trials': len(results), 'runs': len(runs)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--acceptance', type=Path, required=True)
    parser.add_argument('--acceptance-sha256', required=True)
    parser.add_argument('--parents', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    main(parser.parse_args())
