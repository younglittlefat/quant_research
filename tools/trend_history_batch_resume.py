"""Continue an interrupted dispatch under its unchanged, still-active lease.

The registered worker, source files, contracts and evaluation remain frozen.
Completed packages are reverified; partial accounts use the worker's existing
identity-checked, audited RunStore recovery. Every interruption is preserved.
"""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import os
import subprocess
import sys
import time

from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, runtime_identity, verify_ref
from quant_research.core.experiment import canonical_hash
from trend_history_inventory import ref
from trend_history_worker import central_operation
from trend_history_batch import ROOT, OUT, FILES, evaluate, verify_package


def worker_processes():
    command = ("Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId,"
               "@{Name='worker';Expression={$_.Name -match '^python' -and "
               "$_.CommandLine -match 'trend_history_(batch|worker)'}} | ConvertTo-Json -Compress")
    result = subprocess.run(['powershell', '-NoProfile', '-Command', command],
        capture_output=True, text=True, check=True,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    value = json.loads(result.stdout)
    by_pid = {int(row['ProcessId']): row for row in value}
    # Windows venv python.exe is a launcher that remains the real Python
    # interpreter's parent, with the same command line. It is this dispatch.
    ancestors, current = set(), os.getpid()
    while current in by_pid and current not in ancestors:
        ancestors.add(current)
        current = int(by_pid[current]['ParentProcessId'])
    return [pid for pid, row in by_pid.items() if row['worker'] and pid not in ancestors]


def main(root, batch):
    root = Path(root).resolve()
    require(root.is_relative_to(OUT.resolve()) and (root / 'dispatch.json').is_file(),
            'resume path is not an existing owned dispatch')
    require(not worker_processes(), 'an original or resumed batch process is still alive')
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = central_operation(ledger.status)['state']
    token, trial_id = root.name, root.parent.name
    trial, lease = state['trials'][trial_id], state['lease']
    require(lease and lease['token'] == token and lease['trial_id'] == trial_id and
            trial['status'] == 'running', 'interrupted batch no longer owns the active lease')
    require(datetime.fromisoformat(lease['expires_at']) > datetime.now(timezone.utc),
            'expired lease requires explicit central recovery')
    dispatch = read_json(root / 'dispatch.json')
    require(dispatch['contract_ref'] == trial['legacy_retest_ref'], 'registered contract changed')
    contract = read_json(verify_ref(dispatch['contract_ref'], ROOT))
    for reference in contract['implementation_refs']:
        verify_ref(reference, ROOT)
    require(dispatch['runtime_hash'] == canonical_hash(runtime_identity()), 'frozen core changed')
    require(dispatch['computation_files'] == {n: file_hash(ROOT / 'tools' / n) for n in FILES},
            'frozen implementation changed')
    runtime = read_json(verify_ref(dispatch['runtime_ref'], ROOT))
    for reference in runtime['sources'].values():
        verify_ref(reference, ROOT)
    claimed = next(a['at'] for a in trial['attempts'] if a['token'] == token)
    began = datetime.fromisoformat(claimed)
    elapsed = lambda: (datetime.now(timezone.utc) - began).total_seconds()
    seconds = float(trial['resources']['seconds'])
    require(elapsed() < seconds - 120, 'original reserved time has been exhausted')
    central_operation(lambda: ledger.heartbeat(token, lease_seconds=3600))
    recovery = root / ('recovery-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    recovery.mkdir()
    records = dispatch['named_records']
    unique = {r['policy_hash']: r for r in reversed(records)}
    require(len(unique) == dispatch['unique_policies'], 'original dispatch inventory changed')
    sources = {k: v['sha256'] for k, v in runtime['sources'].items()}
    jobs, partials = [], []
    for record in unique.values():
        identity = dict(policy_hash=record['policy_hash'], cohorts=contract['cohorts'], sources=sources,
            computation_files={'runtime': dispatch['runtime_hash'], **dispatch['computation_files']},
            initial_cash=100000., variants=['normal', 'cost', 'delay'])
        key = canonical_hash(identity)
        request = dict(trial_id=trial_id, token=token, contract_ref=dispatch['contract_ref'],
            runtime_ref=dispatch['runtime_ref'], runtime_hash=dispatch['runtime_hash'],
            computation_files=dispatch['computation_files'], record=record, cohorts=contract['cohorts'],
            package_key=key, work_root=str(OUT / '_work' / key),
            package_path=str(OUT / 'packages' / (key + '.zip')),
            result_path=str(OUT / 'packages' / (key + '.result.json')))
        old_request = root / 'requests' / (key + '.json')
        if old_request.exists():
            require(read_json(old_request) == request, 'resumed request differs from original')
        if not Path(request['result_path']).exists():
            require(not Path(request['package_path']).exists(),
                    'orphan package needs separate byte-preserving inspection before resumption')
            work = Path(request['work_root'])
            if work.exists():
                partials.append(dict(key=key, completed_account_manifests=len(list(work.glob('*/accounts/*/manifest.json'))),
                                     partial_bundle=ledger.store.freeze_tree(work)))
        jobs.append((request, identity))
    receipt = dict(schema='trend_interrupted_dispatch_resume.v1', trial_id=trial_id, token=token,
        observed_at=datetime.now(timezone.utc).isoformat(), original_claimed_at=claimed,
        original_progress=read_json(root / 'progress.json'), original_dispatch_ref=ref(root / 'dispatch.json'),
        original_logs_bundle=ledger.store.freeze_tree(root / 'logs'), partial_accounts=partials,
        resume_code_ref=ref(__file__), cause='Original dispatch and worker processes are absent; no terminal failure receipt exists. Cause is not established.',
        conditions='Same active central lease, unchanged registered worker/core/source/contract identities. No trial, attempt, sample or budget is reset.',
        charging='Full elapsed wall time from the original claim, including the interruption and recovery; all dispatched work and packages remain charged.',
        formula_changed=False, provider_calls=0)
    preflight_error = OUT / 'recovery40-20260912.err'
    if preflight_error.exists():
        receipt['prior_preflight_guard_error_ref'] = ref(preflight_error)
        receipt['prior_preflight_guard_error'] = 'The initial process guard also counted its own Windows venv launcher. No worker or lane mutation occurred before this guard rejected startup.'
    write_json(recovery / 'receipt.json', receipt)
    results, pending, active = {}, [], []
    last_beat = time.perf_counter()
    try:
        for request, identity in jobs:
            result_path = Path(request['result_path'])
            if result_path.exists():
                result = read_json(result_path)
                require(result['summary']['identity'] == identity, 'recovered package identity changed')
                verify_package(result)
                if result.get('archived_package_ref'):
                    verify_ref(result['archived_package_ref'], ROOT)
                else:
                    archive_result(ledger, result, result_path)
                results[request['record']['policy_hash']] = result
            else:
                pending.append(request)
        print(json.dumps(dict(resumed_verified_packages=len(results), remaining=len(pending),
                              preserved_partial_accounts=sum(r['completed_account_manifests'] for r in partials))), flush=True)
        while pending or active:
            require(elapsed() < seconds - 120, 'original batch runtime budget exhausted')
            while pending and len(active) < 8:
                request = pending.pop(0)
                key = request['package_key']
                request_path = recovery / 'requests' / (key + '.json')
                write_json(request_path, request)
                log_path = recovery / 'logs' / (key + '.log')
                log_path.parent.mkdir(parents=True, exist_ok=True)
                handle = log_path.open('x', encoding='utf-8')
                process = subprocess.Popen([sys.executable, '-B', str(ROOT / 'tools/trend_history_worker.py'),
                    '--request', str(request_path)], cwd=ROOT, stdout=handle, stderr=subprocess.STDOUT,
                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                active.append((request, process, handle, log_path))
            finished = [job for job in active if job[1].poll() is not None]
            for request, process, handle, log_path in finished:
                active.remove((request, process, handle, log_path))
                handle.close()
                require(process.returncode == 0, 'resumed original worker failed', log=str(log_path))
                path = Path(request['result_path'])
                result = read_json(path)
                verify_package(result)
                archive_result(ledger, result, path)
                results[request['record']['policy_hash']] = result
                write_json(root / 'progress.json', dict(completed_unique_policies=len(results),
                    total_unique_policies=len(unique), completed_accounts=len(results) * len(contract['cohorts']) * 3,
                    elapsed_seconds=elapsed(), recovery_ref=ref(recovery / 'receipt.json')))
                print(f"Completed policy {request['record']['definition_id']} ({len(results)}/{len(unique)});45 accounts audited", flush=True)
            if time.perf_counter() - last_beat > 30:
                central_operation(lambda: ledger.heartbeat(token, lease_seconds=3600))
                last_beat = time.perf_counter()
            if not finished:
                time.sleep(2)
        rows = evaluate(contract, records, results, root)
        write_json(root / 'package-index.json', {k: dict(package_ref=v['package_ref'],
            archived_package_ref=v['archived_package_ref'], package_key=v['summary']['package_key'],
            identity=v['summary']['identity']) for k, v in results.items()})
        finding = dict(status='inconclusive', execution_status='completed_and_audited', definitions=len(rows),
            unique_policies_including_controls=len(results), cohorts_per_definition=len(contract['cohorts']),
            unique_accounts=len(results) * len(contract['cohorts']) * 3, formal_eligible=0,
            results_ref=ref(root / 'definition-results.json'), package_index_ref=ref(root / 'package-index.json'),
            recovery_ref=ref(recovery / 'receipt.json'),
            remaining_scope='The recent cohorts and selected early, derivative, routing and framework policies remain unfinished.')
        write_json(root / 'summary.json', finding)
        bundle = ledger.store.freeze_tree(root)
        all_bytes = sum(v['work_bytes'] + Path(v['package_ref']['path']).stat().st_size for v in results.values())
        all_bytes += sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
        ledger.finish(token, outcome=dict(finding=finding, evidence_refs=[bundle,
            *[v['archived_package_ref'] for v in results.values()], *[p['partial_bundle'] for p in partials]]),
            usage=dict(seconds=elapsed(), data_calls=0, storage_bytes=all_bytes),
            reflection=dict(pending=True, observed=f'{len(rows)} frozen definitions completed with all cash/share audits.',
                explanation='An interrupted dispatch resumed under its original active lease; full elapsed time and historical work are retained.',
                next_action='Complete the fixed asset, regime and control review before another research batch.',
                memory_application='No retuning, new independent sample, reset budget or erased failure.'))
        write_json(OUT / ('batch-' + batch + '-latest.json'), dict(root=str(root), bundle=bundle,
            finding=finding, contract_ref=dispatch['contract_ref']))
        print(json.dumps(finding), flush=True)
    except BaseException as exc:
        for _, process, handle, _ in active:
            if process.poll() is None:
                process.kill()
                process.wait()
            handle.close()
        write_json(recovery / 'failure.json', dict(type=type(exc).__name__, reason=str(exc)))
        ledger.store.freeze_tree(recovery)
        current = ledger.status()['state']['lease']
        if current and current['token'] == token:
            ledger.fail(token, kind='implementation', reason=type(exc).__name__ + ': ' + str(exc))
        raise


def archive_result(ledger, result, path):
    archive = ledger.store.stage_object(verify_ref(result['package_ref'], ROOT))
    archive['sources'] = ['quant-research:trend-history-capital-v1/packages/' + result['summary']['package_key'] + '.zip']
    ledger.store.register_objects([archive])
    result['archived_package_ref'] = dict(path=str(ledger.store.resolve(archive['sha256'])),
                                         sha256=archive['sha256'], uri=archive['uri'])
    write_json(path, result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', required=True)
    parser.add_argument('--batch', required=True, choices=['pilot', 'remaining', 'corrected'])
    args = parser.parse_args()
    main(args.root, args.batch)
