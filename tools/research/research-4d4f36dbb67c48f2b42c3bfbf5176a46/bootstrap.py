from common import *
from quant_research.adapters.storage import write_json,read_json,file_hash
from quant_research.continuity.session import stage_session,prepare_session,reference
from quant_research.continuity.contracts import verify_ref
from quant_research.lanes.adapters import REGISTRY
import shutil
assert 'bank_fire_cashflow' in REGISTRY
for p in (ROOT/'artifacts/fire73-bootstrap').glob('*'):
    dest=OUT/'bootstrap'/p.name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest)
scope='本批第5/10轮FIRE73；至少5个实质不同完整同cohort候选和全部已回测尝试经济复盘，百万本金/真实每日Base/1872参考/60会话形成/14槽及原科学门保持。先读上轮原文与精确历史、审计实际共同来源，父收益前方向审读后冻结。默认2历史改进+2独立探索+1灵活，若未决线索不足收益前说明调整。无替代也可完整收尾，不碰生产。'
write_json(REPORT/'scope.json',{'round_scope':scope})
r=prepare_session(ledger(),resume=True,round_scope=scope)
write_json(REPORT/'receipts/scope.json',r)
stage=stage_session(ledger(),phase='history_and_source_reading')
write_json(OUT/'phase-history.json',stage)
history=read_json(OUT/'history.json')
write_json(REPORT/'receipts/entry.json',{'run_id':RUN,'round':73,'worktree':str(ROOT),'branch':'codex/fire-ten-20261002-05','previous_completed_run_id':r['previous_completed_run_id'],'reference_inheritance':r['reference_inheritance'],'history_ref':r['history_ref']})
print('run FIRE73',RUN,'phase',stage,flush=True)
print('history keys',history.keys(),flush=True)
