"""Freeze R108 O1 support files to NAS and verify a restore outside the checkout."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import shutil

from ops.backtest_service.admit_research_orders import store_for
from quant_research.adapters.storage import file_hash
from quant_research_backtest_service.daily import daily_release


REPOSITORY_FILES = (
    'reports/blind-oracle-r108-20261211/validation/account-economic-review.md',
    'reports/blind-oracle-r108-20261211/validation/website-projection-ref.json',
    'reports/blind-oracle-r108-20261211/validation/stage1-handoff.md',
    'reports/blind-oracle-r108-20261211/README.md',
    'src/quant_research/core/evaluation.py',
    'src/quant_research/core/live_selection.py',
    'src/quant_research/core/lookahead_diagnostics.py',
    'src/quant_research_observatory/blind_nomination.py',
    'src/quant_research_observatory/blind_research.py',
    'tests/test_observatory_blind_completion.py',
    'tests/test_r108_validation_entry.py',
    'tools/research/blind-oracle-r108-20261211/archive_delivery.py',
    'tools/research/blind-oracle-r108-20261211/continuous_diagnostics.py',
    'tools/research/blind-oracle-r108-20261211/freeze_abd_continuous_targets.py',
    'tools/research/blind-oracle-r108-20261211/freeze_c_followup_targets.py',
    'tools/research/blind-oracle-r108-20261211/prepare_abd_continuous.py',
    'tools/research/blind-oracle-r108-20261211/prepare_c_followup.py',
    'tools/research/blind-oracle-r108-20261211/publish_review.py',
    'tools/research/blind-oracle-r108-20261211/review_abd_continuous.py',
    'tools/research/blind-oracle-r108-20261211/review_accounts.py',
    'tools/research/blind-oracle-r108-20261211/review_c_followup.py',
    'tools/research/blind-oracle-r108-20261211/review_sealed.py',
    'tools/research/blind-oracle-r108-20261211/review_v3.py',
    'tools/research/blind-oracle-r108-20261211/restore_delivery.py',
    'tools/research/blind-oracle-r107-20261211/review_a_accounts.py',
    'tools/research/blind-oracle-r107-20261211/review_b_accounts.py',
)
VALIDATION_FILES = (
    'a-continuous-review.json', 'a-continuous-target-freeze.json', 'a-continuous-targets.json',
    'a-v1-v2-review.json', 'a-v3-review-window-checked.json',
    'b-continuous-review.json', 'b-continuous-target-freeze.json', 'b-continuous-targets.json',
    'b-v1-v2-review.json', 'b-v3-review-window-checked.json',
    'c-continuous-review.json', 'c-early-review.json', 'c-followup-target-freeze.json',
    'c-followup-targets.json', 'c-recent-review.json', 'continuous-diagnostics-final.json',
    'd-continuous-review.json', 'd-continuous-target-freeze.json', 'd-continuous-targets.json',
    'd-v1-v2-review.json', 'd-v3-review-window-checked.json',
)
CLOSEOUT_FILES = (
    'a-v3-closeout/README.md', 'a-v3-closeout/audit-export.json', 'a-v3-closeout/summary.json',
    'b-v3-closeout/README.md', 'b-v3-closeout/audit-export.json', 'b-v3-closeout/summary.json',
    'd-v3-closeout/README.md', 'd-v3-closeout/audit-export.json', 'd-v3-closeout/summary.json',
)


def copy_member(source, package, name, mapping):
    source = source.resolve(strict=True)
    target = package / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    mapping.append({'member': name.as_posix(), 'sha256': file_hash(target), 'bytes': target.stat().st_size})


def main(args):
    settings = json.loads((daily_release() / 'installation.json').read_bytes())
    store = store_for(settings)
    package, restore = args.package.resolve(), args.restore.resolve()
    if package.exists() or restore.exists():
        raise FileExistsError('Package and restore paths must be new')
    package.mkdir(parents=True)
    mapping = []
    for relative in REPOSITORY_FILES:
        copy_member(args.repository / relative, package, Path('checkout') / relative, mapping)
    for name in VALIDATION_FILES:
        copy_member(args.validation / name, package, Path('validation') / name, mapping)
    for name in CLOSEOUT_FILES:
        copy_member(args.validation / name, package, Path('validation') / name, mapping)
    copy_member(args.projection, package, Path('validation/website-projection.json'), mapping)
    copy_member(args.c_review, package, Path('root-combination/v1-review.md'), mapping)
    copy_member(args.c_delivery_ref, package, Path('root-combination/v1-delivery-ref.json'), mapping)
    copy_member(args.c_handoff, package, Path('root-combination/v1-handoff.json'), mapping)
    for name in ('r108a-root-acceptance.json', 'r108b-root-acceptance.json', 'r108d-root-acceptance.json',
                 'freeze/manifest.json', 'freeze/parents.json', 'README.md'):
        copy_member(args.root_report_dir / name, package, Path('root-acceptance') / name, mapping)
    for name in ('design.md', 'freeze.json', 'root-acceptance-ref.json',
                 'root-v1-final-delivery-acceptance.json', 'v1-admission-ref.json'):
        copy_member(args.root_combination_dir / name, package, Path('root-combination') / name, mapping)
    manifest = {'schema': 'qr-r108-o1-portable-delivery-v1', 'created_at': datetime.now(timezone.utc).isoformat(),
                'projection_ref': json.loads((args.repository / REPOSITORY_FILES[1]).read_bytes()),
                'continuous_diagnostics_sha256': file_hash(args.validation / 'continuous-diagnostics-final.json'),
                'members': sorted(mapping, key=lambda row: row['member'])}
    manifest_path = package / 'delivery-manifest.json'
    raw = json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False).encode() + b'\n'
    manifest_path.write_bytes(raw)
    bundle = store.freeze_tree(package)
    archived = json.loads(store.resolve(bundle['sha256']).read_bytes())
    store.restore_tree(bundle['sha256'], restore)
    restored_manifest = json.loads((restore / 'delivery-manifest.json').read_bytes())
    if restored_manifest != manifest:
        raise ValueError('Restored delivery manifest differs')
    for member, record in archived['files'].items():
        restored = restore / member
        if restored.stat().st_size != record['byte_size'] or file_hash(restored) != record['sha256']:
            raise ValueError(f'Restored package member differs: {member}')
    receipt = {'schema': 'qr-r108-o1-portable-readback-v1', 'bundle': bundle,
               'bundle_manifest_sha256': sha256(store.resolve(bundle['sha256']).read_bytes()).hexdigest(),
               'members': len(archived['files']), 'restored_path': str(restore),
               'restored_bytes': sum(item['byte_size'] for item in archived['files'].values()),
               'all_member_hashes_passed': True, 'projection_ref': manifest['projection_ref'],
               'delivery_manifest_sha256': file_hash(restore / 'delivery-manifest.json'),
               'archive_root': settings['archive_root'], 'store_prefix': settings['store_prefix']}
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    with args.receipt.open('xb') as stream:
        stream.write(json.dumps(receipt, ensure_ascii=False, indent=2).encode() + b'\n')
    print(json.dumps(receipt, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', type=Path, required=True)
    parser.add_argument('--validation', type=Path, required=True)
    parser.add_argument('--projection', type=Path, required=True)
    parser.add_argument('--c-review', type=Path, required=True)
    parser.add_argument('--c-delivery-ref', type=Path, required=True)
    parser.add_argument('--c-handoff', type=Path, required=True)
    parser.add_argument('--root-report-dir', type=Path, required=True)
    parser.add_argument('--root-combination-dir', type=Path, required=True)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--restore', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    main(parser.parse_args())
