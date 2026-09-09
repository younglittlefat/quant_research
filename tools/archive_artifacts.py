"""Create or verify the local immutable evidence archive, with safe restore."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import zipfile

from quant_research.adapters.storage import file_hash, read_json, write_json

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ARCHIVE = Path('D:/bt_shared_data/quant_research/initial-v1/evidence.zip')
RECEIPT = ROOT / 'reports/initial-v1/archive_manifest.json'


def stream_hash(stream):
    digest = sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b''):
        digest.update(block)
    return digest.hexdigest()


def verify(path, expected_hash=None):
    archive_hash = file_hash(path)
    if expected_hash is not None and archive_hash != expected_hash:
        raise ValueError('Archive byte identity differs from committed receipt')
    with zipfile.ZipFile(path) as archive:
        index = json.loads(archive.read('ARCHIVE_CONTENTS.json'))
        assert len(archive.namelist()) == len(set(archive.namelist()))
        assert set(archive.namelist()) == set(index['files']) | {'ARCHIVE_CONTENTS.json'}
        for name, ref in index['files'].items():
            relative = PurePosixPath(name)
            if relative.is_absolute() or '..' in relative.parts or ':' in name or '\\' in name:
                raise ValueError('Unsafe archive member')
            assert archive.getinfo(name).file_size == ref['bytes']
            with archive.open(name) as stream:
                if stream_hash(stream) != ref['sha256']:
                    raise ValueError('Archived member hash mismatch: ' + name)
    return archive_hash, index


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--archive', type=Path, default=DEFAULT_ARCHIVE)
    parser.add_argument('--verify-only', action='store_true')
    parser.add_argument('--restore-to', type=Path)
    args = parser.parse_args()
    path = args.archive.resolve()
    if args.verify_only or args.restore_to:
        receipt = read_json(RECEIPT)
        archive_hash, index = verify(path, receipt['archive_sha256'])
    else:
        if path.exists():
            raise FileExistsError('Archive already exists; use --verify-only, never overwrite it')
        files = [p for p in (ROOT / 'artifacts').rglob('*') if p.is_file()
                 and '__pycache__' not in p.parts and p.suffix not in ['.pyc', '.writing']]
        files += list((ROOT / 'dist').glob('*.whl')) + [ROOT / 'requirements-replay.txt']
        assert files and list((ROOT / 'dist').glob('*.whl'))
        index = {'schema': 'quant_research.archive.v1', 'release': 'initial-v1',
                 'effective_run': 'initial-v2', 'files': {}}
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix('.zip.writing')
        with zipfile.ZipFile(temporary, 'x', compression=zipfile.ZIP_DEFLATED,
                             compresslevel=1, allowZip64=True) as archive:
            for p in sorted(files):
                name = p.relative_to(ROOT).as_posix()
                index['files'][name] = {'sha256': file_hash(p), 'bytes': p.stat().st_size}
                archive.write(p, name)
            archive.writestr('ARCHIVE_CONTENTS.json', json.dumps(index, ensure_ascii=False, sort_keys=True))
        archive_hash, restored_index = verify(temporary)
        assert restored_index == index
        # Atomic move only to the already-checked, absent final path.
        if path.exists():
            raise FileExistsError('Destination appeared while creating archive')
        temporary.rename(path)
        write_json(RECEIPT, {
            'schema': index['schema'], 'release': index['release'], 'effective_run': index['effective_run'],
            'archive_path': str(path), 'archive_sha256': archive_hash, 'archive_bytes': path.stat().st_size,
            'file_count': len(index['files']), 'uncompressed_bytes': sum(r['bytes'] for r in index['files'].values()),
            'verified_every_member': True, 'created_at': datetime.now(timezone.utc),
            'storage_scope': 'Independent local archive on drive D; not an off-machine disaster-recovery backup.',
            'includes': ['original and revised snapshots', 'all original and effective accounts and plans',
                         'reviews', 'source/legacy receipts', 'verification', 'wheel', 'runtime dependency pins']})
    if args.restore_to:
        target = args.restore_to.resolve()
        if target.exists() and (not target.is_dir() or any(target.iterdir())):
            raise ValueError('Restore destination must be absent or an empty directory')
        target.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(path) as archive:
            archive.extractall(target)
        for name, ref in index['files'].items():
            assert file_hash(target / name) == ref['sha256']
        print('Restored and verified to', target)
    print(json.dumps({'status': 'passed', 'archive_sha256': archive_hash,
                      'files': len(index['files']), 'archive_bytes': path.stat().st_size}, indent=2))


if __name__ == '__main__':
    main()
