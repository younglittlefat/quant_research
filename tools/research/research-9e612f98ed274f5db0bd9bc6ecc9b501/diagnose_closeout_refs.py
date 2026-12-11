"""Read exact preserved progress/delivery refs and locate local SHA conflicts."""
from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import load_session,reference
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.delivery import progress as native_progress
from collections import defaultdict
import ast
for path in Path(__file__).parent.glob('*.py'):
    ast.parse(path.read_text(encoding='utf-8-sig'),filename=str(path))
l=ledger();body,_,_=load_session(l);progress=native_progress(body,l.status()['state'],ROOT,store=l.store)
write_json(OUT/'closeout-native-progress-with-refs.json',progress)
rows=[]
for source,refs in [('native_progress_current_exact_refs',progress['evidence_refs']),('registered_deliveries',[x['result_ref'] for x in body['deliveries']])]:
    for ref in refs:rows.append({'source':source,'ref':ref})
paths=defaultdict(set);mismatches=[];missing=[];seen=set()
for row in rows:
    ref=row['ref'];paths[ref['path']].add(ref['sha256']);key=(ref['path'],ref['sha256'])
    if key in seen:continue
    seen.add(key);path=Path(ref['path']);path=path if path.is_absolute() else ROOT/path
    if not path.is_file():missing.append(row);continue
    actual=file_hash(path)
    if actual!=ref['sha256']:
        entry={**row,'actual_local_sha256':actual,'local_path':str(path)}
        try:verify_ref(ref,ROOT)
        except Exception as e:entry['verify_error']=str(e)
        mismatches.append(entry)
proof={'run_id':RUN,'task_status':body['status'],'rows':len(rows),'unique_path_sha_refs':len(seen),'local_mismatches':mismatches,'missing_local_refs':missing,'same_path_multiple_sha':{p:sorted(h)for p,h in paths.items()if len(h)>1},'registered_deliveries':body['deliveries'],'progress_ref':reference(OUT/'closeout-native-progress-with-refs.json'),'scope':'Exact current native progress refs and central registered deliveries, preserved before this diagnostic. Public task_progress strips evidence_refs; the initial helper KeyError is retained. First private broad-ref list was transient, so its pre-call bytes are not retroactively fabricated. No account replay, public/runtime edit or timer restart.'}
write_json(OUT/'closeout-ref-diagnostic.json',proof)
write_json(REPORT/'receipts/closeout-ref-diagnostic.json',{'run_id':RUN,'task_status':body['status'],'rows':len(rows),'local_mismatch_count':len(mismatches),'missing_local_count':len(missing),'detail_ref':reference(OUT/'closeout-ref-diagnostic.json')})
print({k:v for k,v in proof.items()if k in ('task_status','rows','unique_path_sha_refs','local_mismatches','same_path_multiple_sha')},flush=True)
