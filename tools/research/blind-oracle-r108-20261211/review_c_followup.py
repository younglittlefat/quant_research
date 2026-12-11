"""Reconcile all locked C follow-up streams and factorial comparisons."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import time

import pandas as pd

from review_accounts import HELPER, clean, compare, read_source
from ops.backtest_service.admit_research_orders import store_for
from ops.backtest_service.service_client import ServiceClient
from quant_research.adapters.readback import FrozenReadback
from quant_research_backtest_service.daily import daily_release


WINDOWS = {'early': {'start': '2015-01-05', 'end': '2017-12-29', 'sessions': 732},
           'recent': {'start': '2025-01-02', 'end': '2026-12-07', 'sessions': 467},
           'continuous': {'start': '2020-01-02', 'end': '2026-12-07', 'sessions': 1679}}


def archived(store, ref):
    raw = store.resolve(ref['sha256']).read_bytes()
    if sha256(raw).hexdigest() != ref['sha256'] or len(raw) != ref['bytes']:
        raise ValueError('Archived bytes differ')
    return json.loads(raw)


def main(args):
    started, clock = datetime.now(timezone.utc).isoformat(), time.perf_counter()
    raw = (args.directory / 'prepared.json').read_bytes()
    if sha256(raw).hexdigest() != args.prepared_sha256:
        raise ValueError('Prepared manifest differs')
    store = store_for(json.loads((daily_release() / 'installation.json').read_bytes()))
    prepared = archived(store, {'sha256': args.prepared_sha256, 'bytes': len(raw)})
    target = archived(store, prepared['target_ref'])
    freeze = archived(store, target['freeze_ref'])
    name = prepared['window']
    window, frozen_window = WINDOWS[name], target['windows'][name]
    if (len(frozen_window['sessions']) != window['sessions'] or frozen_window['sessions'][0] != window['start']
            or frozen_window['sessions'][-1] != window['end'] or prepared['scenarios'] != freeze['scenarios'][name]):
        raise ValueError('C follow-up frozen calendar or scenarios differ')
    cache, readback, streams = {}, FrozenReadback(lambda ref: ref['path']), {}
    with ServiceClient() as client:
        for item in prepared['prepared']:
            folder = args.directory / item['candidate']
            job_record = json.loads((folder / 'service-run.json').read_bytes())
            saved = json.loads((folder / 'verified.json').read_bytes())
            plan, run = job_record['plan'], job_record['run_id']
            job = client.status(run)
            if (job['state'] != 'succeeded' or plan['trial_id'] != item['trial_id']
                    or job['trial_id'] != plan['trial_id'] or job['definition_sha256'] != plan['definition_sha256']):
                raise ValueError('C service run differs from prepared plan')
            receipt = client.verify(run, plan['trial_id'], plan['definition_sha256'], tables=True, include_plan=True)
            if receipt != saved or receipt['build_sha256'] != prepared['build_sha256']:
                raise ValueError('C service receipt differs')
            admission = json.loads(HELPER.resolved_bytes(store, receipt['verified_plan']['execution']['admission_ref']))
            strategy = json.loads(HELPER.resolved_bytes(store, admission['strategy_ref']))
            if (admission['market_ref'] != prepared['market_ref'] or strategy['target_ref'] != prepared['target_ref']
                    or strategy['candidate_id'] != item['candidate'] or strategy['roles'] != item['roles']
                    or strategy['base_policy'] != 'broad_liquid_20'):
                raise ValueError('Consumed C source or identity differs')
            expected = {(role, scenario) for role in item['roles'] for scenario in prepared['scenarios']}
            if {(a['role'], a['scenario']) for a in receipt['accounts']} != expected:
                raise ValueError('C actual account axes differ')
            for account in receipt['accounts']:
                role, scenario = account['role'], account['scenario']
                stream = item['roles'][role]
                grid = frozen_window['grids'][stream]
                if strategy['grids'][role] != grid:
                    raise ValueError('C strategy grid differs')
                source = {'run_id': run, 'artifact_sha256': receipt['artifact']['sha256'],
                          **{key: account[key] for key in ('role', 'scenario', 'cohort', 'computation_id')}}
                result = read_source(client, store, readback, source, window, cache)
                plan_account, = [a for a in receipt['verified_plan']['execution']['accounts']
                                 if all(a[k] == account[k] for k in ('role', 'scenario', 'cohort'))]
                body = json.loads(HELPER.resolved_bytes(store, plan_account['input_ref']))['account']
                expected_policy = {'commission_rate': .0006, 'min_fee': 5.} if scenario == 'cost' else None
                if (body['execution_lag'] != (2 if scenario == 'delay' else 1)
                        or body['cost_bps'] != (10 if scenario == 'cost' else 5)
                        or body.get('execution_policy') != expected_policy or body['target_event_dates'] != sorted(grid)):
                    raise ValueError('C consumed account scenario or event dates differ')
                frame = result['_targets']
                held, values = {}, []
                for day in frozen_window['sessions']:
                    held = grid.get(day, held)
                    values.append([held.get(code, 0.) for code in frozen_window['codes']])
                expected_frame = pd.DataFrame(values, index=pd.to_datetime(frozen_window['sessions']),
                                              columns=frozen_window['codes'])
                pd.testing.assert_frame_equal(frame, expected_frame, check_exact=True, check_dtype=False, check_names=False)
                key = (stream, scenario)
                if key in streams:
                    raise ValueError('Duplicate C stream/scenario')
                streams[key] = result
            print(f'verified C {name} {item["candidate"]} {run}', flush=True)
    candidates = []
    for cid, mapping in prepared['candidate_mapping'].items():
        if {role: value['stream'] for role, value in mapping.items()} != frozen_window['candidate_roles'][cid]:
            raise ValueError('Factorial mapping differs from frozen targets')
        accounts, comparisons = {}, {}
        for role, identity in mapping.items():
            accounts[role] = {scenario: streams[(identity['stream'], scenario)] for scenario in prepared['scenarios']}
        for scenario in prepared['scenarios']:
            candidate = accounts['candidate'][scenario]
            comparisons[scenario] = {role: compare(candidate, accounts[role][scenario])
                                     for role in ('P00', 'A_only', 'B_only', 'base')}
            rates = {role: accounts[role][scenario]['summary']['annual_return']
                     for role in ('P00', 'A_only', 'B_only', 'candidate')}
            comparisons[scenario]['factorial_cagr'] = {
                'A_minus_P00': rates['A_only'] - rates['P00'], 'B_minus_P00': rates['B_only'] - rates['P00'],
                'interaction': (rates['candidate'] - rates['A_only']) - (rates['B_only'] - rates['P00'])}
        candidates.append({'candidate_id': cid, 'mapping': mapping, 'accounts': accounts, 'comparisons': comparisons})
    result = clean({'schema': 'qr-r108-c-followup-review-v1', 'window': window,
                    'prepared_ref': {'sha256': args.prepared_sha256, 'bytes': len(raw)},
                    'exposure': 'contaminated_retest', 'started_at': started,
                    'completed_at': datetime.now(timezone.utc).isoformat(), 'wall_seconds': time.perf_counter() - clock,
                    'unique_stream_scenarios': len(streams), 'verified_unique_runs': len(cache), 'candidates': candidates})
    result_raw = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False).encode('utf-8') + b'\n'
    with args.output.open('xb') as stream:
        stream.write(result_raw)
    print(json.dumps({'output': str(args.output), 'sha256': sha256(result_raw).hexdigest(),
                      'bytes': len(result_raw), 'streams': len(streams), 'runs': len(cache)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, required=True)
    parser.add_argument('--prepared-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    main(parser.parse_args())
