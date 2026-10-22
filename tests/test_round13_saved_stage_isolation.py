"""Regressions from the real saved-stage fixture's alias-write escape."""
from contextlib import ExitStack
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import sys
import time
import types
from concurrent.futures import ThreadPoolExecutor
from threading import Event, Lock
from unittest.mock import patch

import pytest

from quant_research.adapters import storage
from quant_research.adapters.central import CentralStore
from quant_research.continuity import session, provider_binding
from quant_research.continuity.models import period_aer


spec = importlib.util.spec_from_file_location(
    '_round13_fixture_test', Path(__file__).resolve().parents[1]/'tools/benchmark_round13_stages.py')
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


def test_closure_readback_keeps_order_and_every_member_when_reads_finish_out_of_order():
    second_started = Event()
    lock = Lock()
    calls = []
    members = [Path('0-book'), Path('1-book'), Path('2-book')]
    sha_by_name = {'0-book': 'a'*64, '1-book': 'b'*64, '2-book': 'a'*64}

    def read(path):
        with lock:
            calls.append(path.name)
        if path.name == '0-book':
            assert second_started.wait(2), 'numbered reads were unexpectedly serialized'
        elif path.name == '1-book':
            second_started.set()
        return dict(path=str(path), sha256=sha_by_name.get(path.name, path.name), bytes=12)

    seen = {}
    with ThreadPoolExecutor(max_workers=3) as executor:
        rows = period_aer._closure_members(read, members, seen, Path('CAS'), executor)
    assert [row['numbered_ref']['path'] for row in rows] == [str(p) for p in members]
    assert calls.count('a'*64) == calls.count('b'*64) == 1
    assert all(calls.count(path.name) == 1 for path in members)
    assert list(seen) == ['a'*64, 'b'*64]
    assert rows[0]['CAS_ref'] == rows[2]['CAS_ref']


@pytest.mark.parametrize('failure', ['SHA', 'bytes', 'read'])
def test_closure_readback_rejects_corrupt_or_unreadable_CAS(failure):
    sha = 'a'*64

    def read(path):
        if path.name == sha and failure == 'read':
            raise OSError('real readback failure')
        return dict(path=str(path), sha256=('b'*64 if path.name == sha and failure == 'SHA' else sha),
                    bytes=(13 if path.name == sha and failure == 'bytes' else 12))

    with ThreadPoolExecutor(max_workers=3) as executor:
        with pytest.raises((AssertionError, OSError)):
            period_aer._closure_members(read, [Path('0-book')], {}, Path('CAS'), executor)


def test_preimported_session_and_provider_writers_cannot_escape_isolation():
    original = storage.write_json
    captured = SimpleNamespace(write_json=original)
    def reject(*args, **kwargs):
        raise RuntimeError('engineering write outside declared output')
    with patch.dict(sys.modules, {'quant_research._fixture_preimported_writer': captured}):
        with ExitStack() as stack:
            names = fixture.isolate_json_writers(stack, original, reject)
            assert {'quant_research.continuity.session',
                    'quant_research.continuity.provider_binding'} <= set(names)
            for module in (storage, session, provider_binding, captured):
                with pytest.raises(RuntimeError, match='outside declared output'):
                    module.write_json('forbidden-session.json', {})
        assert all(module.write_json is original
                   for module in (storage, session, provider_binding, captured))


def test_all_field_comparison_does_not_ignore_report_or_nonfinancial_fields():
    original = {'funds': 0, 'report_ref': {'path': 'frozen', 'sha256': 'old'},
                'automatic_retry': False}
    for changed in ({**original, 'report_ref': {'path': 'new', 'sha256': 'old'}},
                    {**original, 'automatic_retry': True},
                    {**original, 'funds': 0.0}):
        with pytest.raises(AssertionError):
            fixture.exact(original, changed)


def test_ordinary_binder_import_binds_only_producer_clock_and_restores_it(tmp_path):
    path = tmp_path/'fixture_binder.py'
    path.write_text('fixture binder code identity\n', encoding='utf-8')
    module = types.ModuleType('_round13_ordinary_binder')
    module.__file__ = str(path)
    module.time = time
    exec('def bind():\n start = time.perf_counter()\n '
         'sum(i*i for i in range(1000))\n return time.perf_counter()-start\n', module.__dict__)
    original_import = __import__
    with patch.dict(sys.modules, {module.__name__: module}):
        assert original_import(module.__name__).bind() > 0
        outside_start = time.perf_counter()
        with ExitStack() as stack:
            fixture.bind_imported_fixture_clock(stack, module.__name__, fixture.reference(path),
                                                fixture.fixture_time_module())
            assert __import__(module.__name__).bind() == 0
            assert time.perf_counter() > outside_start
        assert module.time is time
        assert __import__ is original_import


def test_ordinary_binder_import_rejects_wrong_code_identity(tmp_path):
    first = tmp_path/'first.py'
    second = tmp_path/'second.py'
    first.write_text('first\n', encoding='utf-8')
    second.write_text('different\n', encoding='utf-8')
    module = types.ModuleType('_round13_wrong_binder')
    module.__file__ = str(second)
    module.time = time
    with patch.dict(sys.modules, {module.__name__: module}), ExitStack() as stack:
        fixture.bind_imported_fixture_clock(stack, module.__name__, fixture.reference(first),
                                            fixture.fixture_time_module())
        with pytest.raises(AssertionError):
            __import__(module.__name__)


def test_catalog_scope_reuses_only_within_call_and_keeps_each_transaction(tmp_path):
    events = []
    class Connection:
        def commit(self): events.append('commit')
        def rollback(self): events.append('rollback')
        def close(self): events.append('close')
    def connect():
        events.append('open')
        return Connection()
    backend = CentralStore(connect=connect, archive_root=tmp_path)
    calls = []
    def materialize(body, workspace):
        calls.append((body, workspace))
        with backend.connection(): pass
        with backend.connection(): pass
        return body
    module = SimpleNamespace(materialize_session_body=materialize)
    value = {'roles': 12, 'NI': 9, 'tables': 63, 'null': None}
    with ExitStack() as stack:
        records = fixture.bind_fixture_catalog_operation(stack, module, backend)
        assert module.materialize_session_body(value, tmp_path) is value
        assert module.materialize_session_body(value, tmp_path) is value
    assert events == ['open', 'commit', 'commit', 'close'] * 2
    assert len(calls) == 2  # No cross-call body or object cache.
    assert [r['connections'] for r in records] == [1, 1]
    assert all(r['status'] == 'completed' for r in records)
    assert backend._batch_owner is None
    assert module.materialize_session_body is materialize


def test_catalog_scope_rolls_back_closes_and_preserves_exception(tmp_path):
    events = []
    class Connection:
        def commit(self): events.append('commit')
        def rollback(self): events.append('rollback')
        def close(self): events.append('close')
    backend = CentralStore(connect=Connection, archive_root=tmp_path)
    def failed(*args):
        with backend.connection():
            raise ValueError('original read failure')
    module = SimpleNamespace(materialize_session_body=failed)
    with ExitStack() as stack:
        records = fixture.bind_fixture_catalog_operation(stack, module, backend)
        with pytest.raises(ValueError, match='original read failure'):
            module.materialize_session_body({}, tmp_path)
    assert events == ['rollback', 'close']
    assert records[0]['status'] == 'failed'
    assert backend._batch_owner is None
