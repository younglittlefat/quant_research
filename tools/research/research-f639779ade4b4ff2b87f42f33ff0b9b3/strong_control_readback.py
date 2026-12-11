"""Restore supplementary native bundles to independent paths and hash-check them."""
from pathlib import Path
import json
import sys
ROOT=Path.cwd().resolve();RUN='research-f639779ade4b4ff2b87f42f33ff0b9b3'
ART=ROOT/'artifacts/research-sessions'/RUN
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity import session
central=CentralStore();results={}
for index in (1,2):
    item='AER236-%02d'%index
    folder=ART/'strong-controls'/item
    bundle=read_json(folder/'bundle-ref.json')
    restored=central.restore_tree(bundle['sha256'],ART/'nas-readback'/'strong-controls'/item)
    original=read_json(folder/'native-evaluation'/'result.json')
    copy=read_json(Path(restored['path'])/'result.json')
    assert original==copy
    expected=original['account_manifest_refs']
    for key,manifest_ref in expected.items():
        assert file_hash(manifest_ref['path'])==manifest_ref['sha256'],key
        if key.startswith('matched:'):
            rel=Path('run/accounts')/original['static_account_refs'][key]['account_id']/'manifest.json'
            assert file_hash(Path(restored['path'])/rel)==manifest_ref['sha256'],key
    results[item]={'bundle':bundle,'restore_receipt':restored,
        'result_ref':session.reference(folder/'native-evaluation'/'result.json'),
        'review_ref':session.reference(ROOT/'reports'/RUN/'strong-controls'/item/'review.md'),
        'account_manifest_refs':expected,
        'readback_result_sha256':file_hash(Path(restored['path'])/'result.json')}
write_json(ART/'strong-controls'/'nas-readback.json',results)
print(json.dumps({k:{'files':v['restore_receipt']['files'],
                    'result_sha256':v['result_ref']['sha256'],
                    'review_sha256':v['review_ref']['sha256']}
                  for k,v in results.items()},ensure_ascii=False))