"""Archive the actual Round6 root input captures and their original failures."""
from pathlib import Path
import shutil
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json


def main():
    root = Path(__file__).resolve().parents[3]
    art = root / 'artifacts/research-efficiency-round6'
    receipt = root / 'reports/research-efficiency-round6/receipts/fire-inputs.json'
    if receipt.exists():
        raise RuntimeError('Preserve the completed archive identity.')
    payload = art / 'input-publication'
    sources = []
    for name in ('fire-2026-inputs', 'fire-2026-raw', 'fire-2026-raw-extra'):
        sources.extend(p for p in (art / name).rglob('*') if p.is_file())
    sources.extend((root / 'tools/research/round6-engineering').glob('*.py'))
    for source in sources:
        target = payload / source.relative_to(root)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    code_refs = read_json(art / 'fire-2026-inputs/legacy-runtime/context-recovery-v2/receipt.json')['code_refs']
    for ref in code_refs:
        source = Path(ref['path'])
        assert file_hash(source) == ref['sha256']
        target = payload / 'legacy-source' / source.relative_to('D:/git/backtesting')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    store = CentralStore()
    archive = store.freeze_tree(payload)
    manifest = read_json(store.resolve(archive['sha256']))
    restored_root = art / 'input-readback'
    restored = store.restore_tree(archive['sha256'], restored_root)
    assert all(file_hash(restored_root / name) == row['sha256'] for name, row in manifest['files'].items())
    body = {'run_id': 'round6-fire-inputs-20260920', 'lane': 'bank_fire_cashflow',
            'status': 'input_reconstruction_not_research_delivery', 'archive': archive,
            'files_verified': restored['files'], 'code_commit': subprocess.check_output(
                ['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip(),
            'limitation': 'Current retained provider versions and exact original signal. '
                          'Per-strategy causality, listings and actual account admission remain separate.',
            'production_changed': False, 'new_candidate_count': 0}
    key = 'cross_lane/round6-fire-inputs-20260920'
    revision = store.put('operational_review', key, body)
    assert store.get('operational_review', key, revision) == (body, revision)
    write_json(receipt, {'record_key': key, 'revision': revision, 'archive': archive,
                         'files_verified': restored['files'], 'all_sha_equal': True,
                         'production_changed': False, 'new_candidate_count': 0})
    obj = store.stage_object(receipt)
    store.register_objects([obj])
    assert file_hash(store.resolve(obj['sha256'])) == obj['sha256']
    print({'files_verified': restored['files'], 'archive_sha256': archive['sha256'],
           'receipt_sha256': obj['sha256'], 'revision': revision})


if __name__ == '__main__':
    main()
