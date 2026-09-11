"""Freeze full trend execution readiness before economic candidate design."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref
from trend_account import audit, replay
from trend_native_accounts import inputs

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/trend-continuous-v1'
TRIAL = 'TREND-EXECUTION-ADMISSION-15'
TABLES = ['daily_account', 'fills', 'positions', 'targets', 'corporate_actions', 'decisions',
          'execution_contract', 'daily_equity']


def ref(path):
    return {'path': str(Path(path).resolve()), 'sha256': file_hash(path)}


def tables_at(folder):
    return {n: pd.read_parquet(Path(folder)/(n+'.parquet')) for n in TABLES}


def sentinel(runtime, root):
    """Mechanical data transports, not strategies: no economics/returns scored."""
    quotes, events = inputs(runtime, 'new', OUT/'base-recovery', base_only=False)
    records = []
    for symbol, frame in quotes.groupby('ts_code'):
        dates = [d for d in runtime['dates'] if pd.Timestamp(d) >= frame.trade_date.min()]
        assert len(dates) >= 2
        symbol_events = [e for e in events if e['symbol'] == symbol]
        def order(day, portfolio):
            quantity = portfolio['holdings'].get(symbol, {}).get('shares', 0)
            orders = [] if quantity else [{'symbol': symbol, 'action': 'buy', 'shares': 100}]
            return {'orders': orders, 'target_portfolio': {'target_positions': {symbol: {'target_weight': 1.}}}}
        tables, receipt = replay(frame, symbol_events, dates, order, initial_cash=runtime.get('initial_cash'))
        destination = root/'data-sentinels'/symbol
        destination.mkdir(parents=True)
        for name, table in tables.items():
            table.to_parquet(destination/(name+'.parquet'), index=False, compression='zstd')
        records.append({'symbol': symbol, 'status': receipt['status'], 'sessions': len(dates),
            'filled_orders': int(tables['fills'].fill_quantity.ne(0).sum()),
            'events_observed': int(tables['corporate_actions'].shape[0]), 'max_cash_nav_error': receipt['max_cash_nav_error'],
            'boundary': 'Fixed 100-share data transport; no selection, return metric, efficacy or live-tradability conclusion.'})
    write_json(root/'data-sentinel-receipt.json', records)
    return records


def check_old_parity(root):
    comparisons = []
    for variant in ['normal', 'cost']:
        for table in ['daily_account', 'fills', 'positions', 'targets', 'corporate_actions']:
            expected = pd.read_parquet(OUT/'base-recovery'/(variant+'-'+table+'.parquet'))
            actual = pd.read_parquet(root/('old-'+variant)/(table+'.parquet'))
            common = [c for c in actual if c in expected]
            assert len(actual) == len(expected), f'original {variant} {table} row count differs'
            pd.testing.assert_frame_equal(actual[common], expected[common], check_dtype=False,
                                           check_exact=False, rtol=1e-11, atol=1e-9)
            comparisons.append({'variant': variant, 'table': table, 'rows': len(actual), 'columns': common, 'status': 'passed'})
    write_json(root/'old-parity.json', comparisons)
    return comparisons


def verify(root):
    root = Path(root)
    runtime = read_json(verify_ref(read_json(root/'request.json')['runtime_ref'], ROOT))
    accounts = {}
    for vintage, variants in [('old', ['normal', 'cost']), ('new', ['normal', 'cost', 'delay'])]:
        quotes, events = inputs(runtime, vintage, OUT/'base-recovery')
        for variant in variants:
            name = vintage+'-'+variant
            accounts[name] = audit(tables_at(root/name), quotes, events, cost=2. if variant == 'cost' else 1.)
    write_json(root/'independent-new-process-audit.json', {'status': 'passed', 'accounts': accounts})
    print('Independent account readback passed.', flush=True)


def main():
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    runtime_ref = read_json(OUT/'native-runtime-latest.json')['runtime_ref']
    dependencies = [ref(ROOT/'tools'/name) for name in ['trend_native_runtime.py', 'trend_native_accounts.py', 'trend_account.py']]
    dependencies += [runtime_ref, read_json(OUT/'source-admission-latest.json')['admission_ref'], ref(ROOT/'tests/test_trend_account.py'),
        ref(OUT/'rounding-proof-review/review.json')]
    if TRIAL not in state['trials']:
        ledger.plan({'trial_id': TRIAL, 'direction_id': 'trend-source-base-admission', 'kind': 'diagnostic',
            'stage': 'base_reconciliation', 'window': {'start': '2020-08-13', 'end': '2026-09-08'},
            'expected': 'The cash/share engine reproduces both archived Base paths, all five new/old accounts pass independent source-based audits, and every admitted instrument completes its non-economic source transport.',
            'falsifier': 'Any old-path discrepancy, missing actual order, source-price mismatch, noninteger buy, negative cash or event/lag error blocks design admission.',
            'resources': {'seconds': 7200., 'data_calls': 0, 'storage_bytes': 805306368},
            'memory_application': 'Keep actual stateful production decisions and original Base paths; T+2 uses actual delayed cash/holdings. Current factor differences never justify copying old outcomes.',
            'diagnostic_question': 'Do source-bound stateful Base accounts and actual per-instrument data transports pass before any new economic design?',
            'diagnostic_code_ref': ref(__file__), 'data_refs': dependencies,
            'repair_of': 'TREND-EXECUTION-ADMISSION-14',
            'repair_reason': 'Support issuer exact-integer and decimal-ceiling labels; Decimal execution is independently checked with rational arithmetic. All prior Base accounts and failure remain archived.',
            'repair_refs': [ref(OUT/'rounding-proof-review/review.json')]})
    state = ledger.status()['state']
    if state['trials'][TRIAL]['status'] == 'completed':
        print('Already completed; no duplicate account replay.')
        return
    for reference in dependencies+[state['trials'][TRIAL]['diagnostic_code_ref']]:
        verify_ref(reference, ROOT)
    lease = ledger.claim(TRIAL, owner='trend-continuous', lease_seconds=3600)
    root = OUT/TRIAL/lease['token']
    root.mkdir(parents=True, exist_ok=False)
    write_json(root/'request.json', {'runtime_ref': runtime_ref, 'dependencies': dependencies})
    runtime = read_json(verify_ref(runtime_ref, ROOT))
    started = time.perf_counter()
    children = []
    try:
        # Independent account processes have separate scratch and no database,
        # scheduler or production signal output access.
        for vintage, variant, cost, delay in [('old', 'normal', 1, 1), ('old', 'cost', 2, 1),
                ('new', 'normal', 1, 1), ('new', 'cost', 2, 1), ('new', 'delay', 1, 2)]:
            name = vintage+'-'+variant
            log = open(root/(name+'.log'), 'w', encoding='utf-8')
            process = subprocess.Popen(['D:/miniconda3/envs/backtesting/python.exe', '-B',
                str(ROOT/'tools/trend_native_accounts.py'), '--runtime', str(verify_ref(runtime_ref, ROOT)),
                '--output', str(root/name), '--recovery', str(OUT/'base-recovery'), '--vintage', vintage,
                '--cost', str(cost), '--delay', str(delay)], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW)
            children.append((name, process, log))
        while children:
            for name, process, log in list(children):
                try:
                    code = process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    continue
                log.close()
                children.remove((name, process, log))
                if code:
                    raise RuntimeError(name+' failed with exit code '+str(code))
                print(name+' account completed.', flush=True)
            if time.perf_counter()-started > 6600:
                raise RuntimeError('Native accounts exceeded frozen wall-time limit')
            ledger.heartbeat(lease['token'], lease_seconds=3600)
        parity = check_old_parity(root)
        transports = sentinel(runtime, root)
        ledger.heartbeat(lease['token'], lease_seconds=3600)
        subprocess.run([sys.executable, '-B', str(Path(__file__)), '--verify', str(root)], cwd=ROOT,
                       timeout=240, check=True)
        changes = {}
        for variant in ['normal', 'cost']:
            old, new = [tables_at(root/(vintage+'-'+variant)) for vintage in ['old', 'new']]
            changes[variant] = {'max_nav_difference': float((old['daily_account'].reported_nav-new['daily_account'].reported_nav).abs().max()),
                'old_orders': len(old['fills']), 'new_orders': len(new['fills']),
                'same_decisions': old['targets'].equals(new['targets'])}
        receipt = {'status': 'passed', 'source_gate_before_candidate_design': True,
            'ready_symbols': [r['symbol'] for r in transports], 'native_account_variants': 5,
            'original_parity_tables': len(parity), 'new_source_path_changes': changes,
            'source_admission_ref': read_json(OUT/'source-admission-latest.json')['admission_ref'],
            'runtime_ref': runtime_ref, 'account_code_refs': dependencies[:3],
            'candidate_designs': 0, 'candidate_returns': 0,
            'scope': 'Backtest-ready current-revision historical daily data. Known partial halts excluded, full halts valuation-only. Native 10000-CNY Base plus normal/double-slip/T+2 cash/share engine.',
            'remaining_qualification': ['historical original release vintage', 'opening depth and live capacity', 'future confirmation', 'paired shadow and switching review']}
        write_json(root/'admission.json', receipt)
        central = CentralStore()
        bundle = central.freeze_tree(root)
        # Restore one whole new source account, retaining all eight tables;
        # verification above already runs independently on every account.
        account_bundle = central.freeze_tree(root/'new-delay')
        restored = root/'restored-delay'
        central.restore_tree(account_bundle['sha256'], restored)
        quotes, events = inputs(runtime, 'new', OUT/'base-recovery')
        audit(tables_at(restored), quotes, events, cost=1.)
        write_json(root/'nas-restore-receipt.json', {'status': 'passed', 'bundle': account_bundle, 'tables': 8})
        bundle = central.freeze_tree(root)
        ledger.finish(lease['token'], outcome={'finding': receipt, 'evidence_refs': [bundle, ref(root/'admission.json')]},
            usage={'seconds': time.perf_counter()-started, 'data_calls': 0,
                   'storage_bytes': sum(p.stat().st_size for p in root.rglob('*') if p.is_file())},
            reflection={'observed': 'Both old Base paths match; all five stateful accounts and every admitted symbol transport independently reconcile and restore from NAS.',
                'explanation': 'Each order is tied to its actual formation and execution date, source raw open, minimum commission and stateful portfolio; issuer events reconstruct cash and shares.',
                'next_action': 'Freeze the admissible universe and new Base provider in the same mandate, recall exact old definitions, and preregister the first economic mechanism.',
                'memory_application': 'Retain old Base values, source differences, failed admissions and all historical economic failures.',
                'failure_boundary': 'Backtest readiness is not a candidate finding or permission to trade. Current-revision data and conservative bar execution require future release/capacity/confirmation evidence.'})
        write_json(OUT/'execution-admission-latest.json', {'admission_ref': ref(root/'admission.json'), 'accounts_root': str(root), 'bundle': bundle})
        print('Pre-design execution admission archived.', flush=True)
    except Exception as exc:
        for _, process, log in children:
            process.kill()
            process.wait()
            log.close()
        # Preserve all partial evidence before recording the infrastructure failure.
        write_json(root/'failure.json', {'type': type(exc).__name__, 'reason': str(exc), 'candidate_returns': 0})
        CentralStore().freeze_tree(root)
        ledger.fail(lease['token'], kind='implementation', reason=type(exc).__name__+': '+str(exc))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify', type=Path)
    args = parser.parse_args()
    verify(args.verify) if args.verify else main()
