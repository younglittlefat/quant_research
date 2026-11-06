"""Frozen paired protocol: sequential fresh processes, same inputs/roles per lane.

This measures signal preparation/computation only. Accounts/NAS publication are
not replayed, and historical golden gaps remain adoption blockers.
"""
import argparse
import ctypes
import json
from pathlib import Path
import subprocess
import sys
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot, write_json, file_hash
from quant_research.continuity.contracts import environment_identity
from quant_research.continuity.execution import provider_dependencies
from quant_research.lanes.adapters import Context
from quant_research_signal_runtime import adapter
from quant_research_signals import aer, native
from quant_research_signals.model import SignalSpec, AdmittedInput
from signal_native import original, reference
from signal_p1 import get_inputs, frozen_module, CLOCKS

OUT = Path(r"\\FNOS\backtesting_archive\quant_research\tests\signal-layer-20261101")
LANES = ['adaptive_etf_rotation', 'trend_following', 'bank_fire_cashflow', 'equity_market_neutral',
         'financial_sector_tactical_allocation']


def peak_memory():
    class Counters(ctypes.Structure):
        _fields_ = [('cb', ctypes.c_ulong), ('faults', ctypes.c_ulong)]+[
            (n, ctypes.c_size_t) for n in ('peak_ws', 'ws', 'peak_paged', 'paged', 'peak_nonpaged', 'nonpaged', 'pagefile', 'peak_pagefile', 'private')]
    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    handle = ctypes.windll.kernel32.GetCurrentProcess()
    ctypes.windll.psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
    if not ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
        raise OSError('GetProcessMemoryInfo failed')
    return {'peak_working_set_bytes': counters.peak_ws, 'private_bytes_at_finish': counters.private}


def specs_for(samples, values, refs, factories):
    limits = ('Historical reproduction only; original source and account-model limitations retained.',)
    hashes = {**{k: v['sha256'] for k, v in refs.items()}, 'prepared_values': adapter.fingerprint(values)}
    code = adapter.source_identity()
    result = []
    for sample, (mechanism, parameters, roles) in zip(samples, factories):
        result.append(SignalSpec(sample['definition'], mechanism, parameters, hashes, code,
                                {'timezone': 'Asia/Shanghai', 'information_cutoff': 'original DecisionClock', 'execution': 'original T+1'},
                                roles, limits, environment=environment_identity()))
    return result, AdmittedInput(values, refs, limits)


def measured(call):
    wall, cpu = time.perf_counter(), time.process_time()
    result = call()
    return result, {'wall': time.perf_counter()-wall, 'cpu': time.process_time()-cpu}


