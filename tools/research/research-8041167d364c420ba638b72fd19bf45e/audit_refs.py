"""Read-only recursive local reference audit after a failed closeout."""
from pathlib import Path
import json
from collections import deque
from quant_research.adapters.storage import file_hash, read_json, write_json
from study_v2 import ROOT, RUN, OUT, REPORT

queue=deque([OUT/'session.json', REPORT/'receipts/task-progress.json'])
queue.extend(OUT.glob('*designs.json'))
queue.extend(OUT.glob('*feasibility.json'))
queue.extend((OUT/'campaign').rglob('plan.json'))
queue.extend((OUT/'campaign-supplemental').rglob('plan.json'))
seen_files=set(); seen_refs=set(); bad=[]; absent=[]
def walk(value, source):
    if isinstance(value, dict):
        if isinstance(value.get('path'),str) and isinstance(value.get('sha256'),str):
            p=Path(value['path']); p=p if p.is_absolute() else ROOT/p
            key=(str(p),value['sha256'])
            if key not in seen_refs:
                seen_refs.add(key)
                if not p.is_file():
                    absent.append({'source':str(source), **value})
                else:
                    actual=file_hash(p)
                    if actual!=value['sha256']:
                        bad.append({'source':str(source), **value, 'actual_sha256':actual})
                    elif p.suffix.lower()=='.json':queue.append(p)
        for v in value.values():walk(v,source)
    elif isinstance(value,list):
        for v in value:walk(v,source)
while queue:
    p=queue.popleft()
    if str(p) in seen_files:continue
    seen_files.add(str(p))
    walk(read_json(p),p)
proof={'run_id':RUN,'files_read':len(seen_files),'unique_local_refs':len(seen_refs),
       'mismatched':bad,'absent':absent,'account_reexecutions':0}
write_json(REPORT/'receipts/local-reference-audit.json',proof)
print(json.dumps(proof,ensure_ascii=False,indent=2))
