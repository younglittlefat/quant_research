from common import *
import shutil
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference,stage_session
parent=Path('D:/git/quant-research-fire-ten-20261002-parent/reports/fire-ten-rounds-20261002')
shutil.copy2(parent/'receipts/round-05/final-direction-check.json',REPORT/'receipts/parent-final-direction-check.json')
shutil.copy2(parent/'round-05-final-direction-review.md',REPORT/'parent-feedback.md')
text=(REPORT/'plan-draft-v5.md').read_text(encoding='utf-8').replace('收益前方向草案 v5','收益前冻结计划').replace('本稿尚未获父方向放行，未调用候选排名、目标或收益。','父统一方向审读已放行，按此字节冻结，冻结时未调用候选排名、目标或收益。').replace('现代表七步已通过，源/读历史阶段尚进行；父审读等待独立记时。','现代表七步和来源阶段已完成；父方向等待已独立记时并实际关闭。')
(REPORT/'plan.md').write_text(text,encoding='utf-8')
write_json(REPORT/'freeze-approval.json',{'approved_before_targets_and_returns':True,'parent_message':'统一方向放行：最终v5、policy_v5/sources_v3及来源修订已接受，可按现有流程正式冻结、生成真实目标并进入首个完整比较。不是资格或账户放行，首完整比较立即复盘并回报，父反馈前不开始余4。','parent_receipt_ref':reference(REPORT/'receipts/parent-final-direction-check.json'),'parent_feedback_ref':reference(REPORT/'parent-feedback.md'),'final_plan_ref':reference(REPORT/'plan.md'),'returns_observed':False,'targets_generated':False})
write_json(OUT/'phase-direction-wait-ended.json',stage_session(ledger(),span_id=read_json(OUT/'phase-direction-wait.json')['span_id']))
write_json(OUT/'phase-target.json',stage_session(ledger(),phase='frozen_targets_and_preflight'))
print('parent direction accepted; actual wait closed; entering freeze and target preflight',flush=True)
