"""Three frozen AB/BA/AB pairs, including input loading and public validation.

No accounts are replayed. A executes original preparation/calculation; B executes
the new public path. The monitor samples simultaneous parent plus owned children
RSS, rather than adding process peaks. Each worker and log is retained.
"""
import argparse
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash
from quant_research.continuity.contracts import environment_identity
from quant_research_signals import adapter
from composition_inventory import OUT, ROOT, freeze_json
from composition_validate import LIMITS
from composition_native import old_module, recipe
from composition_macro import aer_pair, trend_pair

LANES = ('adaptive_etf_rotation', 'trend_following', 'bank_fire_cashflow',
         'equity_market_neutral', 'financial_sector_tactical_allocation')


class ProcessMemory:
    """Read-only Windows monitor of this process and its actual descendants."""
    class Entry(ctypes.Structure):
        _fields_ = [('size', wintypes.DWORD), ('usage', wintypes.DWORD), ('pid', wintypes.DWORD),
                    ('heap', ctypes.c_size_t), ('module', wintypes.DWORD), ('threads', wintypes.DWORD),
                    ('parent', wintypes.DWORD), ('priority', wintypes.LONG), ('flags', wintypes.DWORD),
                    ('name', wintypes.WCHAR*260)]
    class Counters(ctypes.Structure):
        _fields_ = [('cb', wintypes.DWORD), ('faults', wintypes.DWORD)]+[(name, ctypes.c_size_t) for name in
            ('peak_ws', 'ws', 'peak_paged', 'paged', 'peak_nonpaged', 'nonpaged', 'pagefile', 'peak_pagefile')]

    def __init__(self):
        assert os.name == 'nt', 'this measured environment requires Windows native process counters'
        self.kernel, self.psapi = ctypes.windll.kernel32, ctypes.windll.psapi
        self.kernel.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        self.kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        for name in ('Process32FirstW', 'Process32NextW'):
            getattr(self.kernel, name).argtypes = [wintypes.HANDLE, ctypes.POINTER(self.Entry)]
        self.kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        self.kernel.OpenProcess.restype = wintypes.HANDLE
        self.kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        self.psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(self.Counters), wintypes.DWORD]

    def read(self):
        snapshot = self.kernel.CreateToolhelp32Snapshot(2, 0)
        if snapshot == ctypes.c_void_p(-1).value:
            raise OSError('process snapshot failed')
        entry, parents = self.Entry(), {}
        entry.size = ctypes.sizeof(entry)
        try:
            found = self.kernel.Process32FirstW(snapshot, ctypes.byref(entry))
            while found:
                parents[entry.pid] = entry.parent
                found = self.kernel.Process32NextW(snapshot, ctypes.byref(entry))
        finally:
            self.kernel.CloseHandle(snapshot)
        owned = {os.getpid()}
        while True:
            extended = owned | {pid for pid, parent in parents.items() if parent in owned}
            if extended == owned:
                break
            owned = extended
        self.last_owned = owned
        total = 0
        for pid in owned:
            handle = self.kernel.OpenProcess(0x0400 | 0x0010, False, pid)
            if not handle:
                continue  # A child can exit between the snapshot and this read.
            try:
                counters = self.Counters()
                counters.cb = ctypes.sizeof(counters)
                if not self.psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                    raise OSError('owned process memory read failed')
                total += counters.ws
            finally:
                self.kernel.CloseHandle(handle)
        return total, len(owned)-1


def signature(result):
    target, details = result
    return {key: adapter.fingerprint(value) for key, value in
        [('targets', target), ('receipt', details['receipt']), ('decisions', details['decisions']),
         ('implementation', details.get('implementation', {}))]}


def calculate(samples, side):
    output, segments = {}, []
    store = CentralStore() if side == 'A' else None
    for family in dict.fromkeys(s['family'] for s in samples):
        group = [s for s in samples if s['family'] == family]
        contracts = {s['item_id']: json.loads((OUT/'inputs'/s['item_id']/'contract.json').read_bytes()) for s in group}
        wall, cpu = time.perf_counter(), time.process_time()
        if family.startswith(('emn', 'fire', 'fsta')):
            contract = contracts[group[0]['item_id']]
            view = adapter.read_inputs(contract['references'], contract['formats'], LIMITS)
            if side == 'A':
                with old_module(store, group[0], contract, view.values) as (_, target, _):
                    results = {s['item_id']: {role: target(contracts[s['item_id']]['key'], direction)
                               for role, direction in contracts[s['item_id']]['roles'].items()} for s in group}
            else:
                specs = [recipe(s, contracts[s['item_id']], view) for s in group]
                results = {s['item_id']: {role: adapter.legacy_output(b, role) for role in b.targets}
                           for s, b in zip(group, adapter.build_signals(specs, view))}
        else:
            results = {}
            for sample in group:
                contract = contracts[sample['item_id']]
                view = adapter.read_inputs(contract['references'], contract['formats'], LIMITS)
                call = aer_pair if family == 'aer' else trend_pair
                results[sample['item_id']] = call(sample, contract, view, side, store)
        segments.append({'family': family, 'wall_seconds': time.perf_counter()-wall, 'cpu_seconds': time.process_time()-cpu})
        for item, roles in results.items():
            for role, result in roles.items():
                output[item+'/'+role] = signature(result)
        del results, view
    return {'signatures': output, 'segments': segments,
            'wall_seconds': sum(s['wall_seconds'] for s in segments),
            'cpu_seconds': sum(s['cpu_seconds'] for s in segments)}


