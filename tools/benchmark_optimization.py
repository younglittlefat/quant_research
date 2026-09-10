"""Replay a frozen historical item; this is not a new admitted research round."""
import argparse
from datetime import datetime, timezone
import ctypes
import hashlib
import json
from pathlib import Path
import sys
import time
import zipfile


def memory():
    if sys.platform != 'win32':
        raise RuntimeError('This benchmark requires Windows working-set counters')
    from ctypes import wintypes
    class Counters(ctypes.Structure):
        _fields_ = [('cb', wintypes.DWORD), ('faults', wintypes.DWORD)] + [
            (name, ctypes.c_size_t) for name in ('peak_working_set', 'working_set',
                'peak_paged', 'paged', 'peak_nonpaged', 'nonpaged', 'pagefile', 'peak_pagefile')]
    counters = Counters(); counters.cb = ctypes.sizeof(counters)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    psapi = ctypes.WinDLL('psapi', use_last_error=True)
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
        raise ctypes.WinError(ctypes.get_last_error())
    return {'peak_working_set_bytes': counters.peak_working_set, 'working_set_bytes': counters.working_set}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--mode', choices=['baseline', 'current'], required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--wheel', type=Path)
    p.add_argument('--account-cache', type=Path)
    args = p.parse_args()
    root = Path(__file__).resolve().parents[1]
    if args.out.exists():
        raise RuntimeError('Benchmark needs an absent output directory')
    args.out.mkdir(parents=True)
    source_bytes=Path(__file__).read_bytes()
    (args.out/'benchmark_source.py').write_bytes(source_bytes)
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    else:
        sys.path.insert(0, str(root/'src'))
    import pandas as pd
    import quant_research
    from quant_research.adapters.storage import RunStore, read_json, write_json, file_hash
    from quant_research.lanes.adapters import Context
    from quant_research.lanes.fsta import FSTAResearch
    from quant_research.lanes.fsta_definitions import LANE
    from quant_research.runner import frame_identity
    original = read_json(root/'artifacts/runs/fsta-round02'/LANE/'items/FSTA02-06/result.json')
    start = time.perf_counter()
    adapter = FSTAResearch(LANE, Context(root/'artifacts/snapshots-fsta-v4', initial_cash=100000000))
    targets = {name: adapter.targets('residual_variance', direction) for name, direction in adapter.target_directions.items()}
    for target, details in targets.values():
        adapter.preflight(target, details)
    preparation = time.perf_counter()-start
    preparation_memory = memory()
    cache = RunStore(args.out/'accounts')
    events = RunStore(args.out/'events')
    rows = []; retained = {}; refs = {}
    pipeline_start = time.perf_counter()
    for role, target_key, cost, delay, withdrawal in adapter.account_jobs:
        target, details = targets[target_key]
        ref = original['accounts'][role]
        assert frame_identity(target) == ref['identity']['targets']
        identity = ref['identity']
        aid = ref['account_id']
        t = time.perf_counter()
        if args.mode == 'baseline':
            # The 0.3 runner kept all complete role tables until item evaluation.
            tables, audit = adapter.replay(target, details, cost=cost, delay=delay, withdrawal=withdrawal, account_id=aid)
            replay = time.perf_counter()-t; t1 = time.perf_counter()
            cache.save_account(aid, tables, identity, audit)
            write = time.perf_counter()-t1; t1 = time.perf_counter()
            loaded, _ = cache.load_account(aid, identity, required=True)
            for name, frame in loaded.items():
                pd.testing.assert_frame_equal(frame, tables[name], check_exact=True)
            readback = time.perf_counter()-t1
            retained[role] = tables
            row = {'replay_and_audit_seconds': replay, 'write_seconds': write, 'readback_seconds': readback, 'reused': False}
        else:
            from quant_research.runner import execute_account, account_identity
            from quant_research.core.experiment import canonical_hash
            identity = account_identity(adapter,target,details,cost=cost,delay=delay,withdrawal=withdrawal)
            aid = canonical_hash(identity)
            tables, reference = execute_account(adapter, cache, events, aid, identity, target, details,
                cost=cost, delay=delay, withdrawal=withdrawal, shared_cache=args.account_cache)
            retained[role] = tables
            row = {'reused': reference['reused']}
        refs[role] = {'account_id': aid, 'identity': identity}
        rows.append({'role': role, 'elapsed_seconds': time.perf_counter()-t, 'memory':memory(), **row})
        print(args.mode, role, round(rows[-1]['elapsed_seconds'], 3), flush=True)
    elapsed = time.perf_counter()-pipeline_start
    measured_memory = memory()
    # Verification is outside the performance interval and does not alter its peak.
    retained.clear()
    historical = RunStore(root/'artifacts/runs/fsta-round02/_accounts')
    checked = 0; table_rows = 0
    for role, ref in refs.items():
        actual, _ = cache.load_account(ref['account_id'], ref['identity'], required=True)
        old = original['accounts'][role]
        expected, _ = historical.load_account(old['account_id'], old['identity'], required=True)
        assert set(actual) == set(expected)
        for name, frame in actual.items():
            pd.testing.assert_frame_equal(frame, expected[name], check_exact=True)
            checked += 1; table_rows += len(frame)
    report = {'mode': args.mode, 'package': quant_research.__file__, 'wheel_sha256': file_hash(args.wheel) if args.wheel else None,
        'source_identities': adapter.sources, 'item': 'FSTA02-06', 'roles': rows, 'accounts': refs,
        'preparation_seconds': preparation, 'pipeline_seconds': elapsed, 'total_seconds': preparation+elapsed,
        'memory': measured_memory, 'preparation_memory':preparation_memory,
        'observed_at':datetime.now(timezone.utc).isoformat(),
        'equality': {'status': 'passed', 'tables': checked, 'rows': table_rows, 'check_exact': True},
        'benchmark_sha256': hashlib.sha256(source_bytes).hexdigest(), 'filesystem_cache_state': 'uncontrolled; fresh process, empty account output'}
    write_json(args.out/'measurement.json', report)
    print(json.dumps({k: report[k] for k in ['pipeline_seconds', 'memory', 'equality']}), flush=True)


if __name__ == '__main__':
    main()
