"""Admit and resume independently funded continuous accounts from locked target grids."""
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


MARKET = {'sha256': 'e5bb768fffea3840076f3680a102000542d3e3b67cbd4a44c43e00dbdedfd939', 'bytes': 23346}
BUILD = '3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039'
TASK = 'engineering-r108-abd-continuous-20261211'
LANE = 'adaptive_etf_rotation'


def load_ref(store, ref):
    raw = store.resolve(ref['sha256']).read_bytes()
    if len(raw) != ref['bytes'] or sha256(raw).hexdigest() != ref['sha256']:
        raise ValueError('Archived bytes differ from frozen reference')
    return json.loads(raw)


def form(args, store, release):
    raw = args.targets.read_bytes()
    if sha256(raw).hexdigest() != args.targets_sha256:
        raise ValueError('Target snapshot digest differs')
    target_ref = {'sha256': args.targets_sha256, 'bytes': len(raw)}
    target = load_ref(store, target_ref)
    frozen = load_ref(store, target['freeze_ref'])
    if target['campaign_id'] != frozen['campaign_id']:
        raise ValueError('Target and freeze campaigns differ')
    if [(x['trial_id'], x['definition']) for x in target['finalists']] != [
            (x['trial_id'], x['definition']) for x in frozen['finalists']]:
        raise ValueError('Targets differ from locked finalists')
    settings = json.loads((release / 'installation.json').read_bytes())
    binary = release / 'qr-backtest.exe'
    if settings['build_sha256'] != BUILD or reference(binary)['sha256'] != BUILD:
        raise ValueError('Installed Rust build differs from frozen account build')
    market = load_ref(store, MARKET)
    days, codes = target['account_sessions'], target['codes']
    if market['sessions'] != days or days[0] != '2020-01-02' or days[-1] != '2026-12-07':
        raise ValueError('Continuous market calendar differs')
    if market['packet']['sha256'] != frozen['market_packet_sha256']:
        raise ValueError('Continuous market source differs')
    args.output.mkdir(parents=True, exist_ok=True)
    prepared = []
    for item in target['finalists']:
        folder = args.output / item['trial_id']
        folder.mkdir(exist_ok=True)
        inputs = EngineeringInputs(folder)
        account = account_market(inputs, market, days, codes)
        bindings, rows, roles, members = [], [], {}, {}
        for role, grid in item['roles'].items():
            # The account starts empty. Only actual formation events on or after its start are applied.
            held, matrix = {}, []
            for day in days:
                held = grid.get(day, held)
                matrix.append([held.get(code, 0.) for code in codes])
            frame = pd.DataFrame(matrix, index=pd.to_datetime(days), columns=codes).rename_axis('formation_date')
            ready = pd.DataFrame({'risk_ready': frame.index.strftime('%Y-%m-%d').isin(grid)}, index=frame.index)
            roles[role] = {}
            for name, table in (('frozen_targets', frame), ('formation_receipt', ready)):
                path = folder / f'{role}-{name}.parquet'
                if path.exists():
                    existing = pd.read_parquet(path)
                    pd.testing.assert_frame_equal(existing, table.reset_index(), check_exact=True)
                else:
                    table.reset_index().to_parquet(path, index=False)
                members[path.name] = inputs.pin(path)
                roles[role][name] = {'file': path.name, 'ref': members[path.name]}
            for scenario in ('normal', 'cost', 'delay'):
                formed = dict(account, item_id=role, targets=matrix, target_event_dates=sorted(grid),
                              execution_lag=2 if scenario == 'delay' else 1,
                              cost_bps=10 if scenario == 'cost' else 5)
                if scenario == 'cost':
                    formed['execution_policy'] = {'commission_rate': .0006, 'min_fee': 5.}
                check_etf_targets(formed, frame, event_days=sorted(grid))
                input_ref = inputs.save(f'{role}-{scenario}', {'schema': 'qr-etf-formed-orders-v1', 'account': formed})
                order = json.loads(subprocess.check_output([str(binary), 'form-target-orders',
                                                             str(inputs.resolve(input_ref)), input_ref['sha256']]))
                orders_ref = inputs.save(f'{role}-{scenario}-orders', order)
                axes = {'role': role, 'cohort': 'continuous', 'scenario': scenario}
                bindings.append({**axes, 'account_rule': 'etf_formed_cash_v1',
                                 'input_ref': input_ref, 'orders_ref': orders_ref})
                rows.append({**axes, 'input_sha256': input_ref['sha256'], 'orders_ref': orders_ref})
        strategy_ref = inputs.save('strategy', {'schema': 'r108-abd-continuous-strategy-v1',
            'campaign_id': target['campaign_id'], 'candidate_trial_id': item['trial_id'],
            'candidate_definition': item['definition'], 'kind': item['kind'], 'target_ref': target_ref,
            'original_receipt': item['original_receipt'], 'base_policy': 'broad_liquid_20',
            'signal_origin': '2018-01-02', 'account_window': [days[0], days[-1]],
            'exposure_status': 'contaminated_retest', 'grids': item['roles']})
        formation_ref = inputs.save('formation', {'schema': 'qr-order-aer-formation-v1', 'roles': roles,
            'members': members, 'order_formation_build': BUILD, 'source_check': {'target_ref': target_ref,
            'original_formation_ref': item['original_formation_ref'], 'original_prefix_exact': True}})
        trial = 'r108' + target['campaign_id'][4] + '-' + item['trial_id'][:16] + '-continuous'
        admission = {'schema': 'qr-research-order-admission-v2', 'trial_id': trial, 'task_id': TASK,
                     'lane': LANE, 'principal': 'research', 'build_sha256': BUILD, 'strategy_ref': strategy_ref,
                     'market_ref': MARKET, 'formation_ref': formation_ref, 'accounts': bindings,
                     'formation_contract': 'aer_reconstruction',
                     'clock': {'information_cutoff': days[-1], 'execution_phase': 'open', 'timezone': 'Asia/Shanghai'}}
        with store.batch_connections():
            archive_order_inputs(store, {path: digest for digest, path in inputs.paths.items()}, io_workers=4)
        spec = publish_spec(release, folder, admission, rows)
        prepared.append({'trial_id': item['trial_id'], 'definition': item['definition'], 'kind': item['kind'],
                         'service_trial_id': trial, 'spec_path': str(spec), 'account_count': len(rows)})
    document = {'schema': 'qr-r108-abd-continuous-prepared-v1', 'campaign_id': target['campaign_id'],
                'target_ref': target_ref, 'market_ref': MARKET, 'build_sha256': BUILD,
                'initial_cash_cny': 50000, 'window': [days[0], days[-1]], 'prepared': prepared}
    raw = json.dumps(document, ensure_ascii=False, sort_keys=True, indent=2).encode() + b'\n'
    ref = archive_approved_bytes(store, raw)
    publish_once(args.output / 'prepared.json', raw)
    print(json.dumps({'prepared_ref': ref, 'candidates': len(prepared)}), flush=True)


