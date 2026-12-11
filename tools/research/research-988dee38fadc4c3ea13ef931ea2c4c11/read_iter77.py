from pathlib import Path
import shutil,json
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json,file_hash
from quant_research.continuity import session
R=Path.cwd().resolve();A=R/'artifacts/research-sessions/research-988dee38fadc4c3ea13ef931ea2c4c11';s=CentralStore();sha='143da133d4809f963f5a76adae6821163a9eea1e2e4158dd113521c0113062af';p=A/'restored-originals/history/iter77-mechanism-original.csv';shutil.copyfile(s.resolve(sha),p);assert file_hash(p)==sha;print(p.read_text(encoding='utf8'))
paths=[R/'reports/research-c18881ebb6604d86b3753ae5305f2f46/plan.md',R/'reports/research-10e362904ef7407bb915ae3ddf508944/plan.md']
refs=[]
for path in paths:
 sha=file_hash(path);dest=A/'restored-originals/history'/path.relative_to(R);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(s.resolve(sha),dest);assert file_hash(dest)==sha;refs.append(session.reference(dest))
write_json(A/'exact-legacy-readback.json',{'i20_ref':session.reference(A/'restored-originals/history/I20-mechanism-original.txt'),'iter77_ref':session.reference(p),'related_other_lane_plans':refs,'limitation':'精确旧卡与同家族其他lane资料；不是同cohort强账户控制。旧关闭定义保持。'})