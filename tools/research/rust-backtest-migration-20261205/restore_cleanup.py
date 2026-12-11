"""Restore one retained D:/cleanup file by its original relative path."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

from quant_research.adapters.central import CentralStore
from quant_research_backtest_service.admission import publish_once

INDEXES = (
    ('ee65890638bb110b7dc3333e7b52dae878cc75f32f6fd7650eee286df8bb4c5d', 5778760),
    ('dc6b8b78c4cc9d23a36cb6f50fd010969a52858f991bee7dd3297ce73647bfde', 61449663),
    ('831ff63745993591fd678c6c4a94d7f7efc1000fb67aa8c79541a5a6c73afb37', 751708438),
)


def object_path(store, sha, size):
    return store.resolve_many([sha], expected_sizes={sha: size})[sha]


def restore(name, output, store, *, indexes=INDEXES):
    for index, size in indexes:
        with zipfile.ZipFile(object_path(store, index, size)) as archive:
            for row in json.loads(archive.read('paths.json')):
                if isinstance(row, dict):
                    if name not in row['paths']:
                        continue
                    sha, length, location = row['sha256'], row['bytes'], row['location']
                else:
                    path, sha, length, source = row
                    if path != name:
                        continue
                    location = source.split(':', 1)
                if location == ['bundle']:
                    data = archive.read('objects/' + sha)
                elif location[0] == 'git':
                    repo = Path(__file__).resolve().parents[2]
                    data = subprocess.check_output(['git', 'cat-file', 'blob', location[1]], cwd=repo)
                else:
                    source = store
                    if location[0] == 'nas':
                        source = CentralStore(prefix=location[1], archive_root=location[2])
                    elif location != ['central']:
                        raise ValueError('Unknown archive location')
                    data = object_path(source, sha, length).read_bytes()
                if len(data) != length or hashlib.sha256(data).hexdigest() != sha:
                    raise ValueError('Recovered bytes differ from the indexed original')
                publish_once(output, data)
                return sha
    raise ValueError('No retained path named ' + name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('relative_path')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    print(restore(args.relative_path.replace(chr(92), '/'), args.output, CentralStore()))

