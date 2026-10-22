"""Read-only operation reuse must keep original SQL and every byte check."""
from contextvars import copy_context
import hashlib
from pathlib import Path
from threading import Thread

import pytest

from quant_research.adapters import central
from quant_research.core.experiment import EvidenceError


def fixture(tmp_path, monkeypatch):
    events = []
    content = b'{"funds":0,"missing":null}'
    digest = hashlib.sha256(content).hexdigest()
    original_class = central.CentralStore
    class Cursor:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def execute(self, sql, values):
            events.append(('query', sql, values))
        def fetchone(self): return len(content), 'fixture://'+digest
    class Connection:
        def cursor(self): return Cursor()
        def commit(self): events.append('commit')
        def rollback(self): events.append('rollback')
        def close(self): events.append('close')
    def connect():
        events.append('open')
        return Connection()
    stores = []
    def create():
        value = original_class(archive_root=tmp_path, connect=connect)
        stores.append(value)
        return value
    sample = create()
    target = sample.object_path(digest)
    target.parent.mkdir(parents=True)
    target.write_bytes(content)
    stores.clear()
    monkeypatch.setattr(central, 'CentralStore', create)
    monkeypatch.setenv('QR_STORAGE_BACKEND', 'mysql')
    ref = dict(path=str(tmp_path/'missing-original.json'), sha256=digest)
    return ref, target, events, stores


def test_scope_queries_every_time_commits_every_method_and_does_not_cross_calls(tmp_path, monkeypatch):
    ref, target, events, stores = fixture(tmp_path, monkeypatch)
    with central.read_evidence_operation():
        assert central.resolve_evidence(ref, tmp_path) == target
        with central.read_evidence_operation():
            assert central.resolve_evidence(ref, tmp_path) == target
    assert events.count('open') == events.count('close') == 1
    assert events.count('commit') == 2
    assert len([event for event in events if isinstance(event, tuple)]) == 2
    assert len(stores) == 1 and stores[0]._batch_owner is None
    assert central._EVIDENCE_READ.get() is None
    central.resolve_evidence(ref, tmp_path)
    central.resolve_evidence(ref, tmp_path)
    assert events.count('open') == events.count('close') == 3


def test_changed_CAS_bytes_are_not_cached_and_failure_rolls_back_closes_resets(tmp_path, monkeypatch):
    ref, target, events, stores = fixture(tmp_path, monkeypatch)
    with pytest.raises(EvidenceError, match='missing or changed'):
        with central.read_evidence_operation():
            central.resolve_evidence(ref, tmp_path)
            target.write_bytes(b'X'*target.stat().st_size)
            central.resolve_evidence(ref, tmp_path)
    # resolve's SQL SELECT commits before the physical SHA failure, exactly as
    # before this change. The connection still closes and the scope resets.
    assert events.count('commit') == 2 and events.count('close') == 1
    assert central._EVIDENCE_READ.get() is None and stores[0]._batch_owner is None


def test_SQL_failure_keeps_rollback_and_scope_cleanup(tmp_path, monkeypatch):
    ref, target, events, stores = fixture(tmp_path, monkeypatch)
    original = central.CentralStore
    def failing():
        store = original()
        def query(*args): raise RuntimeError('real SQL failure')
        store.catalog_query = query
        return store
    monkeypatch.setattr(central, 'CentralStore', failing)
    with pytest.raises(RuntimeError, match='real SQL failure'):
        with central.read_evidence_operation():
            central.resolve_evidence(ref, tmp_path)
    assert events == ['open', 'rollback', 'close']
    assert central._EVIDENCE_READ.get() is None


def test_local_only_operation_is_lazy_and_needs_no_SQL_configuration(tmp_path, monkeypatch):
    monkeypatch.delenv('BT_ARCHIVE_ROOT', raising=False)
    def denied(): raise AssertionError('Local evidence must not create a store')
    monkeypatch.setattr(central, 'CentralStore', denied)
    source = tmp_path/'local.json'
    source.write_bytes(b'{}')
    ref = dict(path=str(source), sha256=hashlib.sha256(source.read_bytes()).hexdigest())
    with central.read_evidence_operation():
        assert central.resolve_evidence(ref, tmp_path) == source
    assert central._EVIDENCE_READ.get() is None


def test_inherited_scope_rejects_other_thread_before_SQL(tmp_path, monkeypatch):
    ref, target, events, stores = fixture(tmp_path, monkeypatch)
    errors = []
    def read():
        try: central.resolve_evidence(ref, tmp_path)
        except BaseException as error: errors.append(error)
    with central.read_evidence_operation():
        context = copy_context()
        thread = Thread(target=lambda: context.run(read))
        thread.start()
        thread.join(5)
        assert not thread.is_alive()
    assert len(errors) == 1 and 'cannot cross threads' in str(errors[0])
    assert events == [] and stores == []


def test_existing_same_owner_batch_is_borrowed_and_not_closed_early(tmp_path, monkeypatch):
    ref, target, events, stores = fixture(tmp_path, monkeypatch)
    backend = central.CentralStore()
    monkeypatch.setattr(central, 'CentralStore', lambda: backend)
    with backend.batch_connections():
        with central.read_evidence_operation():
            central.resolve_evidence(ref, tmp_path)
            central.resolve_evidence(ref, tmp_path)
        assert events.count('close') == 0 and backend.batch_connections_active
    assert events.count('open') == events.count('close') == 1
    assert events.count('commit') == 2


def test_injected_resolve_only_fixture_retains_its_existing_interface(tmp_path, monkeypatch):
    ref, target, events, stores = fixture(tmp_path, monkeypatch)
    calls = []
    class ResolveOnly:
        def resolve(self, digest):
            calls.append(digest)
            return target
    monkeypatch.setattr(central, 'CentralStore', ResolveOnly)
    with central.read_evidence_operation():
        assert central.resolve_evidence(ref, tmp_path) == target
        assert central.resolve_evidence(ref, tmp_path) == target
    assert calls == [ref['sha256'], ref['sha256']] and events == []
