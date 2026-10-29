"""DRAFT: exact legacy archive payload; resume verifies successful copies.
No admission or speed claim. Workspace and behavior are explicit spec inputs.
"""
from pathlib import Path
from contextlib import nullcontext
import shutil
import time

from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.session import reference as ref


def archive(store, refs, back, out, extra, *, workspace, resume_readback=False, readback_fraction=1.0):
    if readback_fraction == .05:
        return sampled_archive(store, refs, back, out, extra, workspace=workspace,
                               resume_readback=resume_readback)
    assert readback_fraction == 1.0
    tick = time.perf_counter()
    back, out, workspace = Path(back), Path(out), Path(workspace)
    refs = list({(x['path'], x['sha256']): {'path': x['path'], 'sha256': x['sha256']} for x in refs}.values())
    for row in refs:
        assert file_hash(row['path']) == row['sha256']
    expected = {str(i)+'-'+Path(row['path']).name: row for i, row in enumerate(refs)}
    assert len(expected) == len(refs)
    if back.exists():
        assert resume_readback and back.is_dir()
        assert all(path.is_file() and path.name in {*expected, 'receipt.json'} for path in back.iterdir())
        for path in back.iterdir():
            if path.name in expected:
                assert file_hash(path) == expected[path.name]['sha256'], 'changed saved readback'
    else:
        back.mkdir()
    with nullcontext(store) if store.batch_connections_active else store.batch_connections():
        if out.exists():
            saved = read_json(out)
            assert saved['status'] == 'passed' and saved['files'] == len(refs) and saved['readback'] == str(back)
            assert all(saved[key] == value for key, value in extra.items())
            assert set(saved) == {'status', 'archive', 'files', 'readback', 'seconds', *extra}
            expected_bundle = dict(refs=len(refs), distinct_paths=len({(workspace/row['path']).resolve() for row in refs}), unique_objects=len({row['sha256'] for row in refs}), restored_paths=0)
            assert saved['archive'] == expected_bundle
        else:
            bundle = store.archive_evidence(refs, workspace)
            for i, row in enumerate(refs):
                source = store.resolve(row['sha256'])
                target = back/(str(i)+'-'+Path(row['path']).name)
                if target.exists():
                    assert file_hash(target) == row['sha256']
                else:
                    shutil.copyfile(source, target)
                    assert file_hash(target) == row['sha256']
            write_json(out, {'status': 'passed', 'archive': bundle, 'files': len(refs), 'readback': str(back), 'seconds': time.perf_counter()-tick, **extra})
        for name, row in expected.items():
            assert file_hash(back/name) == row['sha256']
        store.archive_evidence([ref(out)], workspace)
        receipt = back/'receipt.json'
        if receipt.exists():
            assert file_hash(receipt) == file_hash(out)
        else:
            shutil.copyfile(store.resolve(file_hash(out)), receipt)
            assert file_hash(receipt) == file_hash(out)
    print({'receipt': str(out), 'files': len(refs), 'seconds': time.perf_counter()-tick}, flush=True)


def freeze_M(store, root, output):
    """Freeze immutable CAS objects without rewriting the original M directory."""
    root, output = Path(root).resolve(), Path(output)
    tick = time.perf_counter()
    members, objects = {}, {}
    for path in sorted(root.rglob('*')):
        if path.is_file() and '__pycache__' not in path.parts and path.name != 'artifact_bundle.json':
            digest = file_hash(path)
            if digest not in objects:
                objects[digest] = store.stage_object(path, digest)
            members[path.relative_to(root).as_posix()] = objects[digest]
    store.register_objects(objects.values())
    manifest = output/'M-content-manifest.json'
    assert not manifest.exists()
    write_json(manifest, dict(schema='native_M_content_manifest_v1', source_root=str(root), files=members))
    obj = store.stage_object(manifest)
    store.register_objects([obj])
    archive = dict(path=str(manifest), sha256=obj['sha256'], uri=obj['uri'])
    write_json(output/'M-tree-archive.json', archive)
    write_json(output/'M-readback-clock.json', dict(wall_seconds=time.perf_counter()-tick,
        files=len(members), unique_objects=len(objects), restored_files=0,
        correctness_prerequisite='N verifies each M file against this frozen content manifest when reading it.',
        archive_ref=ref(output/'M-tree-archive.json'), manifest_ref=ref(manifest)))
    return root


