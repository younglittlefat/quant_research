"""Copy finished initial CLI stdout bytes into the final research artifact tree."""
from common import *
from quant_research.adapters.storage import file_hash,write_json
from quant_research.continuity.session import reference
src=ROOT/'artifacts/fire-round09-bootstrap';dst=OUT/'bootstrap-original-logs';dst.mkdir(parents=True,exist_ok=True);rows=[]
for p in sorted(src.iterdir()):
 if not p.is_file():continue
 q=dst/p.name
 if not q.exists():q.write_bytes(p.read_bytes())
 assert file_hash(q)==file_hash(p);rows.append({'original_ref':reference(p),'preserved_ref':reference(q)})
write_json(OUT/'bootstrap-log-preservation.json',{'files':rows,'writers_ended':True,'method':'Finished entry handoff/task raw stdout/stderr bytes, not recreated historical tool outputs. Earlier uncovered tool/CPU attribution remains unknown.'})
print('Preserved bootstrap raw logs',len(rows),flush=True)
