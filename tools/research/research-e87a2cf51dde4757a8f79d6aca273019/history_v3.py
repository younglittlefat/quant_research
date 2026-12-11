from common import *
import json,shutil
from quant_research.adapters.central import CentralStore
s=CentralStore();paths=[ROOT/p for p in ['reports/research-82363f2af56c47d2acab6975598d0ac5/candidates/AER245-05/plan.md','reports/research-82363f2af56c47d2acab6975598d0ac5/candidates/AER245-05/review.md','reports/research-82363f2af56c47d2acab6975598d0ac5/candidates/AER245-05/interpretive-addendum.md','reports/research-0df4abb9548a4e4192b90a07c4f0f467/candidates/AER230-04/plan.md','reports/research-0df4abb9548a4e4192b90a07c4f0f467/candidates/AER230-04/review.md']];rows=[];resolved=s.resolve_many(file_hash(p) for p in paths)
for p in paths:
 sha=file_hash(p);dest=ART/'restored-originals/history'/p.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(resolved[sha],dest);assert file_hash(dest)==sha;rows.append({'git_ref':ref(p),'restored_ref':ref(dest)})
write_json(ART/'history-supplement-v3.json',{'originals':rows,'previous_ref':ref(ART/'history-supplement-v2.json'),'all_selected_git_nas_verified':True,'candidate_targets_or_returns_computed':False});print(json.dumps({'ref':ref(ART/'history-supplement-v3.json'),'originals':rows},ensure_ascii=False))