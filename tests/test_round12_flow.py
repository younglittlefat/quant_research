from copy import deepcopy
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, write_json, file_hash
from quant_research.continuity import cell_pipeline, cell_spec
from quant_research.continuity.process_guard import inspect_exact_processes, process_identity
from quant_research.continuity.review_pack import exceptions, make_review_pack
from quant_research.core.experiment import EvidenceError, canonical_hash


def saved(path, value):
    write_json(path, value)
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def test_buffered_serialization_preserves_original_parquet_bytes_and_readback(tmp_path):
    tables = {'normal': pd.DataFrame({'x': [1., None], 'n': [1, 2]}),
              'empty': pd.DataFrame(), 'dated': pd.DataFrame({'x': [2.]}, index=pd.to_datetime(['2024-01-02']))}
    store = RunStore(tmp_path/'new')
    manifest = store.save_account('one', tables, {'test': True}, {'status': 'passed'})
    for name, frame in tables.items():
        original = tmp_path/(name+'.parquet')
        default = isinstance(frame.index, pd.RangeIndex) and frame.index.name is None
        frame.to_parquet(original, index=not default)
        assert original.read_bytes() == (store.root/'accounts/one'/manifest['tables'][name]['file']).read_bytes()
    restored, _ = store.load_account('one', {'test': True}, required=True)
    pd.testing.assert_frame_equal(restored['normal'], tables['normal'], check_exact=True)
    target = store.root/'accounts/one/normal.parquet'
    target.write_bytes(target.read_bytes()+b'changed')
    with pytest.raises(EvidenceError, match='corrupted'):
        store.load_account('one', required=True)


def test_batch_connections_preserve_commit_rollback_and_do_not_reuse_nested_transaction(tmp_path):
    class Connection:
        def __init__(self): self.events = []
        def commit(self): self.events.append('commit')
        def rollback(self): self.events.append('rollback')
        def close(self): self.events.append('close')
    opened = []
    def connect():
        c = Connection(); opened.append(c); return c
    store = CentralStore(connect=connect, archive_root=tmp_path)
    with store.batch_connections():
        with store.connection() as first: pass
        with pytest.raises(ValueError):
            with store.connection() as again:
                assert first is again
                raise ValueError('fault')
        with store.connection() as outer:
            with store.connection() as inner: assert outer is not inner
    assert len(opened) == 2
    assert first.events == ['commit', 'rollback', 'commit', 'close']
    assert opened[1].events == ['commit', 'close']


def test_process_guard_rejects_unknown_children_and_recycled_registered_pid():
    def row(pid, parent):
        return {'ProcessId': pid, 'ParentProcessId': parent, 'ExecutablePath': 'python.exe',
                'CommandLine': 'python task.py', 'CreationDate': '2026-10-21T00:00:00.0000000Z'}
    owner = row(os.getpid(), 1); worker = row(123, os.getpid())
    args = {'owner': process_identity(owner), 'workers': [process_identity(worker)]}
    assert inspect_exact_processes([owner, worker], **args)['workers'] == 1
    with pytest.raises(EvidenceError, match='unknown'):
        inspect_exact_processes([owner, worker, row(124, os.getpid())], **args)
    worker['CreationDate'] += 'changed'
    with pytest.raises(EvidenceError, match='changed'):
        inspect_exact_processes([owner, worker], **args)