def worker(lane, side, include_holdouts):
    store = CentralStore()
    inventory = json.loads((OUT/'inventory.json').read_bytes())
    samples = [x for x in inventory['samples'] if x['lane'] == lane and (include_holdouts or not x['holdout'])]
    primary = [x for x in samples if not x['item_id'].startswith(('A208', 'A211'))]
    roles3 = ('candidate', 'control', 'reverse')
    module_name = 'etf' if lane in LANES[:2] else 'stocks' if lane in LANES[2:4] else 'fsta'
    segments, outputs, signatures = [], [], {}
    with original(store, primary[0], module_name) as (module, source):
        def prepare():
            if module_name == 'etf':
                snapshot = Snapshot(OUT/'inputs/etf')
                inputs = module.build(snapshot)
                values = {k: v for k, v in inputs.items() if k != 'quotes'}
                factories = [(native.etf_rotation if lane == LANES[0] else native.trend_confirmation,
                              {'key': s['definition']['formula_key'].split(':')[1]}, roles3) for s in primary]
                def old():
                    return [module.targets(inputs, lane, f[1]['key'], direction=d)
                            for f in factories for d in (1, 0, -1)]
            elif module_name == 'stocks':
                snapshot = Snapshot(OUT/'inputs/stocks')
                calendar = pd.DatetimeIndex(sorted(pd.to_datetime(snapshot.table('quotes').trade_date).unique()))
                features = module.build(snapshot, calendar)
                keys = [s['definition']['formula_key'].split(':')[1] for s in primary]
                required = ['formation_date', 'ts_code', 'available_at', 'industry', 'source_ann_date',
                            'circ_mv', 'adv20', 'beta120', 'vol120', 'payout', *keys]
                values = {'features': features[list(dict.fromkeys(required))]}
                fire = lane == LANES[2]
                end = '2025-12-31' if fire else '2026-09-08'
                factories = [(native.fire_income if fire else native.equity_residual, {'key': key, 'end': end}, roles3) for key in keys]
                def old():
                    return [module.targets(features, lane, key, direction=d, end=end) for key in keys for d in (1, 0, -1)]
            else:
                research = module.FSTAResearch(lane, Context(OUT/'inputs', initial_cash=100_000_000.))
                snapshot = research.snapshot
                values = {'base': research.base, 'features': research.features['formation_features'],
                          'financial_targets': snapshot.table('financial_targets')}
                factories = []
                for sample in primary:
                    key = sample['definition']['formula_key'].split(':')[1]
                    if key == 'sector_risk_budget':
                        fn, params = native.sector_risk_budget, {'key': key}
                    else:
                        fn, params = native.sector_rank, {'key': key, 'qualified_sector': {
                            'broker_activity_elasticity': 'broker', 'insurer_rate_elasticity': 'insurer'}.get(key)}
                    factories.append((fn, params, (*roles3, 'random', 'financial', 'bank')))
                def old():
                    return [research.targets(f[1]['key'], d) for f in factories for d in (1, 0, -1, 2, 3, 4)]
            refs = {'snapshot': reference(snapshot.root/'manifest.json'), 'preparation_source': source}
            if side == 'B':
                specs, view = specs_for(primary, values, refs, factories)
                return lambda: adapter.build_signals(specs, view)
            return old
        call, preparation = measured(prepare)
        results, calculation = measured(call)
        outputs.extend(results)
        segments.append({'family': module_name, 'prepare': preparation, 'signal': calculation})
        offset = 0
        # These roles are part of the fixed workload, not timing-driven selection.
        primary_roles = (*roles3, 'random', 'financial', 'bank') if module_name == 'fsta' else roles3
        for i, sample in enumerate(primary):
            for role in primary_roles:
                if side == 'B':
                    t, r = results[i].targets[role], results[i].receipts[role]
                    decisions = results[i].decisions
                else:
                    raw = results[offset]
                    if module_name == 'etf':
                        t, decisions, r = raw
                    elif module_name == 'stocks':
                        t, r = raw
                        decisions = pd.DatetimeIndex(r.formation_date)
                    else:
                        t, details = raw
                        decisions, r = details['decisions'], details['receipt']
                    offset += 1
                signatures[sample['item_id']+'/'+role] = {'targets': adapter.fingerprint(t), 'receipt': adapter.fingerprint(r),
                                                        'decisions': adapter.fingerprint(list(decisions))}
    for sample in [s for s in samples if s not in primary]:
        def prepare_aer():
            values, refs = get_inputs(store, sample)
            claims = sample['item_id'] == 'A208-01'
            roles = ('information', 'fixed_us' if claims else 'equal_announced')
            values['receipt_columns'] = {r: {'role': r, 'information_clock': CLOCKS[sample['item_id']], 'source_qualified': 1} for r in roles}
            if side == 'B':
                specs, view = specs_for([sample], values, refs, [(aer.claims if claims else aer.announced_cash, {}, roles)])
                return lambda: adapter.build_signals(specs, view)
            name, provider = frozen_module(store, sample)
            def old():
                with provider_dependencies(provider, Path.cwd(), strict=True):
                    args = [values[k] for k in (['base', 'returns', 'observed', 'releases'] if claims else
                                               ['base', 'returns', 'observed', 'active', 'schedules', 'calendar'])]
                    targets, receipt = sys.modules[name].generate(*args)
                    return [(target.reindex(columns=values['output_columns'], fill_value=0.).rename_axis('formation_date'),
                             receipt.assign(**values['receipt_columns'][r])) for r, target in targets.items()]
            return old
        call, preparation = measured(prepare_aer)
        results, calculation = measured(call)
        outputs.extend(results)
        segments.append({'family': sample['item_id'], 'prepare': preparation, 'signal': calculation})
        roles = ('information', 'fixed_us' if sample['item_id'] == 'A208-01' else 'equal_announced')
        for i, role in enumerate(roles):
            t, r = (results[0].targets[role], results[0].receipts[role]) if side == 'B' else results[i]
            signatures[sample['item_id']+'/'+role] = {'targets': adapter.fingerprint(t), 'receipt': adapter.fingerprint(r),
                                                    'decisions': adapter.fingerprint(list(t.index))}
    memory = peak_memory()
    if memory['peak_working_set_bytes'] > 8*1024**3:
        raise RuntimeError('frozen 8 GiB process budget exceeded')
    return {'lane': lane, 'side': side, 'definitions': [s['item_id'] for s in samples], 'segments': segments,
            'environment': environment_identity(), 'code_files': adapter.source_identity(), 'memory': memory,
            'inventory_sha256': file_hash(OUT/'inventory.json'), 'account_replays': 0,
            'output_signatures': signatures,
            'scope': 'same prepared features and all primary roles; saved-account/N/publication stages excluded',
            'golden_qualification': 'separate correctness report remains authoritative; timings cannot waive gaps'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--lane', choices=LANES)
    parser.add_argument('--side', choices=['A', 'B'])
    parser.add_argument('--include-holdouts', action='store_true')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--run', choices=['profile', 'final'])
    args = parser.parse_args()
    if args.side:
        assert args.lane and args.output and args.output.resolve().is_relative_to(OUT.resolve())
        record = worker(args.lane, args.side, args.include_holdouts)
        write_json(args.output, record)
        print(args.lane, args.side, 'completed', flush=True)
        return
    assert args.run
    root = OUT/('benchmark-'+args.run)
    root.mkdir(exist_ok=True)
    pairs = [('A', 'B'), ('B', 'A'), ('A', 'B')] if args.run == 'final' else [('A', 'B')]
    lanes = [args.lane] if args.lane else LANES
    for lane in lanes:
        for pair, order in enumerate(pairs):
            for side in order:
                destination = root/f'{lane}-{pair}-{side}.json'
                if destination.exists():
                    raise RuntimeError('benchmark output exists; never overwrite a measured attempt')
                command = [sys.executable, '-B', __file__, '--lane', lane, '--side', side, '--output', str(destination)]
                if args.run == 'final':
                    command.append('--include-holdouts')
                with destination.with_suffix('.log').open('w', encoding='utf-8') as log:
                    subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True,
                                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                print(destination.name, 'completed', flush=True)
            left = json.loads((root/f'{lane}-{pair}-A.json').read_bytes())
            right = json.loads((root/f'{lane}-{pair}-B.json').read_bytes())
            if left['output_signatures'] != right['output_signatures']:
                raise RuntimeError(f'paired outputs differ: {lane}/{pair}')


if __name__ == '__main__':
    main()
