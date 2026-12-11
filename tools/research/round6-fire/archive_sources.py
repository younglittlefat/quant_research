"""Make the exact original v3 research snapshots independently recoverable."""
from pathlib import Path
import json
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json, Snapshot

ROOT=Path(__file__).resolve().parents[3]
SOURCE=Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
store=CentralStore()
bundle=store.freeze_tree(SOURCE)
destination=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback')/('source-v3-'+bundle['sha256'][:16])
if not destination.exists():back=store.restore_tree(bundle['sha256'],destination)
else:
    m=read_json(store.resolve(bundle['sha256']))
    for name,row in m['files'].items():assert file_hash(destination/name)==row['sha256']
    back={'path':str(destination),'files':len(m['files']),'manifest_sha256':bundle['sha256']}
identities={}
for domain in ('fire','stocks'):
    original=Snapshot(SOURCE/domain);restored=Snapshot(destination/domain)
    assert original.identity==restored.identity
    identities[domain]=restored.identity
receipt={'source_bundle':bundle,'readback':back,'source_identities':identities,'restored_identity_matches':True}
write_json(ROOT/'reports/round6-fire/receipts/source-archive.json',receipt)
print(json.dumps(receipt),flush=True)
