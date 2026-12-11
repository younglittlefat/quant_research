"""Admit and resume the locked C factorial follow-up accounts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import pandas as pd

from ops.backtest_service.admit_research_orders import archive_order_inputs, publish_spec, reference, store_for
from ops.backtest_service.formed_research_orders import check_etf_targets
from ops.backtest_service.service_client import ServiceClient
from ops.blind_oracle.aer_orders import account_market
from ops.blind_oracle.etf_orders import EngineeringInputs
from quant_research_backtest_service.admission import archive_approved_bytes, publish_once
from quant_research_backtest_service.daily import daily_release


BUILD = '3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039'
MARKETS = {
    'early': {'sha256': 'f93eb3d0653981bb6a03fc87236f2a3b6912220fb79a22c7928904a3a903235f', 'bytes': 11035},
    'recent': {'sha256': '7d0ddee9a72b107bf22fb811f1bca3bf88f7d9e7d3720a1eb8996660e3f41076', 'bytes': 7590},
    'continuous': {'sha256': 'e5bb768fffea3840076f3680a102000542d3e3b67cbd4a44c43e00dbdedfd939', 'bytes': 23346},
}


def load_ref(store, ref):
    raw = store.resolve(ref['sha256']).read_bytes()
    if sha256(raw).hexdigest() != ref['sha256'] or len(raw) != ref['bytes']:
        raise ValueError('Frozen object differs')
    return json.loads(raw)


def form(args, store, release):
    raw = args.targets.read_bytes()
    if sha256(raw).hexdigest() != args.targets_sha256:
        raise ValueError('Follow-up targets differ')
    target_ref = {'sha256': args.targets_sha256, 'bytes': len(raw)}
    target = load_ref(store, target_ref)
    freeze = load_ref(store, target['freeze_ref'])
    window = target['windows'][args.window]
    market_ref = MARKETS[args.window]
    market = load_ref(store, market_ref)
    days, codes = window['sessions'], window['codes']
    if market['sessions'] != days or (days[0], days[-1]) != (
            '2020-01-02' if args.window == 'continuous' else freeze['windows'][args.window][0],
            freeze['windows'][args.window][1]):
        raise ValueError('C market calendar differs from frozen window')
    settings = json.loads((release / 'installation.json').read_bytes())
    binary = release / 'qr-backtest.exe'
    if settings['build_sha256'] != BUILD or reference(binary)['sha256'] != BUILD:
        raise ValueError('C installed Rust build differs')
    scenarios = freeze['scenarios'][args.window]
    args.output.mkdir(parents=True, exist_ok=True)
    common = EngineeringInputs(args.output)
    market_account = account_market(common, market, days, codes)
    claimed, prepared, stream_mapping = {}, [], {}
    for candidate, role_streams in window['candidate_roles'].items():
        folder = args.output / candidate
        folder.mkdir(exist_ok=True)
        inputs = EngineeringInputs(folder)
        role_mapping = {'candidate': role_streams['candidate']}
        for role in ('P00', 'A_only', 'B_only', 'base'):
            stream = role_streams[role]
            if stream not in claimed:
                role_mapping[role.lower()] = stream
        for role, stream in role_mapping.items():
            if stream in claimed:
                raise ValueError(f'Duplicate candidate target stream: {stream}')
            claimed[stream] = {'candidate': candidate, 'role': role}
        bindings, rows, roles, members = [], [], {}, {}
        for role, stream in role_mapping.items():
            grid = window['grids'][stream]
            held, matrix = {}, []
            for day in days:
                held = grid.get(day, held)
                matrix.append([held.get(code, 0.) for code in codes])
            frame = pd.DataFrame(matrix, index=pd.to_datetime(days), columns=codes).rename_axis('formation_date')
            ready = pd.DataFrame({'risk_ready': frame.index.strftime('%Y-%m-%d').isin(grid)}, index=frame.index)
            roles[role] = {}
            for label, table in (('frozen_targets', frame), ('formation_receipt', ready)):
                path = folder / f'{role}-{label}.parquet'
                if path.exists():
                    pd.testing.assert_frame_equal(pd.read_parquet(path), table.reset_index(), check_exact=True)
                else:
                    table.reset_index().to_parquet(path, index=False)
                members[path.name] = inputs.pin(path)
                roles[role][label] = {'file': path.name, 'ref': members[path.name]}
            for scenario in scenarios:
                account = dict(market_account, item_id=role, targets=matrix, target_event_dates=sorted(grid),
                               execution_lag=2 if scenario == 'delay' else 1,
                               cost_bps=10 if scenario == 'cost' else 5)
                if scenario == 'cost':
                    account['execution_policy'] = {'commission_rate': .0006, 'min_fee': 5.}
                check_etf_targets(account, frame, event_days=sorted(grid))
                input_ref = inputs.save(f'{role}-{scenario}', {'schema': 'qr-etf-formed-orders-v1', 'account': account})
                order = json.loads(subprocess.check_output([str(binary), 'form-target-orders',
                                                             str(inputs.resolve(input_ref)), input_ref['sha256']]))
                orders_ref = inputs.save(f'{role}-{scenario}-orders', order)
                axes = {'role': role, 'cohort': args.window, 'scenario': scenario}
                bindings.append({**axes, 'account_rule': 'etf_formed_cash_v1', 'input_ref': input_ref,
                                 'orders_ref': orders_ref})
                rows.append({**axes, 'input_sha256': input_ref['sha256'], 'orders_ref': orders_ref})
        strategy = inputs.save('strategy', {'schema': 'r108-c-followup-strategy-v1', 'candidate_id': candidate,
            'window': args.window, 'target_ref': target_ref, 'roles': role_mapping,
            'grids': {role: window['grids'][stream] for role, stream in role_mapping.items()},
            'base_policy': 'broad_liquid_20', 'exposure': 'contaminated_retest'})
        formation = inputs.save('formation', {'schema': 'qr-order-aer-formation-v1', 'roles': roles,
            'members': members, 'order_formation_build': BUILD, 'source_check': {'target_ref': target_ref}})
        trial = f'r108-c-{args.window}-{candidate.lower()}'
        admission = {'schema': 'qr-research-order-admission-v2', 'trial_id': trial,
            'task_id': 'engineering-r108-c-followup-20261211', 'lane': 'adaptive_etf_rotation',
            'principal': 'research', 'build_sha256': BUILD, 'formation_contract': 'aer_reconstruction',
            'strategy_ref': strategy, 'market_ref': market_ref, 'formation_ref': formation, 'accounts': bindings,
            'clock': {'information_cutoff': days[-1], 'execution_phase': 'open', 'timezone': 'Asia/Shanghai'}}
        with store.batch_connections():
            archive_order_inputs(store, {path: digest for digest, path in inputs.paths.items()}, io_workers=4)
        spec = publish_spec(release, folder, admission, rows)
        prepared.append({'candidate': candidate, 'trial_id': trial, 'roles': role_mapping,
                         'account_count': len(rows), 'spec_path': str(spec)})
    for candidate, roles in window['candidate_roles'].items():
        stream_mapping[candidate] = {role: {'stream': stream, **claimed[stream]} for role, stream in roles.items()}
    document = {'schema': 'qr-r108-c-followup-prepared-v1', 'window': args.window, 'target_ref': target_ref,
                'market_ref': market_ref, 'build_sha256': BUILD, 'cash_cny': 50000,
                'scenarios': scenarios, 'prepared': prepared, 'candidate_mapping': stream_mapping}
    raw = json.dumps(document, ensure_ascii=False, sort_keys=True, indent=2).encode() + b'\n'
    ref = archive_approved_bytes(store, raw)
    publish_once(args.output / 'prepared.json', raw)
    print(json.dumps({'prepared_ref': ref, 'unique_streams': len(claimed), 'plans': len(prepared)}), flush=True)


def submit(args, store, release):
    raw = (args.output / 'prepared.json').read_bytes()
    if sha256(raw).hexdigest() != args.prepared_sha256:
        raise ValueError('Prepared manifest differs')
    document = load_ref(store, {'sha256': args.prepared_sha256, 'bytes': len(raw)})
    with ServiceClient(release) as client:
        for item in document['prepared']:
            folder = args.output / item['candidate']
            path = folder / 'service-run.json'
            if path.exists():
                prior = json.loads(path.read_bytes())
                plan, run = prior['plan'], prior['run_id']
            else:
                plan = client.prepare_orders(item['spec_path'])
                job = client.submit(plan)
                run = job['run_id']
                publish_once(path, json.dumps({'plan': plan, 'run_id': run, 'job': job},
                                              indent=2, sort_keys=True).encode() + b'\n')
            client.poll_until_done(run)
            receipt = client.verify(run, plan['trial_id'], plan['definition_sha256'], tables=True, include_plan=True)
            if receipt['formation_authenticated'] is not True or receipt['verified_accounts'] != item['account_count']:
                raise ValueError('C follow-up receipt is incomplete')
            body = json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2).encode() + b'\n'
            publish_once(folder / 'verified.json', body)
            print(json.dumps({'candidate': item['candidate'], 'run_id': run, 'artifact': receipt['artifact'],
                              'receipt_ref': archive_approved_bytes(store, body)}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('form', 'submit'))
    parser.add_argument('--window', choices=('early', 'recent', 'continuous'))
    parser.add_argument('--targets', type=Path)
    parser.add_argument('--targets-sha256')
    parser.add_argument('--prepared-sha256')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    release = daily_release()
    store = store_for(json.loads((release / 'installation.json').read_bytes()))
    (form if args.action == 'form' else submit)(args, store, release)
