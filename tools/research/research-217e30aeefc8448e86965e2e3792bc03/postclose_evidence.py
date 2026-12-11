"""Preserve raw closeout logs before independent bundle restore."""
from hashlib import sha256
from shutil import copy2
from quant_research.adapters.storage import write_json
from study import ROOT, OUT, REPORT, RUN

source=ROOT/'artifacts/research-sessions/fire-b04-bootstrap'
target=OUT/'bootstrap-evidence'
rows=[]
for name in ('close.stdout.txt','close.stderr.txt'):
    src=source/name;dst=target/name
    copy2(src,dst)
    digest=sha256(src.read_bytes()).hexdigest()
    assert digest==sha256(dst.read_bytes()).hexdigest()
    rows.append({'name':name,'source':str(src),'bundled_copy':str(dst),'sha256':digest,'bytes':src.stat().st_size})
write_json(REPORT/'receipts/postclose-evidence.json',{'run_id':RUN,'files':rows,
    'note':'Added after central closeout evidence refs froze; independently verified by final NAS artifact bundle restore.'})
print({'postclose_files':len(rows),'bytes':sum(r['bytes'] for r in rows)},flush=True)