def test_review_pack_retains_null_partial_tax_and_targets_and_rejects_failed_audit(tmp_path):
    identity = {'capital': 50000}; aid = canonical_hash(identity)
    mref = saved(tmp_path/'manifest.json', {'identity': identity, 'audit': {'status': 'passed'}, 'tables': {}})
    nref = saved(tmp_path/'numeric.json', {'bridge': True, 'one_day': None, 'partial_fills': 2,
          'unpaid_tax': 8., 'last_target': {'X': .7}, 'ending_holdings': [{'shares': 100}], 'classification': 'unknown'})
    rows = [{'account_id': aid, 'identity': identity, 'manifest_ref': mref, 'numeric_ref': nref}]
    pack = make_review_pack(rows, required_numeric_flags=['bridge'])
    assert pack['accounts'][0]['complete_numeric']['one_day'] is None
    assert {'NULL', 'partial_fills', 'unpaid_tax', 'unknown', 'target_and_actual_holdings_distinct_units'} <= {x['kind'] for x in pack['exceptions']}
    with pytest.raises(EvidenceError, match='bridge'):
        make_review_pack(rows, required_numeric_flags=['missing_bridge'])
    rows[0]['manifest_ref'] = saved(tmp_path/'bad.json', {'identity': identity, 'audit': {'status': 'failed'}})
    with pytest.raises(EvidenceError, match='audit'):
        make_review_pack(rows)


def test_five_cells_saved_stage_resume_never_calls_or_overwrites_completed_stage(tmp_path, monkeypatch):
    result = saved(tmp_path/'saved.json', {'status': 'passed'})
    spec = {'schema': 'research_cell_batch_v1', 'author': '/root', 'purpose': 'engineering_fixture',
            'new_subagents': 0, 'max_workers': 3, 'automatic_retry': False, 'Backtesting_imported75': 'deferred',
            'cells': [{'cell_id': 'cell'+str(i), 'lane': 'bank_fire_cashflow', 'execution_model': 'PeriodFIRE',
                       'cohort': 'cash_start_2024', 'roles': {'candidate': 'original'}, 'definition_ref': result,
                       'base_lineage_ref': result, 'stages': [{'name': 'Source', 'saved_result_ref': result,
                                                            'accepted_status': 'passed'}]} for i in range(5)]}
    spec_ref = saved(tmp_path/'spec.json', spec)
    monkeypatch.setattr(cell_pipeline, 'nas_output', lambda p: Path(p))
    out = tmp_path/'run'
    assert len(cell_pipeline.run_cells(spec_ref, out)['stage_records']) == 5
    before = (out/'begin.json').read_bytes()
    assert len(cell_pipeline.run_cells(spec_ref, out, resume=True)['stage_records']) == 5
    assert (out/'begin.json').read_bytes() == before
    bad = deepcopy(spec); bad['max_workers'] = 4
    with pytest.raises(EvidenceError, match='three'):
        cell_spec.load_spec(saved(tmp_path/'bad-spec.json', bad))
    assert datetime.fromisoformat(cell_pipeline.utc_now()).tzinfo is not None


def test_resume_never_reinvokes_a_started_stage_without_a_success_receipt(tmp_path, monkeypatch):
    frozen = saved(tmp_path/'frozen.json', {'status': 'passed'})
    sentinel = tmp_path/'calls.txt'
    entry = tmp_path/'legacy.py'
    entry.write_text("from pathlib import Path\ndef main(args):\n"
                     "    with Path(args.sentinel).open('a') as output: output.write('called\\n')\n"
                     "    raise ValueError('interrupted after side effect')\n", encoding='utf-8')
    entry_ref = {'path': str(entry), 'sha256': file_hash(entry), 'bytes': entry.stat().st_size}
    request = saved(tmp_path/'request.json', {'sentinel': str(sentinel)})
    spec = {'schema': 'research_cell_batch_v1', 'author': '/root', 'purpose': 'engineering_fixture',
            'new_subagents': 0, 'max_workers': 3, 'automatic_retry': False, 'Backtesting_imported75': 'deferred',
            'cells': [{'cell_id': 'one', 'lane': 'bank_fire_cashflow', 'execution_model': 'PeriodFIRE',
                       'cohort': 'cash_start_2024', 'roles': {'candidate': 'original'}, 'definition_ref': frozen,
                       'base_lineage_ref': frozen, 'stages': [{'name': 'M', 'entrypoint_ref': entry_ref,
                            'request_ref': request, 'call_style': 'namespace',
                            'result_path': str(tmp_path/'never-written.json'), 'accepted_status': 'passed'}]}]}
    spec_ref = saved(tmp_path/'spec.json', spec)
    monkeypatch.setattr(cell_pipeline, 'nas_output', lambda p: Path(p))
    out = tmp_path/'run'
    with pytest.raises(ValueError, match='after side effect'):
        cell_pipeline.run_cells(spec_ref, out)
    before = (out/'begin.json').read_bytes()
    with pytest.raises(EvidenceError, match='STOP without replay'):
        cell_pipeline.run_cells(spec_ref, out, resume=True)
    assert sentinel.read_text().splitlines() == ['called']
    assert (out/'begin.json').read_bytes() == before
    assert (out/'one/M.started.json').exists() and not (out/'one/M.json').exists()