def sampled_archive(store, refs, back, out, extra, *, workspace, resume_readback=False):
    """Hash every source/CAS write; persist a random 5% selection before readback."""
    import math
    import secrets
    tick = time.perf_counter()
    back, out, workspace = Path(back), Path(out), Path(workspace)
    rows = list({(r['path'], r['sha256']):dict(path=r['path'], sha256=r['sha256']) for r in refs}.values())
    if back.exists():
        assert resume_readback and back.is_dir()
    else:
        back.mkdir()
    selection_path = back/'selection.json'
    if selection_path.exists():
        selection = read_json(selection_path)
        assert selection['refs'] == rows and selection['fraction'] == .05
    else:
        selection = dict(schema='native_PUBLIC_random_readback_v1', fraction=.05, refs=rows,
                         indices=sorted(secrets.SystemRandom().sample(range(len(rows)), math.ceil(.05*len(rows)))))
        write_json(selection_path, selection)
    indices = selection['indices']
    assert len(indices) == len(set(indices)) == math.ceil(.05*len(rows))
    assert all(type(i) is int and 0 <= i < len(rows) for i in indices)
    expected = {str(i)+'-'+Path(rows[i]['path']).name:rows[i] for i in indices}
    assert all(p.is_file() and p.name in {*expected, 'selection.json', 'receipt.json'} for p in back.iterdir())
    with nullcontext(store) if store.batch_connections_active else store.batch_connections():
        objects, distinct, restored = {}, set(), 0
        for row in rows:
            path = (workspace/row['path']).resolve()
            distinct.add(str(path))
            if path.is_file():
                assert file_hash(path) == row['sha256']
            else:
                path = store.resolve(row['sha256'])
                restored += 1
            if row['sha256'] not in objects:
                objects[row['sha256']] = store.stage_object(path, row['sha256'])
        store.register_objects(objects.values())  # original API verifies complete catalog rows
        sources = store.resolve_many(rows[i]['sha256'] for i in indices)
        for name, row in expected.items():
            target = back/name
            if not target.exists():
                shutil.copyfile(sources[row['sha256']], target)
            assert file_hash(target) == row['sha256']
        manifest = dict(schema='native_PUBLIC_content_manifest_v1', refs=rows, objects=objects,
                        selection_ref=ref(selection_path))
        manifest_path = out.with_name(out.stem+'-content-manifest.json')
        if manifest_path.exists():
            assert read_json(manifest_path) == manifest
        else:
            write_json(manifest_path, manifest)
        store.archive_evidence([ref(manifest_path), ref(selection_path)], workspace)
        bundle = dict(refs=len(rows), distinct_paths=len(distinct), unique_objects=len(objects), restored_paths=restored)
        if out.exists():
            result = read_json(out)
            assert result['status'] == 'passed' and result['archive'] == bundle and result['manifest_ref'] == ref(manifest_path)
            assert result['files'] == len(rows) and result['readback_files'] == len(indices)
            assert all(result[key] == value for key,value in extra.items())
        else:
            result = dict(status='passed', archive=bundle, files=len(rows), readback=str(back),
                seconds=time.perf_counter()-tick, manifest_ref=ref(manifest_path), readback_files=len(indices),
                readback_fraction=.05, readback_scope='Random selected files; every source and unique CAS write hashed.', **extra)
            write_json(out, result)
        store.archive_evidence([ref(out)], workspace)
        receipt = back/'receipt.json'
        if not receipt.exists():
            shutil.copyfile(store.resolve(file_hash(out)), receipt)
        assert file_hash(receipt) == file_hash(out)
    return result
