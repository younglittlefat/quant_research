"""Move one verified, task-owned external readback directory to D: preservation."""
import argparse
from pathlib import Path
import shutil
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.session import reference

ROOT=Path('D:/git/quant-research').resolve()
SOURCE_PARENT=Path('D:/bt_shared_data/quant_research').resolve()
DEST_PARENT=Path('D:/quant-research-cleanup/20260926/all-lane-research').resolve()
p=argparse.ArgumentParser();p.add_argument('--source',required=True);p.add_argument('--name',required=True)
a=p.parse_args();source=Path(a.source).resolve();target=(DEST_PARENT/a.name).resolve()
assert source.parent==SOURCE_PARENT and source.is_dir(),source
assert target.parent==DEST_PARENT and not target.exists(),target
receipt=ROOT/'reports/all-lane-research-20260926/receipts'/(a.name+'-preservation.json')
assert not receipt.exists()
files={f.relative_to(source).as_posix():file_hash(f) for f in source.rglob('*') if f.is_file()}
assert files
shutil.move(str(source),str(target));assert not source.exists()
assert all(file_hash(target/name)==digest for name,digest in files.items())
write_json(receipt,{'status':'preserved','source':str(source),'destination':str(target),
                   'files_deleted':0,'file_count':len(files),'file_sha256':files,
                   'scope':'Temporary readback copies only; original source snapshots, account evidence and NAS objects retained.'})
store=CentralStore();refs=[reference(receipt),reference(Path(__file__))]
store.archive_evidence(refs,ROOT);store.resolve_many(r['sha256'] for r in refs)
print('Preserved external readback:',source.name,len(files),'files')