def test_write_failure_preserves_io_error_and_never_publishes_manifest(tmp_path, monkeypatch):
    original_open = Path.open
    def failing_open(path, *args, **kwargs):
        # Account tables are written directly; the manifest written last is the commit point.
        if str(path).endswith('.parquet') and 'w' in (args[0] if args else kwargs.get('mode', 'r')):
            raise OSError('NAS write unavailable')
        return original_open(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', failing_open)
    store = RunStore(tmp_path/'io-fault')
    with pytest.raises(OSError, match='NAS write unavailable'):
        store.save_account('one', {'daily': pd.DataFrame({'x':[1.]})}, {'identity':1}, {'status':'passed'})
    assert not (store.root/'accounts/one/manifest.json').exists()


def test_connection_close_fault_clears_batch_ownership(tmp_path):
    class Connection:
        def commit(self): pass
        def rollback(self): pass
        def close(self): raise OSError('close fault')
    store = CentralStore(connect=Connection, archive_root=tmp_path)
    with pytest.raises(OSError, match='close fault'):
        with store.batch_connections():
            with store.connection(): pass
    assert store._batch_owner is store._batch_connection is None


def test_review_pack_rejects_equal_numeric_value_with_different_identity_type(tmp_path):
    identity={'capital':50000}; aid=canonical_hash(identity)
    mref=saved(tmp_path/'manifest.json',{'identity':{'capital':50000.0},'audit':{'status':'passed'}})
    nref=saved(tmp_path/'numeric.json',{'bridge':True})
    with pytest.raises(EvidenceError, match='NI'):
        make_review_pack([{'account_id':aid,'identity':identity,'manifest_ref':mref,'numeric_ref':nref}])


def test_worker_batch_reuses_one_executor_and_labels_shutdown_clock(tmp_path, monkeypatch):
    from quant_research.continuity import provider_pool
    opened=[]
    class Executor:
        def __init__(self, **kwargs): opened.append(self); self.limit=kwargs['max_workers']
        def __enter__(self): return self
        def __exit__(self, *args): self.closed=True
    pool=object.__new__(provider_pool.ProviderPool)
    pool.fresh=False;pool._batch_executor=None;pool._batch_id=None
    pool.core={'max_workers':3};pool.envelope={'output_root':str(tmp_path/'pool')}
    def run(*args, **kwargs):
        assert pool._batch_executor is opened[0]
        return {'requested':1,'submitted':1,'results':[{'status':'completed','gate_decision':{'allowed':True}}],
                'dispatch_stopped_reason':None}
    monkeypatch.setattr(provider_pool,'ProcessPoolExecutor',Executor)
    monkeypatch.setattr(pool,'_run',run)
    with pool.batch():
        for i in range(5): pool.run([i])
        with pytest.raises(ValueError, match='nested'):
            with pool.batch(): pass
    assert len(opened)==1 and opened[0].limit==3 and opened[0].closed
    assert pool._batch_executor is pool._batch_id is None
    clocks=[json.loads(p.read_bytes()) for p in (tmp_path/'pool').glob('pool-run-*.clock.json')]
    assert len(clocks)==5 and all(c['includes_executor_shutdown'] is False for c in clocks)
    batch=next((tmp_path/'pool').glob('batch-*.clock.json'))
    assert json.loads(batch.read_bytes())['includes_executor_shutdown'] is True
