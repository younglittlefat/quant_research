"""DRAFT: exact legacy archive payload; resume verifies successful copies.
No admission or speed claim. Workspace and behavior are explicit spec inputs.
"""
from pathlib import Path
from contextlib import nullcontext
import shutil
import time

from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.session import reference as ref


def archive(store, refs, back, out, extra, *, workspace, resume_readback=False):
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
