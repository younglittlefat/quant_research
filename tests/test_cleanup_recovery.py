import hashlib
import json
from pathlib import Path
import runpy
import subprocess
from types import SimpleNamespace
import zipfile

import pytest

restore = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                             'reports/rust-backtest-migration-20261205/restore_cleanup.py'))['restore']


@pytest.mark.parametrize('source', ['bundle', 'central', 'package'])
def test_restore_without_original_work_directory(tmp_path, source):
    original = b'frozen order fixture'
    sha = hashlib.sha256(original).hexdigest()
    name = 'retired/frozen.json'
    archive = tmp_path/'archive.zip'
    data = tmp_path/'object'
    data.write_bytes(original)
    index = ([dict(paths=[name], sha256=sha, bytes=len(original), location=['bundle'])] if source == 'package'
             else [[name, sha, len(original), source]])
    with zipfile.ZipFile(archive, 'w') as z:
        z.writestr('paths.json', json.dumps(index))
        if source != 'central':
            z.writestr('objects/'+sha, original)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    store = SimpleNamespace(resolve_many=lambda ids, expected_sizes: {ids[0]: archive if ids[0] == digest else data})
    target = tmp_path/'recovered'
    indexes = [(digest, archive.stat().st_size)]
    assert restore(name, target, store, indexes=indexes) == sha
    assert target.read_bytes() == original
    assert restore(name, target, store, indexes=indexes) == sha
    target.write_bytes(b'keep')
    with pytest.raises(FileExistsError):
        restore(name, target, store, indexes=indexes)
    assert target.read_bytes() == b'keep'
    if source == 'central':
        data.write_bytes(b'wrong')
        with pytest.raises(ValueError, match='indexed original'):
            restore(name, target, store, indexes=indexes)
        assert target.read_bytes() == b'keep'


@pytest.mark.parametrize('source', ['git', 'nas'])
def test_restore_from_indexed_original_source(tmp_path, monkeypatch, source):
    name = 'closed/original'
    size_calls = []
    if source == 'git':
        repo = Path(__file__).resolve().parents[1]
        blob = subprocess.check_output(['git', 'rev-parse', 'HEAD:AGENTS.md'], cwd=repo, text=True).strip()
        data = subprocess.check_output(['git', 'cat-file', 'blob', blob], cwd=repo)
        location = ['git', blob]
    else:
        data = b'frozen service plan'
        location = ['nas', 'fixture_', str(tmp_path/'older-instance')]
        retained = tmp_path/'retained-object'
        retained.write_bytes(data)

        def old_store(*, prefix, archive_root):
            assert [prefix, archive_root] == location[1:]

            def resolve_many(ids, *, expected_sizes):
                size_calls.append((ids, expected_sizes))
                return {ids[0]: retained}
            return SimpleNamespace(resolve_many=resolve_many)

        monkeypatch.setitem(restore.__globals__, 'CentralStore', old_store)
    sha = hashlib.sha256(data).hexdigest()
    row = dict(paths=[name], sha256=sha, bytes=len(data), location=location)
    index = tmp_path/'index.zip'
    with zipfile.ZipFile(index, 'w') as archive:
        archive.writestr('paths.json', json.dumps([row]))
    digest = hashlib.sha256(index.read_bytes()).hexdigest()

    def resolve_index(ids, *, expected_sizes):
        assert ids == [digest] and expected_sizes == {digest: index.stat().st_size}
        return {digest: index}

    store = SimpleNamespace(resolve_many=resolve_index)
    indexes = [(digest, index.stat().st_size)]
    target = tmp_path/'output'
    with pytest.raises(ValueError, match='No retained path'):
        restore('missing', target, store, indexes=indexes)
    assert not target.exists()
    assert restore(name, target, store, indexes=indexes) == sha
    assert target.read_bytes() == data
    if source == 'nas':
        assert size_calls == [([sha], {sha: len(data)})]

