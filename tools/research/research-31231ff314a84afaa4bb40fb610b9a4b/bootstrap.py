from common import *
from quant_research.adapters.storage import write_json,read_json
from quant_research.continuity.session import prepare_session,stage_session
scope='本批第8/10轮FIRE76；至少5实质不同完整同cohort候选和全部已回测尝试经济复盘；百万本金、真实每日Base、1872参考继承、60会话形成、14槽及原科学门保持；父在目标/收益前审方向。'
r=prepare_session(ledger(),resume=True,round_scope=scope)
write_json(REPORT/'scope.json',{'round_scope':scope})
write_json(REPORT/'receipts/scope.json',r)
write_json(OUT/'phase-history.json',stage_session(ledger(),phase='history_and_source_reading'))
write_json(REPORT/'receipts/entry.json',{'run_id':RUN,'round':76,'worktree':str(ROOT),'branch':'codex/fire-ten-20261002-08','previous_completed_run_id':r['previous_completed_run_id'],'reference_inheritance':r['reference_inheritance'],'history_ref':r['history_ref']})
print('FIRE76 task scope and phase recorded',flush=True)
