"""Restore an existing R108 O1 NAS bundle and verify every member."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from ops.backtest_service.admit_research_orders import store_for
from quant_research.adapters.storage import file_hash
from quant_research_backtest_service.daily import daily_release


def main(args):
    settings = json.loads((daily_release() / 'installation.json').read_bytes())
    store = store_for(settings)
    manifest_path = store.resolve(args.bundle_sha256)
    manifest = json.loads(manifest_path.read_bytes())
    if manifest.get('schema') != 1 or not isinstance(manifest.get('files'), dict):
        raise ValueError('NAS object is not a content-tree bundle')
    restored = args.destination.resolve()
    store.restore_tree(args.bundle_sha256, restored)
    total_bytes = 0
    for name, record in manifest['files'].items():
        path = restored / name
        if path.stat().st_size != record['byte_size'] or file_hash(path) != record['sha256']:
            raise ValueError(f'Restored package member differs: {name}')
        total_bytes += record['byte_size']
    receipt = {'schema': 'qr-r108-o1-portable-readback-v1', 'completed_at': datetime.now(timezone.utc).isoformat(),
               'bundle_sha256': args.bundle_sha256, 'bundle_manifest_bytes': manifest_path.stat().st_size,
               'members': len(manifest['files']), 'restored_bytes': total_bytes,
               'restored_path': str(restored), 'all_member_hashes_passed': True,
               'archive_root': settings['archive_root'], 'store_prefix': settings['store_prefix']}
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    with args.receipt.open('xb') as stream:
        stream.write(json.dumps(receipt, ensure_ascii=False, indent=2).encode() + b'\n')
    print(json.dumps(receipt, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle-sha256', required=True)
    parser.add_argument('--destination', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    main(parser.parse_args())
