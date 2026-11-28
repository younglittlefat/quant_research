"""Parallel preflight retains the frozen provider's ordered evidence contract."""

from hashlib import sha256
import json
from threading import Event, get_ident

import pytest

from quant_research.adapters import central
from quant_research.continuity.contracts import verify_provider
from quant_research.core.experiment import EvidenceError
from quant_research_backtest_service import historical_trend_provider_io as trend_io
from quant_research_backtest_service.historical_replay_catalog import historical_catalog_scope


def ref(path):
    raw = path.read_bytes()
    return dict(path=str(path), bytes=len(raw), sha256=sha256(raw).hexdigest())


def catalog(tmp_path, *records):
    root = tmp_path / 'objects'
    root.mkdir()
    objects = {}
    for content in records:
        digest = sha256(content).hexdigest()
        path = root / digest[:2] / digest[2:4] / digest
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        objects[digest] = ref(path)
    manifest = tmp_path / 'catalog.json'
    manifest.write_text(json.dumps(dict(schema='backtest_historical_read_catalog_v1', object_root=str(root), objects=objects)))
    return dict(archive_catalog_ref=ref(manifest)), objects


def provider(entry, *dependencies, **fields):
    return dict(entrypoint=entry, function='prepare', config={}, dependencies=list(dependencies), **fields)


def blocked(*args, **kwargs):
    pytest.fail('Threaded checks must not discover a database or borrow an owner-thread read scope')


def test_each_direct_reference_is_read_and_retired_reference_uses_only_same_catalog(tmp_path, monkeypatch):
    content = b'archived provider'
    execution, records = catalog(tmp_path, content)
    archive = next(iter(records.values()))
    retired = {**archive, 'path': str(tmp_path / 'retired.py')}
    local = tmp_path / 'new.py'
    local.write_bytes(b'dependency')
    local_ref = ref(local)
    monkeypatch.setattr(central, '_evidence_read_store', blocked)
    monkeypatch.delenv('QR_STORAGE_BACKEND', raising=False)
    real = trend_io._checked_ref
    calls = []

    def observe(item, workspace, fallback):
        assert central._EVIDENCE_READ.get() is None
        result = real(item, workspace, fallback)
        calls.append((item['path'], str(result)))
        return result

    monkeypatch.setattr(trend_io, '_checked_ref', observe)
    with historical_catalog_scope(execution):
        trend_io.verify_trend_provider(provider(retired, local_ref, local_ref), tmp_path)
    assert calls.count((str(local), str(local.resolve()))) == 2
    assert calls.count((retired['path'], archive['path'])) == 1


def test_same_size_direct_tamper_never_substitutes_an_admitted_archive(tmp_path, monkeypatch):
    execution, _ = catalog(tmp_path, b'abcd')
    original = tmp_path / 'original.py'
    original.write_bytes(b'abcd')
    value = provider(ref(original))
    original.write_bytes(b'abce')
    monkeypatch.setattr(central, '_evidence_read_store', blocked)
    with historical_catalog_scope(execution), pytest.raises(EvidenceError, match='local evidence missing or changed'):
        trend_io.verify_trend_provider(value, tmp_path)


@pytest.mark.parametrize('failure', ('unadmitted', 'missing-object', 'tamper', 'offline'))
def test_retired_original_fails_closed_for_each_archive_error(tmp_path, monkeypatch, failure):
    content = b'input'
    execution, records = catalog(tmp_path, content)
    original = {**next(iter(records.values())), 'path': str(tmp_path / 'retired')}
    path = next(iter(records.values()))['path']
    monkeypatch.setattr(central, '_evidence_read_store', blocked)
    monkeypatch.delenv('QR_STORAGE_BACKEND', raising=False)
    if failure == 'offline':
        monkeypatch.setenv('QR_STORAGE_BACKEND', 'offline')
        error, text = EvidenceError, 'offline evidence is missing'
    elif failure == 'unadmitted':
        original['sha256'] = '0' * 64
        error, text = EvidenceError, 'absent from the admitted read-only catalog'
    elif failure == 'tamper':
        (tmp_path / path).write_bytes(b'inXut')
        error, text = EvidenceError, 'object differs from the admitted catalog'
    else:
        (tmp_path / path).unlink()
        error, text = FileNotFoundError, original['sha256']
    with historical_catalog_scope(execution), pytest.raises(error, match=text):
        trend_io.verify_trend_provider(provider(original), tmp_path)


def test_restorations_and_custom_operator_resolvers_keep_original_scope(tmp_path, monkeypatch):
    execution, _ = catalog(tmp_path, b'other')
    payload = b'restored'
    path = tmp_path / sha256(payload).hexdigest()
    path.write_bytes(payload)
    restored = ref(path)
    execution['restored_source_refs'] = {restored['sha256']: restored}
    retired = {**restored, 'path': str(tmp_path / 'retired')}
    monkeypatch.delenv('QR_STORAGE_BACKEND', raising=False)
    with historical_catalog_scope(execution):
        trend_io.verify_trend_provider(provider(retired), tmp_path)
        path.write_bytes(b'resXored')
        with pytest.raises(EvidenceError, match='restored original evidence bytes differ'):
            trend_io.verify_trend_provider(provider(retired), tmp_path)

    called = []

    class AuthorizedRecorder:
        def resolve(self, digest):
            called.append((get_ident(), digest))
            return path

    with central.read_evidence_operation():
        central._EVIDENCE_READ.get()['store'] = AuthorizedRecorder()
        trend_io.verify_trend_provider(provider(retired, retired), tmp_path)
    assert called == [(get_ident(), restored['sha256'])] * 2


def test_first_declared_error_wins_even_when_later_worker_fails_first(tmp_path, monkeypatch):
    execution, _ = catalog(tmp_path)
    first, later = {'path': 'first', 'sha256': '0' * 64}, {'path': 'later', 'sha256': '1' * 64}
    later_completed = Event()

    def fail(item, *_):
        if item is first:
            assert later_completed.wait(5), 'later check could not run before the first completed'
            raise ValueError('first declared failure')
        later_completed.set()
        raise ValueError('earlier completion must not win')

    monkeypatch.setattr(trend_io, '_checked_ref', fail)
    with historical_catalog_scope(execution):
        with pytest.raises(ValueError, match='first declared failure'):
            trend_io.verify_trend_provider(provider(first, later), tmp_path)
        assert 'ordered_reads' not in central._EVIDENCE_READ.get()


def test_verifier_keeps_original_structure_and_module_mapping_checks(tmp_path, monkeypatch):
    execution, _ = catalog(tmp_path)
    original = tmp_path / 'original.py'
    original.write_bytes(b'asset')
    entry = ref(original)
    invalids = [dict(provider(entry), function='not a function'), provider(entry, dependency_mode='unknown'),
                provider(entry, dependency_modules={'bad name': entry}),
                provider(entry, dependency_modules={'sound_name': entry})]
    assert trend_io.verify_provider is verify_provider
    for value in invalids:
        with pytest.raises(EvidenceError) as original_error:
            verify_provider(value, tmp_path)
        with historical_catalog_scope(execution), pytest.raises(EvidenceError) as parallel_error:
            trend_io.verify_trend_provider(value, tmp_path)
        assert str(original_error.value) == str(parallel_error.value)
