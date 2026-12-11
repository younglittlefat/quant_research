"""Copy task-specific raw command/source evidence into the NAS-bound artifact tree."""
from hashlib import sha256
from pathlib import Path
from shutil import copy2
from quant_research.adapters.storage import write_json
from study import ROOT, OUT, REPORT, RUN

source=ROOT/'artifacts/research-sessions/fire-b04-bootstrap'
target=OUT/'bootstrap-evidence'
target.mkdir(parents=True,exist_ok=True)
rows=[]
for src in sorted(source.iterdir()):
    if not src.is_file():
        raise RuntimeError(f'unexpected non-file evidence: {src}')
    dst=target/src.name
    copy2(src,dst)
    original=sha256(src.read_bytes()).hexdigest()
    restored=sha256(dst.read_bytes()).hexdigest()
    assert original==restored
    rows.append({'name':src.name,'source':str(src),'bundled_copy':str(dst),
                 'sha256':original,'bytes':src.stat().st_size})
receipt={'run_id':RUN,'source_dir':str(source),'artifact_copy_dir':str(target),
         'files':rows,'file_count':len(rows),'total_bytes':sum(r['bytes'] for r in rows),
         'note':'Raw preclose task commands, scripts, successes and failures copied byte-for-byte; archive restore verifies the full artifact tree.'}
write_json(REPORT/'receipts/bootstrap-evidence.json',receipt)
print({'file_count':len(rows),'total_bytes':receipt['total_bytes'],'artifact_copy':str(target)},flush=True)
