"""Registered offline build of fresh source-bound production scans."""
from pathlib import Path
import subprocess
import sys
import time

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref

from trend_native_runtime import stage

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/trend-continuous-v1'
TRIAL = 'TREND-NATIVE-SOURCE-13'


def ref(path):
    return {'path': str(Path(path).resolve()), 'sha256': file_hash(path)}


def main():
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    admission = read_json(OUT/'source-admission-latest.json')['admission_ref']
    dependencies = [ref(ROOT/'tools/trend_native_runtime.py'), admission,
        ref(OUT/'base-recovery/frozen_inputs.zip'), ref(OUT/'base-recovery/legacy_engine.zip'),
        ref(OUT/'base-recovery/repository_source.zip'), ref(OUT/'current-base-latest.json'),
        ref(OUT/'native-lease-preclaim-failure.json'), ref(OUT/'native-import-failure.json')]
    if TRIAL not in state['trials']:
        ledger.plan({'trial_id': TRIAL, 'direction_id': 'trend-source-base-admission', 'kind': 'diagnostic',
            'stage': 'source_check', 'window': {'start': '2020-08-13', 'end': '2026-09-08'},
            'expected': 'All 1472 production signal dates execute on admitted new sources; exact historical support bytes are verified and fresh scans are archived independently from old scans.',
            'falsifier': 'Any native error, source mismatch, scan date gap or historical-support mismatch blocks executable-data admission before any candidate design.',
            'resources': {'seconds': 7200., 'data_calls': 0, 'storage_bytes': 536870912},
            'memory_application': 'Retain TREND-NATIVE-SOURCE-11 abandoned before claim due invalid lease; no data or signal was computed. Use renewable leases. New factor precision prevents old-cache reuse; memoize only portfolio-independent scans.',
            'diagnostic_question': 'Can the exact native production function consume every admitted current Base input prefix and build a complete new-source scan cache?',
            'diagnostic_code_ref': ref(__file__), 'data_refs': dependencies,
            'repair_of': 'TREND-NATIVE-SOURCE-12',
            'repair_reason': 'Extract exact backtesting and strategies library bytes from the frozen parent; isolated import check now resolves without the live legacy repository.',
            'repair_refs': [ref(OUT/'native-import-failure.json')]})
    state = ledger.status()['state']
    if state['trials'][TRIAL]['status'] == 'completed':
        print('Already completed; no duplicated build.')
        return
    for reference in dependencies+[state['trials'][TRIAL]['diagnostic_code_ref']]:
        verify_ref(reference, ROOT)
    lease = ledger.claim(TRIAL, owner='trend-continuous', lease_seconds=3600)
    root = OUT/TRIAL/lease['token']
    root.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    try:
        runtime = stage(root, OUT/'base-recovery', verify_ref(admission, ROOT))
        log = open(root/'native-child.log', 'w', encoding='utf-8')
        child = subprocess.Popen(['D:/miniconda3/envs/backtesting/python.exe', '-B', str(ROOT/'tools/trend_native_runtime.py'),
            '--runtime', str(root/'runtime.json')], cwd=ROOT, creationflags=subprocess.CREATE_NO_WINDOW,
            stdout=log, stderr=subprocess.STDOUT)
        while True:
            try:
                code = child.wait(timeout=30)
                if code:
                    raise RuntimeError('Native scan child failed with exit code '+str(code))
                break
            except subprocess.TimeoutExpired:
                if time.perf_counter()-started > 6800:
                    child.kill()
                    child.wait()
                    raise RuntimeError('Native scan exceeded frozen wall-time limit')
                ledger.heartbeat(lease['token'], lease_seconds=3600)
        log.close()
        receipt = {'status': 'passed', 'runtime_ref': ref(root/'runtime.json'),
            'new_scans_ref': ref(root/'new-scans.parquet'), 'native_signal_dates': len(runtime['dates'])-1,
            'candidate_designs': 0, 'candidate_returns': 0, 'full_account_readiness': 'pending independent stateful account replay'}
        write_json(root/'receipt.json', receipt)
        bundle = CentralStore().freeze_tree(root)
        ledger.finish(lease['token'], outcome={'finding': receipt, 'evidence_refs': [bundle, ref(root/'receipt.json')]},
            usage={'seconds': time.perf_counter()-started, 'data_calls': 0,
                   'storage_bytes': sum(p.stat().st_size for p in root.rglob('*') if p.is_file())},
            reflection={'observed': 'Every current Base date consumed actual new market inputs through the unchanged archived production function.',
                'explanation': 'The old scan cache remains bound to its original repaired market bytes; only new scans use the new source projection.',
                'next_action': 'Validate full cash/share replay against original Base, then run new-source normal, cost and T+2 accounts and wider data sentinels.',
                'memory_application': 'Keep all source and implementation failures. Native scan success does not establish candidate profitability.',
                'failure_boundary': 'Historical first release, opening depth, future confirmation and shadow evidence remain uncertified.'})
        write_json(OUT/'native-runtime-latest.json', {'runtime_ref': ref(root/'runtime.json'), 'bundle': bundle})
        print('Complete native source cache archived.', flush=True)
    except Exception as exc:
        ledger.fail(lease['token'], kind='implementation', reason=type(exc).__name__+': '+str(exc))
        raise


if __name__ == '__main__':
    main()
