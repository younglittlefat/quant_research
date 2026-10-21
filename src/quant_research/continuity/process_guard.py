"""Exact current tuples; no process is allowed merely by project or ancestry."""
import hashlib
import os

from .cell_spec import need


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
