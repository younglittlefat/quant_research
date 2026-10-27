"""Bounded NAS owner/connection/workload checks, without financial dispatch."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from quant_research.adapters.central import CentralStore
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.owner_lock import exclusive_owner, OwnerAlreadyRunning
from round13_fixture_storage import fixture_output_root
from observe_native_batch import workload
from run_native_fire_batch import save, read


def main(path):
    q = json.loads(path.read_bytes())
    assert q['author'] == '/root' and q['production_writes_authorized'] is False
    root = fixture_output_root(q['output_root'])
    assert not root.exists()
    root.mkdir(parents=True)
    save(root/'input-ref.json', reference(path))
    (root/'executed-validator.py').write_bytes(Path(__file__).read_bytes())
    child_source = root/'owned-lock-test-child.py'
    child_source.write_text(
        'from quant_research.continuity.owner_lock import exclusive_owner\n'
        'import sys,os\n'
        'with exclusive_owner(sys.argv[1],metadata={"owned_fixture":True}):\n'
        ' print("ready",flush=True)\n'
        ' if sys.argv[2]=="crash": os._exit(7)\n'
        ' sys.stdin.readline()\n', encoding='utf8')
    lock = root/'owner.lock'
    checks = []
    with (root/'child.stderr.log').open('x', encoding='utf8') as error:
        child = subprocess.Popen([sys.executable, '-u', '-B', str(child_source), str(lock), 'normal'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=error, text=True,
            creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            assert child.stdout.readline().strip() == 'ready'
            try:
                with exclusive_owner(lock, metadata={'second_owner':True}):
                    raise AssertionError('A second owner acquired a live NAS lock')
            except OwnerAlreadyRunning:
                checks.append('live_owner_rejected_by_actual_NAS_OS_lock')
            entry_request = save(root/'refused-owner-input.json', dict(author='/root',
                owner_lock_path=str(lock), output_root=str(root/'must-not-exist'),
                purpose='engineering_fixture', parameters=dict(fixture_root=str(root))))
            with (root/'refused-owner.stderr.log').open('x', encoding='utf8') as stderr:
                refused = subprocess.run([sys.executable, '-u', '-B',
                    str(Path(__file__).with_name('run_native_owner.py')),
                    '--entry', str(Path(__file__).with_name('run_native_fire_batch.py')),
                    '--input', entry_request['path']], stdout=subprocess.PIPE, stderr=stderr,
                    text=True, creationflags=subprocess.CREATE_NO_WINDOW)
            assert refused.returncode != 0 and not (root/'must-not-exist').exists()
            assert 'OwnerAlreadyRunning' in (root/'refused-owner.stderr.log').read_text('utf8')
            checks.append('actual_main_launcher_refuses_before_entry_or_ledger')
        finally:
            child.communicate('\n', timeout=15)
    assert child.returncode == 0
    with exclusive_owner(lock, metadata={'normal_reacquire':True}):
        checks.append('normal_release_reacquired')
    crashed = subprocess.run([sys.executable, '-u', '-B', str(child_source), str(lock), 'crash'],
        capture_output=True, text=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)
    assert crashed.returncode == 7 and 'ready' in crashed.stdout
    with exclusive_owner(lock, metadata={'stale_reacquire':True}):
        checks.append('owned_test_process_abrupt_exit_releases_stale_lock_without_PID_scan')

    class Connection:
        def __init__(self): self.values=[]
        def commit(self): pass
        def rollback(self): pass
        def close(self): pass
    created=[]
    def connect():
        result=Connection(); created.append(result); return result
    store=CentralStore(connect=connect,archive_root=root)
    observed=[]
    with store.batch_connections():
        for number in range(4):
            with store.connection() as con:
                observed.append(number); con.values.append(number)
        assert len(created)==store.measurements['connections']==1
        assert created[0].values==observed==[0,1,2,3]
        try:
            with store.batch_connections(): pass
        except Exception as failure:
            assert 'nested connection batches' in str(failure)
        else:
            raise AssertionError('Original nested connection gate lost')
    checks.append('one_parent_connection_for_four_original_transactions_nested_gate_retained')
    sample=workload(q['M_N_result_ref'],q['preparation_ref'])
    assert len(sample['cells'])==9 and not sample['unknown_work']
    workload_ref=save(root/'M-workload.json',sample)
    checks.append('nine_real_FIRE_M_workloads_from_original_worker_cache_receipts')
    result=dict(status='passed', checks=checks, workload_ref=workload_ref,
        stub_transaction_connections=store.measurements['connections'],
        real_production_MySQL_connection_count='Not measured by stub test; next production batch must record it.',
        financial_calls=0, production_writes=0, external_process_discovery=False)
    save(root/'result.json',result)
    print(json.dumps(result,ensure_ascii=False),flush=True)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,required=True)
    main(parser.parse_args().input)
