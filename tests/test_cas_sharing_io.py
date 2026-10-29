from pathlib import Path

import pytest

from quant_research.adapters import cas_io
from quant_research.adapters.central import CentralStore
from quant_research.core.experiment import EvidenceError


def failure(code):
    error = PermissionError('original sharing failure')
    error.winerror = code
    return error


@pytest.mark.parametrize('code', [32, 33])
def test_transient_sharing_preserves_original_bytes(tmp_path, monkeypatch, code):
    source = tmp_path/'account.parquet'
    source.write_bytes(b'unchanged financial bytes')
    store = CentralStore(archive_root=tmp_path/'archive')
    replace = cas_io.os.replace
    calls = []
    def intermittent(a, b):
        calls.append((a, b))
        if len(calls) <= 2:
            raise failure(code)
        replace(a, b)
    monkeypatch.setattr(cas_io.os, 'replace', intermittent)
    result = store.stage_object(source)
    assert store.object_path(result['sha256']).read_bytes() == source.read_bytes()
    assert len(calls) == 3 and len({a for a,b in calls}) == 1
    assert store.measurements['cas_sharing_waits'] == 2
    assert not list((tmp_path/'archive').rglob('*.partial'))


@pytest.mark.parametrize('code', [5, 10048])
def test_other_errors_propagate_without_retry_or_cleanup(tmp_path, monkeypatch, code):
    source, target = tmp_path/'copy.partial', tmp_path/'object'
    source.write_bytes(b'preserve evidence')
    original = failure(code)
    calls = []
    def denied(a,b):
        calls.append((a,b))
        raise original
    monkeypatch.setattr(cas_io.os, 'replace', denied)
    measurements = {}
    with pytest.raises(PermissionError) as caught:
        cas_io.replace_staged_object(source,target,measurements)
    assert caught.value is original and len(calls) == 1
    assert source.read_bytes() == b'preserve evidence' and not target.exists()
    assert measurements == {}


def test_persistent_sharing_is_bounded_and_keeps_primary_error(tmp_path,monkeypatch):
    source, target = tmp_path/'copy.partial', tmp_path/'object'
    source.write_bytes(b'preserve evidence')
    original = failure(32)
    clock = [0.]
    monkeypatch.setattr(cas_io.time,'monotonic',lambda:clock[0])
    monkeypatch.setattr(cas_io.time,'sleep',lambda duration:clock.__setitem__(0,clock[0]+duration))
    def locked(a,b):
        raise original
    monkeypatch.setattr(cas_io.os,'replace',locked)
    measurements = {}
    with pytest.raises(PermissionError) as caught:
        cas_io.replace_staged_object(source,target,measurements,timeout_seconds=.2)
    assert caught.value is original and clock[0] == .2
    assert source.exists() and not target.exists()
    assert measurements['cas_sharing_wait_seconds'] == .2


def test_final_hash_check_still_rejects_corruption(tmp_path, monkeypatch):
    source=tmp_path/'account';source.write_bytes(b'original')
    store=CentralStore(archive_root=tmp_path/'archive')
    def corrupt(a,b,*args,**kwargs):
        Path(b).write_bytes(b'corrupt')
    monkeypatch.setattr(cas_io,'replace_staged_object',corrupt)
    with pytest.raises(EvidenceError,match='archive object is corrupt'):
        store.stage_object(source)
