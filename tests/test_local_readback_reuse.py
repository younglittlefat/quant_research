"""Counterexamples for the repeated R107 ledger-file hot path."""
from hashlib import sha256

import pandas as pd
import pytest

from quant_research.adapters.readback import FrozenReadback


def reference(path):
    raw = path.read_bytes()
    return dict(path=str(path), sha256=sha256(raw).hexdigest(), bytes=len(raw))


def reader():
    return FrozenReadback(lambda ref: ref['path'])


def test_repeated_ledger_is_read_once_and_projection_is_owned(tmp_path, monkeypatch):
    path = tmp_path / 'book.parquet'
    pd.DataFrame({'cash': [50000., 49000.]}).to_parquet(path)
    ref = reference(path)
    original = type(path).read_bytes
    calls = []
    def read(p):
        calls.append(p)
        return original(p)
    monkeypatch.setattr(type(path), 'read_bytes', read)
    session = reader()
    for _ in range(144):
        frame = session.local_table(ref).to_pandas(use_threads=False)
        assert frame.cash.tolist() == [50000., 49000.]
        frame.iloc[0, 0] = -999.
    assert calls == [path]


def test_second_corrupt_copy_cannot_borrow_first_hash(tmp_path):
    first, second = tmp_path/'first', tmp_path/'second'
    first.write_bytes(b'correct')
    second.write_bytes(b'corrupt')
    ref = reference(first)
    session = reader()
    assert session.local_bytes(ref) == b'correct'
    with pytest.raises(ValueError, match='differs'):
        session.local_bytes(dict(ref, path=str(second)))


def test_size_and_digest_are_checked_after_a_hit(tmp_path):
    path = tmp_path/'data'
    path.write_bytes(b'correct')
    ref = reference(path)
    session = reader()
    session.local_bytes(ref)
    for changed in [dict(ref, bytes=ref['bytes']+1), dict(ref, sha256='0'*64)]:
        with pytest.raises(ValueError, match='differs'):
            session.local_bytes(changed)


def test_new_operation_detects_tamper_and_failed_load_can_retry(tmp_path):
    path = tmp_path/'data'
    path.write_bytes(b'correct')
    ref = reference(path)
    reader().local_bytes(ref)
    path.write_bytes(b'corrupt')
    session = reader()
    with pytest.raises(ValueError, match='differs'):
        session.local_bytes(ref)
    path.write_bytes(b'correct')
    assert session.local_bytes(ref) == b'correct'


def test_changed_ledger_identity_is_not_hidden(tmp_path):
    path = tmp_path/'book.parquet'
    pd.DataFrame({'cash': [50000.]}).to_parquet(path)
    session = reader()
    old = reference(path)
    assert session.local_table(old).to_pandas().cash.iloc[0] == 50000.
    pd.DataFrame({'cash': [-1.]}).to_parquet(path)
    new = reference(path)
    assert new['sha256'] != old['sha256']
    assert session.local_table(new).to_pandas().cash.iloc[0] == -1.
