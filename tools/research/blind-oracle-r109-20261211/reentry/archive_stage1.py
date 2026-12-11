"""Archive owned C2 preparation files and verify portable readback outside checkout."""
from datetime import datetime, timezone
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil

from prepare_targets import ROOT, OUT, REPORT, checked, encoded, bytes_ref
from ops.backtest_service.admit_research_orders import store_for
from quant_research_backtest_service.daily import daily_release


def main(stage='stage1'):
    store=store_for(json.loads((daily_release()/'installation.json').read_bytes()))
    package=OUT.parent/f'reentry-{stage}-package'
    restore=OUT.parent/f'reentry-{stage}-readback'
    if package.exists() or restore.exists():
        raise FileExistsError('Preserve existing package; do not overwrite evidence')
    package.mkdir(parents=True)
    paths=[]
    for folder in (REPORT,Path(__file__).resolve().parent):
        for source in sorted(folder.rglob('*') if stage!='stage1' else folder.iterdir()):
            if source.is_file() and '__pycache__' not in source.parts:
                paths.append((source,Path('checkout')/source.relative_to(ROOT)))
    for source in sorted(OUT.rglob('*') if stage!='stage1' else OUT.glob('*.json')):
        if source.is_file() and source.suffix in ('.json','.parquet'):
            paths.append((source,Path('evidence')/source.relative_to(OUT)))
    members=[]
    for source,member in paths:
        dest=package/member
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,dest)
        members.append({'member':member.as_posix(),**bytes_ref(dest.read_bytes())})
    manifest=dict(schema='qr-r109-c2-portable-package-v1',stage=stage,created_at=datetime.now(timezone.utc).isoformat(),
                  members=members,scope='close-only' if stage=='stage1' else 'five complete V1 comparisons, reviews and locked top three')
    (package/'manifest.json').write_bytes(encoded(manifest))
    bundle=store.freeze_tree(package)
    archived=json.loads(store.resolve(bundle['sha256']).read_bytes())
    store.restore_tree(bundle['sha256'],restore)
    assert (restore/'manifest.json').read_bytes()==(package/'manifest.json').read_bytes()
    for name,record in archived['files'].items():
        actual=bytes_ref((restore/name).read_bytes())
        assert actual=={'sha256':record['sha256'],'bytes':record['byte_size']},name
    receipt=dict(schema='qr-r109-c2-portable-readback-v1',stage=stage,bundle=bundle,
                 all_member_hashes_passed=True,members=len(archived['files']),restored_path=str(restore),
                 root_delivery_files=['reports/blind-oracle-r109-20261211/reentry',
                                      'tools/research/blind-oracle-r109-20261211/reentry'])
    (REPORT/(stage+'-delivery-ref.json')).write_bytes(encoded(receipt))
    print(json.dumps(receipt,ensure_ascii=False,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage',choices=['stage1','v1','v1-final','followup'],default='stage1')
    main(parser.parse_args().stage)