def worker(args):
    samples = [s for s in json.loads((OUT/'inventory.json').read_bytes())['samples'] if s['lane'] == args.lane]
    try:
        if args.batch_inputs and args.side == 'B':
            from composition_batches import calculate_batched
            calculated = calculate_batched(samples)
        else:
            calculated = calculate(samples, args.side)
        result = {'status': 'passed', **calculated}
    except Exception:
        result = {'status': 'failed', 'error': traceback.format_exc()}
    result.update(lane=args.lane, side=args.side, definitions=[s['item_id'] for s in samples],
                  code_files=adapter.source_identity(shared_preparation=True), environment=environment_identity(),
                  inventory_sha256=file_hash(OUT/'inventory.json'), account_replays=0,
                  batch_inputs=args.batch_inputs, harness_files=harness_identity())
    freeze_json(Path(args.output), result)
    print(args.lane, args.side, result['status'], result.get('error', '')[-1500:], flush=True)
    return 0 if result['status'] == 'passed' else 1


def monitored(command, log):
    started = time.perf_counter()
    peak, observations, max_children = 0, 0, 0
    with log.open('wb') as handle:
        process = subprocess.Popen(command, cwd=ROOT, stdout=handle, stderr=subprocess.STDOUT,
                                   creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        sampler = ProcessMemory()
        while process.poll() is None:
            current, children = sampler.read()
            peak, observations = max(peak, current), observations+1
            max_children = max(max_children, children)
            time.sleep(.02)
    return {'exit_code': process.returncode, 'simultaneous_parent_children_peak_rss_bytes': peak,
            'samples': observations, 'sample_interval_seconds': .02, 'max_owned_children': max_children,
            'wall_with_startup_seconds': time.perf_counter()-started}


def harness_identity():
    return {p.name: file_hash(p) for p in (ROOT/'tests/engineering').glob('composition_*.py')
            if p.stem in ('composition_benchmark', 'composition_batches', 'composition_validate',
                          'composition_native', 'composition_macro', 'composition_inventory')}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run')
    parser.add_argument('--worker', action='store_true')
    parser.add_argument('--lane', choices=LANES)
    parser.add_argument('--side', choices=['A', 'B'])
    parser.add_argument('--output')
    parser.add_argument('--batch-inputs', action='store_true')
    parser.add_argument('--destination', type=Path)
    args = parser.parse_args()
    if args.worker:
        raise SystemExit(worker(args))
    if args.destination is None and not args.run:
        parser.error('provide --run or an independent --destination')
    destination = args.destination if args.destination is not None else OUT/'benchmark'/args.run
    destination.mkdir(parents=True, exist_ok=False)
    freeze_json(destination/'protocol.json', {'order': ['AB', 'BA', 'AB'], 'lanes': LANES,
        'inventory_sha256': file_hash(OUT/'inventory.json'), 'code_files': adapter.source_identity(shared_preparation=True),
        'environment': environment_identity(), 'wall_median_ratio_max': .95, 'wall_any_pair_ratio_max': 1.10,
        'batch_inputs': args.batch_inputs, 'harness_files': harness_identity(),
        'batch_rule': 'same lane; overlapping raw names must have identical SHA and reader; reuse binding once per compatible union; public validation retained',
        'memory_ratio_max': 1.10, 'scope': 'verified raw input read + source preparation + all original signal roles; no replay; signatures outside timed segments',
        'trend_scope': 'A full original provider preparation constructs its historical adapter; B returns the exact signal payload without that unused account constructor. No executed NAV is timed.'})
    failures = 0
    for lane in LANES:
        for pair, order in enumerate(('AB', 'BA', 'AB'), 1):
            results = {}
            for side in order:
                output = destination/(lane+'-'+str(pair)+side+'.json')
                command = [sys.executable, '-B', str(Path(__file__).resolve()), '--worker', '--lane', lane,
                           '--side', side, '--output', str(output)]
                if args.batch_inputs:
                    command.append('--batch-inputs')
                monitor = monitored(command, output.with_suffix('.log'))
                freeze_json(output.with_suffix('.memory.json'), monitor)
                results[side] = json.loads(output.read_bytes())
                assert results[side]['code_files'] == json.loads((destination/'protocol.json').read_bytes())['code_files'], 'benchmark code changed'
                assert results[side]['harness_files'] == json.loads((destination/'protocol.json').read_bytes())['harness_files'], 'benchmark harness changed'
                print(lane, pair, side, results[side]['status'], round(results[side].get('wall_seconds', 0), 3), flush=True)
            same = results['A'].get('signatures') == results['B'].get('signatures') and results['A']['status'] == results['B']['status'] == 'passed'
            failures += not same
            freeze_json(destination/(lane+'-'+str(pair)+'-comparison.json'), {'outputs_exact': same})
    raise SystemExit(1 if failures else 0)


if __name__ == '__main__':
    main()
