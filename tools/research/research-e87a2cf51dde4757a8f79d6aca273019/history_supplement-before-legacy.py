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
legacy={'I27-risk-parity-contracts.json':'c5d80f27b32283dfd0506822836dfc16567ebda000ace318e34b6c2388dce293','I193-residual-contracts.json':'df773de12239f49af71bdf3f4d4be12451a9c367f1bcd5aec7a3e8b84eb520cf'}
resolved=s.resolve_many(legacy.values())
for name,sha in legacy.items():
 dest=ART/'restored-originals/history'/name;shutil.copyfile(resolved[sha],dest);assert file_hash(dest)==sha;rows.append({'central_exact_sha':sha,'restored_ref':ref(dest)})
write_json(ART/'history-supplement.json',{'originals':rows,'bounded_coverage':True,'all_nas_verified':True})
print(json.dumps({'ref':ref(ART/'history-supplement.json'),'originals':rows},ensure_ascii=False))