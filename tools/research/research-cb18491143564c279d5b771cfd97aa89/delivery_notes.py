"""Actual final research inventory and parent readonly receipts, before task close."""
from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
from datetime import datetime,timezone
import shutil
parent=Path('D:/git/quant-research-fire-ten-20261002-parent');s=CentralStore();refs=[]
for rel in ['reports/fire-ten-rounds-20261002/receipts/round-04/valuation-and-control-interpretation.json',
            'artifacts/fire-ten-rounds-20261002/round-04-second-zero-mark-check.json',
            'artifacts/fire-ten-rounds-20261002/round-04-source-value-interpretation.json']:
    src=parent/rel
    if not src.exists():continue
    sha=file_hash(src);dest=OUT/'parent-audit-readback'/sha/src.name;dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists():shutil.copyfile(src,dest)
    assert file_hash(dest)==sha
    obj=s.stage_object(dest,expected=sha);s.register_objects([obj]);assert file_hash(s.resolve(sha))==sha
    refs.append({'original_path':str(src),'path':str(dest),'sha256':sha,'registered_resolved':True})
write_json(REPORT/'receipts/parent-valuation-control-checks.json',{'observed_at_utc':datetime.now(timezone.utc).isoformat(),'refs':refs})
dirs=[ROOT,OUT,ROOT/'artifacts/research-sessions'/(RUN+'-readback'),ROOT/'artifacts/research-sessions'/(RUN+'-final-readback'),ROOT/'artifacts/fire72-bootstrap']
write_json(REPORT/'receipts/temporary-paths.json',{'worktree':str(ROOT),'branch':'codex/fire-ten-20261002-04','paths':[{'path':str(p),'purpose':'Own round research evidence/readback; parent handles postacceptance preservation','exists_at_preclose':p.exists()} for p in dirs],
 'future_seal_stdout':str(ROOT/'artifacts'/(RUN+'-stable-seal.stdout.txt')),'disposition':'No deletion/move/merge by child; writer ownership returns after own commit.'})
with (REPORT/'process-deviations.md').open('a',encoding='utf8') as f:
    f.write('\n最终研究核对N=M=R=5，五不同机制/五完整比较，无候选账户失败或同机制重算。130角色路径对应110唯一campaign账户/110物理manifest；account_result152条含111新计算（其中代表1）、20run复用及21verifiedcheckpoint；不以核验重放事件称新增候选或节省计算。原源/读取/包装失败保持；收益后03/04残差方差对照不等直接低波动、150重复席位不等独立事件，02/03/05换股零估值限制均入经济复盘。closeout及结束stdout稳定归档结果以后以receipts原件为准，不预填成功或时钟。\n')
print('Final readonly parent receipts and actual inventory/temporarypaths recorded',flush=True)
