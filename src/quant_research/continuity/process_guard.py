"""Exact current tuples; no process is allowed merely by project or ancestry."""
import hashlib
import os
import json
from pathlib import Path
import time

from .cell_spec import need


def wait_for_original_guard(guard_module, output_root, *, notice=print):
    """Resume the guard check after an external STOP, never replay a stage.

    Only the frozen guard's explicit unexpected-process exception is waitable.
    Its complete inventory check must pass before this function returns.
    """
    from .cell_spec import nas_output
    root = nas_output(output_root)
    root.mkdir(parents=True, exist_ok=True)
    interruptions = 0
    prior_interruptions = sum(1 for _ in root.glob('external-STOP-*.json'))
    started = time.perf_counter()
    while True:
        try:
            proof = guard_module.no_financial_process()
            if interruptions:
                notice(json.dumps(dict(event='original_guard_resumed', interruptions=interruptions,
                    wait_seconds=time.perf_counter()-started, financial_stage_replayed=False)), flush=True)
            return proof
        except guard_module.UnexpectedPythonProcessError as exc:
            interruptions += 1
            evidence = exc.process_evidence
            path = root/('external-STOP-'+str(time.time_ns())+'.json')
            path.write_text(json.dumps(dict(schema='native_batch_external_guard_STOP_v1',
                evidence=evidence, interruption=prior_interruptions+interruptions, financial_stage_replayed=False,
                allowlist_changed=False), ensure_ascii=False, indent=2), encoding='utf-8')
            notice(json.dumps(dict(event='external_guard_STOP_waiting', PID=evidence['PID'],
                report=str(path), user_environment_notice=prior_interruptions+interruptions > 2,
                financial_stage_replayed=False)), flush=True)
            # Observe the captured PID's actual exit, rather than reattempting
            # either a computation or the same failed guard every five seconds.
            import subprocess
            while True:
                captured = subprocess.check_output(['pwsh', '-NoProfile', '-NonInteractive', '-Command',
                    'Get-CimInstance Win32_Process -Filter "ProcessId='+str(int(evidence['PID']))+
                    '" | Select-Object ProcessId,@{Name="CreationDate";Expression={$_.CreationDate.ToString("o")}} | ConvertTo-Json -Compress'],
                    text=True, encoding='utf-8-sig', timeout=30)
                if not captured.strip():
                    break
                current = json.loads(captured)
                if current['CreationDate'] != evidence['creation_date']:
                    break
                time.sleep(5)


def process_identity(row):
    command = row.get('CommandLine') or ''
    return {'PID': int(row['ProcessId']), 'parent_PID': int(row['ParentProcessId']),
            'executable': row.get('ExecutablePath'), 'creation_date': row.get('CreationDate'),
            'command_line_sha256': hashlib.sha256(command.encode('utf-8')).hexdigest()}


def inspect_exact_processes(rows, *, owner, workers=(), services=()):
    """All Python rows are checked, including unrelated desktop processes.

    Registered worker tuples must have been observed after spawn and bind this
    owner. Unknown children and changed/recycled PIDs fail just like outsiders.
    """
    need(owner['PID'] == os.getpid(), 'current Root owner required')
    need(len(workers) <= 3, 'worker limit exceeded')
    expected = [owner, *workers, *services]
    need(len({r['PID'] for r in expected}) == len(expected), 'duplicate process identity')
    for worker in workers:
        need(worker['parent_PID'] == owner['PID'], 'worker is not an inspected direct child')
    observed = {int(r['ProcessId']): process_identity(r) for r in rows}
    need(len(observed) == len(rows) and owner['PID'] in observed, 'incomplete process snapshot')
    permitted = {r['PID']: r for r in expected}
    for pid, row in observed.items():
        need(pid in permitted and row == permitted[pid] and row['executable'] and row['creation_date'],
             'unknown or changed Python process; STOP: ' + str(pid))
    need(all(r['PID'] in observed for r in workers), 'registered worker disappeared')
    return {'status': 'passed', 'checked_processes': len(observed), 'workers': len(workers),
            'future_process_authorized': False, 'scope': 'whole captured Python inventory'}
