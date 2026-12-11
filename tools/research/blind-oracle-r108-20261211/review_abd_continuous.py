"""Reconcile the locked independent continuous accounts and exact parent controls."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import time

from review_accounts import HELPER, clean, compare, read_source
from ops.backtest_service.admit_research_orders import store_for
from ops.backtest_service.service_client import ServiceClient
from quant_research.adapters.readback import FrozenReadback
from quant_research_backtest_service.daily import daily_release


WINDOW = {'start': '2020-01-02', 'end': '2026-12-07', 'sessions': 1679}


def archived(store, ref):
    raw = store.resolve(ref['sha256']).read_bytes()
    if len(raw) != ref['bytes'] or sha256(raw).hexdigest() != ref['sha256']:
        raise ValueError('Frozen archive object differs')
    return json.loads(raw)


def main(args):
    started, clock = datetime.now(timezone.utc).isoformat(), time.perf_counter()
    raw = (args.directory / 'prepared.json').read_bytes()
    if sha256(raw).hexdigest() != args.prepared_sha256:
        raise ValueError('Prepared manifest differs')
    store = store_for(json.loads((daily_release() / 'installation.json').read_bytes()))
    prepared = archived(store, {'sha256': args.prepared_sha256, 'bytes': len(raw)})
    targets = archived(store, prepared['target_ref'])
    frozen = archived(store, targets['freeze_ref'])
    if (prepared['campaign_id'] != targets['campaign_id'] or targets['campaign_id'] != frozen['campaign_id']
            or prepared['window'] != [WINDOW['start'], WINDOW['end']]
            or len(targets['account_sessions']) != WINDOW['sessions']):
        raise ValueError('Frozen campaign or account window differs')
    if [(x['trial_id'], x['definition'], x['kind']) for x in prepared['prepared']] != [
            (x['trial_id'], x['definition'], x['kind']) for x in frozen['finalists']]:
        raise ValueError('Prepared finalists differ from the freeze')
    cache, readback, results = {}, FrozenReadback(lambda ref: ref['path']), []
    with ServiceClient() as client:
        for item, target in zip(prepared['prepared'], targets['finalists']):
            if (item['trial_id'], item['definition']) != (target['trial_id'], target['definition']):
                raise ValueError('Target identity differs')
            folder = args.directory / item['trial_id']
            recorded = json.loads((folder / 'service-run.json').read_bytes())
            saved = json.loads((folder / 'verified.json').read_bytes())
            plan, run = recorded['plan'], recorded['run_id']
            job = client.status(run)
            if (job['state'] != 'succeeded' or plan['trial_id'] != item['service_trial_id']
                    or job['trial_id'] != plan['trial_id'] or job['definition_sha256'] != plan['definition_sha256']):
                raise ValueError('Original continuous job identity differs')
            receipt = client.verify(run, plan['trial_id'], plan['definition_sha256'], tables=True, include_plan=True)
            if receipt != saved or receipt['build_sha256'] != prepared['build_sha256']:
                raise ValueError('Original continuous receipt differs')
            admission = json.loads(HELPER.resolved_bytes(store, receipt['verified_plan']['execution']['admission_ref']))
            strategy = json.loads(HELPER.resolved_bytes(store, admission['strategy_ref']))
            if (admission['market_ref'] != prepared['market_ref'] or strategy['target_ref'] != prepared['target_ref']
                    or strategy['candidate_trial_id'] != item['trial_id'] or strategy['candidate_definition'] != item['definition']
                    or strategy['grids'] != target['roles'] or strategy['base_policy'] != 'broad_liquid_20'):
                raise ValueError('Consumed strategy or market differs from target freeze')
            expected = {(role, scenario) for role in ('candidate', 'base') for scenario in ('normal', 'cost', 'delay')}
            if {(a['role'], a['scenario']) for a in receipt['accounts']} != expected:
                raise ValueError('Continuous roles or scenarios differ')
            accounts = {}
            for account in receipt['accounts']:
                source = {'run_id': run, 'artifact_sha256': receipt['artifact']['sha256'],
                          **{key: account[key] for key in ('role', 'scenario', 'cohort', 'computation_id')}}
                if source['cohort'] != 'continuous':
                    raise ValueError('Continuous cohort differs')
                result = read_source(client, store, readback, source, WINDOW, cache)
                plan_account, = [a for a in receipt['verified_plan']['execution']['accounts']
                                 if all(a[k] == account[k] for k in ('role', 'scenario', 'cohort'))]
                input_body = json.loads(HELPER.resolved_bytes(store, plan_account['input_ref']))['account']
                scenario = account['scenario']
                if (input_body['execution_lag'] != (2 if scenario == 'delay' else 1)
                        or input_body['cost_bps'] != (10 if scenario == 'cost' else 5)
                        or input_body.get('execution_policy') != ({'commission_rate': .0006, 'min_fee': 5.}
                                                                  if scenario == 'cost' else None)
                        or input_body['target_event_dates'] != sorted(target['roles'][account['role']])):
                    raise ValueError('Consumed account scenario or event dates differ')
                accounts[f'{account["role"]}:{scenario}'] = result
            results.append({'trial_id': item['trial_id'], 'definition': item['definition'], 'kind': item['kind'],
                            'run_id': run, 'accounts': accounts})
            print(f'verified {item["trial_id"]} {run}', flush=True)
    parents = [item for item in results if item['kind'] == 'inherited_control']
    if len(parents) != 1:
        raise ValueError('Exact inherited parent is missing')
    parent = parents[0]
    for item in results:
        item['comparisons'] = {}
        for scenario in ('normal', 'cost', 'delay'):
            candidate = item['accounts'][f'candidate:{scenario}']
            item['comparisons'][f'parent:{scenario}'] = compare(candidate, parent['accounts'][f'candidate:{scenario}'])
            item['comparisons'][f'base:{scenario}'] = compare(candidate, item['accounts'][f'base:{scenario}'])
    output = clean({'schema': 'qr-r108-abd-continuous-review-v1', 'campaign_id': prepared['campaign_id'],
                    'prepared_ref': {'sha256': args.prepared_sha256, 'bytes': len(raw)},
                    'window': WINDOW, 'exposure': 'contaminated_retest', 'started_at': started,
                    'completed_at': datetime.now(timezone.utc).isoformat(), 'wall_seconds': time.perf_counter() - clock,
                    'verified_unique_runs': len(cache), 'parent_trial_id': parent['trial_id'], 'finalists': results})
    output_raw = json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False).encode('utf-8') + b'\n'
    with args.output.open('xb') as stream:
        stream.write(output_raw)
    print(json.dumps({'output': str(args.output), 'sha256': sha256(output_raw).hexdigest(),
                      'bytes': len(output_raw), 'runs': len(cache)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, required=True)
    parser.add_argument('--prepared-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    main(parser.parse_args())
