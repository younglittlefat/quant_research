from common import *
import shutil,json
from quant_research.adapters.central import CentralStore
s=CentralStore(); paths=[ROOT/p for p in [
'reports/research-64b679907d8e4af49b0eaa4af5e28a16/candidates/AER220-03/plan.md',
'reports/research-a0fb832845a44cfcad8f14e8856aaf9e/candidates/AER241-03/plan.md',
'reports/research-3ca2a28961a14363ab020bab0fbc892d/candidates/AER226-05/plan.md',
'reports/research-d0cdf2d5405b44b0bc19731a2ddba6c7/candidates/AER228-05/plan.md',
'reports/research-f639779ade4b4ff2b87f42f33ff0b9b3/candidates/AER236-03/plan.md',
'reports/research-10e362904ef7407bb915ae3ddf508944/plan.md',
'reports/research-10e362904ef7407bb915ae3ddf508944/candidates/risk_parity/review.md',
'reports/research-10e362904ef7407bb915ae3ddf508944/candidates/volume_direction/review.md']]
paths=[p for p in paths if p.exists()]; resolved=s.resolve_many(file_hash(p) for p in paths); rows=[]
for p in paths:
 sha=file_hash(p); dest=ART/'restored-originals/history'/p.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(resolved[sha],dest);assert file_hash(dest)==sha;rows.append({'git_ref':ref(p),'restored_ref':ref(dest)})
write_json(ART/'history-supplement-v2.json',{'originals':rows,'bounded_coverage':True,'all_selected_git_nas_verified':True,'legacy_sha_restore_failure_preserved':ref(ART/'history_supplement.command.json'),'legacy_gap':'two legacy SHA records have no registered NAS object; do not claim originals restored, use actually restored Trend57 ERC and volume originals for explicit known family status.'})
print(json.dumps({'ref':ref(ART/'history-supplement-v2.json'),'originals':rows},ensure_ascii=False))
