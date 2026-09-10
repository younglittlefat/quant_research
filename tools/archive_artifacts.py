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
    parser.add_argument('--release',choices=['initial-v1','second-pass-v1'],default='initial-v1')
    args = parser.parse_args()
    receipt_path=ROOT/'reports'/args.release/'archive_manifest.json'
    path = (Path('D:/bt_shared_data/quant_research')/args.release/'evidence.zip' if args.release!='initial-v1' and args.archive==DEFAULT_ARCHIVE else args.archive).resolve()
    if args.verify_only or args.restore_to:
        receipt = read_json(receipt_path)
        archive_hash, index = verify(path, receipt['archive_sha256'])
    else:
        if path.exists():
            raise FileExistsError('Archive already exists; use --verify-only, never overwrite it')
        roots=[ROOT/'artifacts'] if args.release=='initial-v1' else [ROOT/'artifacts/review/second-pass-v1',ROOT/'artifacts/snapshots-v3',ROOT/'artifacts/verification/post-initial-review',ROOT/'tests',ROOT/'examples',ROOT/'tools']
        files = [p for folder in roots for p in folder.rglob('*') if p.is_file()
                 and '__pycache__' not in p.parts and p.suffix not in ['.pyc', '.writing']]
        files += list((ROOT / 'dist').glob('*.whl')) + [ROOT / 'requirements-replay.txt']
        assert files and list((ROOT / 'dist').glob('*.whl'))
        index = {'schema': 'quant_research.archive.v1', 'release': args.release,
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
        write_json(receipt_path, {
            'schema': index['schema'], 'release': index['release'], 'effective_run': index['effective_run'],
            'archive_path': str(path), 'archive_sha256': archive_hash, 'archive_bytes': path.stat().st_size,
            'file_count': len(index['files']), 'uncompressed_bytes': sum(r['bytes'] for r in index['files'].values()),
            'verified_every_member': True, 'created_at': datetime.now(timezone.utc),
            'storage_scope': 'Independent local archive on drive D; not an off-machine disaster-recovery backup.',
            'base_archive': None if args.release=='initial-v1' else read_json(RECEIPT)['archive_path'],
            'base_archive_sha256': None if args.release=='initial-v1' else read_json(RECEIPT)['archive_sha256'],
            'includes': ['original and revised snapshots', 'all original and effective accounts and plans','reviews', 'source/legacy receipts', 'verification', 'wheel', 'runtime dependency pins'] if args.release=='initial-v1' else ['v3 snapshots (complete)','second-pass review and two diagnostic accounts','both wheels','runtime pins','tools/tests/examples; original accounts require base archive']})
    if args.restore_to:
        target = args.restore_to.resolve()
        if target.exists() and (not target.is_dir() or any(target.iterdir())):
            raise ValueError('Restore destination must be absent or an empty directory')
        target.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(path) as archive:
            archive.extractall(target)
        for name, ref in index['files'].items():
            assert file_hash(target / name) == ref['sha256']
        write_json(ROOT/'reports'/args.release/'archive_restore_manifest.json',{'status':'passed','archive_sha256':archive_hash,'restored_directory':str(target),'verified_files':len(index['files']),'verified_bytes':sum(r['bytes'] for r in index['files'].values()),'actual_extraction_and_every_file_hash':True})
        print('Restored and verified to', target)
    print(json.dumps({'status': 'passed', 'archive_sha256': archive_hash,
                      'files': len(index['files']), 'archive_bytes': path.stat().st_size}, indent=2))


if __name__ == '__main__':
    main()
