"""Verify the archived history delivery from main before and after retirement."""
from datetime import datetime, timezone
from pathlib import Path
import argparse

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json


def main(phase):
    root = Path(__file__).resolve().parents[3]
    source = Path('D:/git/quant-research-r7-history')
    if phase == 'after':
        assert not source.exists()
    store = CentralStore()
    receipt = read_json(root/'reports/round7-history/receipt.json')
    bundle = receipt['artifact_bundle_ref']['sha256']
    manifest = read_json(store.resolve(bundle))
    dest = root/'artifacts/research-efficiency-round7/history-readback'
    if not dest.exists():
        store.restore_tree(bundle, dest)
    assert all(file_hash(dest/name) == row['sha256'] for name,row in manifest['files'].items())
    result = read_json(dest/'result.json')
    assert file_hash(dest/'result.json') == receipt['result_ref']['sha256']
    assert store.get('operational_review', receipt['operational_review']['key'],
                     receipt['operational_review']['revision']) is not None
    checked = []
    for item in result['results']:
        if item['status'] == 'restored_exact_old_sha':
            original = item['original']
            actual = store.legacy_document(original['run_id'], original['logical_name'])
            assert file_hash(actual['path']) == actual['sha256'] == original['sha256']
            checked.append(original['sha256'])
    assert len(checked) == 8
    output = root/f'reports/research-efficiency-round7/receipts/history-{phase}-retirement.json'
    assert not output.exists(), 'Preserve an existing verification receipt.'
    write_json(output, {'phase':phase, 'bundle_sha256':bundle, 'files_verified':len(manifest['files']),
        'exact_legacy_documents_verified':len(checked), 'counts':result['counts'],
        'source_exists':source.exists(), 'readback_directory':str(dest), 'new_backtests':0,
        'observed_at_utc':datetime.now(timezone.utc).isoformat()})
    obj = store.stage_object(output); store.register_objects([obj])
    assert file_hash(store.resolve(obj['sha256'])) == obj['sha256']
    print({'phase':phase, 'files':len(manifest['files']), 'receipt_sha256':obj['sha256']})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['before','after'])
    main(parser.parse_args().phase)