def submit(args, store, release):
    raw = (args.output / 'prepared.json').read_bytes()
    if sha256(raw).hexdigest() != args.prepared_sha256:
        raise ValueError('Prepared manifest digest differs')
    document = load_ref(store, {'sha256': args.prepared_sha256, 'bytes': len(raw)})
    with ServiceClient(release) as client:
        for item in document['prepared']:
            folder = args.output / item['trial_id']
            path = folder / 'service-run.json'
            if path.exists():
                recorded = json.loads(path.read_bytes())
                plan, run = recorded['plan'], recorded['run_id']
            else:
                plan = client.prepare_orders(item['spec_path'])
                job = client.submit(plan)
                run = job['run_id']
                publish_once(path, json.dumps({'plan': plan, 'run_id': run, 'job': job},
                                              sort_keys=True, indent=2).encode() + b'\n')
            client.poll_until_done(run)
            receipt = client.verify(run, plan['trial_id'], plan['definition_sha256'], tables=True, include_plan=True)
            if receipt['formation_authenticated'] is not True or receipt['verified_accounts'] != item['account_count']:
                raise ValueError('Continuous account receipt is incomplete')
            receipt_raw = json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2).encode() + b'\n'
            publish_once(folder / 'verified.json', receipt_raw)
            ref = archive_approved_bytes(store, receipt_raw)
            print(json.dumps({'trial': item['trial_id'], 'run_id': run, 'artifact': receipt['artifact'],
                              'receipt_ref': ref}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('form', 'submit'))
    parser.add_argument('--targets', type=Path)
    parser.add_argument('--targets-sha256')
    parser.add_argument('--prepared-sha256')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    release = daily_release()
    store = store_for(json.loads((release / 'installation.json').read_bytes()))
    (form if args.action == 'form' else submit)(args, store, release)
