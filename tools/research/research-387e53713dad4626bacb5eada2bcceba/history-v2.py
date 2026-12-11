from common import *
import json
from quant_research.adapters.central import CentralStore
s=CentralStore();paths=list((ART/'restored-originals/history').rglob('*.md'));resolved=s.resolve_many(file_hash(p) for p in paths);rows=[]
for p in paths:
 assert file_hash(resolved[file_hash(p)])==file_hash(p);n=p.relative_to(ART/'restored-originals/history');rows.append({'name':str(n),'git_ref':ref(ROOT/n),'restored_ref':ref(p)})
write_json(ART/'history-readback-v2.json',{'previous_completed':'research-41c5baf08bbc46178e128f78a08d5189','originals':rows,'queries':[ref(p) for p in ART.glob('search-specific-*.json')],'all_nas_verified':True,'coverage':'bounded precise and adjacent history; not exhaustive novelty','engineering_failure_before_candidates':'history.py after all query/readback completed wrongly assumed raw session JSON top-level previous_completed_run_id; original retained, only summary repaired here, no account'})
print(json.dumps({'ref':ref(ART/'history-readback-v2.json'),'originals':len(rows),'queries':len(list(ART.glob('search-specific-*.json')))}))
