"""Registered engineering recovery of the real trend Base through NAS."""
import argparse
from pathlib import Path
import subprocess
import sys
import time

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.execution import prepare, account_request
from quant_research.core.experiment import canonical_hash
from quant_research.runner import execute_account

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/trend-continuous-v1'
TRIAL = 'TREND-BASE-RECOVERY-02'


def ref(path):
    return {'path': str(Path(path).resolve()), 'sha256': file_hash(path)}


def verify(root):
    request = read_json(root/'request.json')
    provider = request['mandate']['benchmarks']['deployed']
    p = prepare(provider, request, ROOT)
    store = RunStore(root)
    results = {}
    for name, entry in read_json(root/'accounts.json').items():
        tables, _ = store.load_account(entry['account_id'], entry['identity'], required=True)
        results[name] = p['adapter'].audit(tables, p['targets'], 1. if name == 'normal' else 2.)
    write_json(root/'new-process-verification.json', {'status': 'passed', 'accounts': results})
    print('New-process restored account verification passed.')


def main():
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    if TRIAL not in state['trials']:
        ledger.plan({'trial_id': TRIAL, 'direction_id': 'trend-source-base-admission',
            'kind': 'diagnostic', 'stage': 'base_reconciliation',
            'window': {'start': '2020-08-13', 'end': '2026-09-08'},
            'expected': 'Both original stateful Base paths restore all five source tables, retain integer shares and fees, and reconcile cash/NAV to <=0.01 CNY.',
            'falsifier': 'Missing byte identity, unmatched dividend entitlement, fee or lot error, or restored mismatch blocks admission; no result is an alpha finding.',
            'resources': {'seconds': 900., 'data_calls': 0, 'storage_bytes': 134217728},
            'memory_application': 'Use current v2 references; v1 wrong cohort metadata and iter42 closed definitions remain historical. T+2 is not a shifted NAV.',
            'diagnostic_question': 'Can the exact archived production Base be restored and independently audited from this worktree and a new process?',
            'diagnostic_code_ref': ref(Path(__file__)),
            'data_refs': [ref(OUT/'base-recovery/table-provenance.json')]})
    state = ledger.status()['state']
    if state['trials'][TRIAL]['status'] == 'completed':
        print('Already completed; no duplicate attempt or replay.')
        return
    lease = ledger.claim(TRIAL, owner='trend-continuous', lease_seconds=900)
    started = time.perf_counter()
    root = OUT/TRIAL/lease['token']
    root.mkdir(parents=True, exist_ok=False)
    version = state['versions'][state['active_version']]
    mandate = version['mandate']
    request = {'mandate': mandate, 'runtime': version['runtime'], 'lane': 'trend_following',
        'execution': mandate['execution'], 'constraints': mandate['constraints'],
        'window': {'start': '2020-08-13', 'end': '2026-09-08'}}
    write_json(root/'request.json', request)
    provider = mandate['benchmarks']['deployed']
    try:
        p = prepare(provider, request, ROOT)
        store = RunStore(root)
        accounts = {}
        for name, cost in [('normal', 1.), ('cost', 2.)]:
            identity = account_request(request, provider, p, cost, 1)
            _, accounts[name] = execute_account(p['adapter'], store, store, canonical_hash(identity),
                identity, p['targets'], p['details'], cost=cost, delay=1, withdrawal=False)
        write_json(root/'accounts.json', accounts)
        central = CentralStore()
        bundle = central.freeze_tree(root)
        restored = OUT/TRIAL/(lease['token']+'-restored')
        central.restore_tree(bundle['sha256'], restored)
        subprocess.run([sys.executable, '-B', str(Path(__file__)), '--verify', str(restored)], check=True,
                       cwd=ROOT, timeout=120)
        verification = read_json(restored/'new-process-verification.json')
        write_json(root/'recovery-receipt.json', {'bundle': bundle, 'verification': verification,
            'original_source_tables': 10, 'derived_equity_tables': 2,
            'boundary': 'Restored original Base paths only; candidate, T+2 and current signal identity still require admission.'})
        final_bundle = central.freeze_tree(root)
        usage = {'seconds': time.perf_counter()-started, 'data_calls': 0,
                 'storage_bytes': sum(p.stat().st_size for folder in [root, restored] for p in folder.rglob('*') if p.is_file())}
        ledger.finish(lease['token'], outcome={'finding': {'base_recovery': 'passed',
            'source_tables': 10, 'derived_tables': 2, 'candidate_returns_computed': False,
            'current_source_admission': 'pending', 't_plus_2_replay': 'pending'},
            'evidence_refs': [final_bundle, ref(root/'recovery-receipt.json')]}, usage=usage,
            reflection={'observed': 'Two original Base paths and 10 source tables recovered, independently audited and verified in a new process after NAS restoration.',
                'explanation': 'Recomputation from fills, precise corporate actions and recorded holdings reproduces cash/NAV; this validates original paths rather than an altered target proxy.',
                'next_action': 'Register pre-design API permission/full-coverage check and current production input parity; implement T+2 stateful reference before candidate evaluation.',
                'memory_application': 'No retirement of v2 historical scope limits, v1 metadata failure, iter42 economic failures or unknown historical searches.',
                'failure_boundary': 'Recovery cannot establish historical live performance, untouched OOS, candidate effectiveness or unavailable opening data.'})
        write_json(OUT/'handoff.json', ledger.handoff(compact=True))
        print(TRIAL+' completed and archived.', usage)
    except Exception as exc:
        ledger.fail(lease['token'], kind='implementation', reason=type(exc).__name__+': '+str(exc))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify', type=Path)
    args = parser.parse_args()
    verify(args.verify) if args.verify else main()
