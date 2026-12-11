from common import *
import shutil
from quant_research.adapters.storage import write_json,read_json
from quant_research.continuity.session import reference,stage_session
parent=Path('D:/git/quant-research-fire-ten-20261002-parent/reports/fire-ten-rounds-20261002')
shutil.copy2(parent/'receipts/round-06/final-direction-check.json',REPORT/'receipts/parent-final-direction-check.json')
shutil.copy2(parent/'round-06-final-direction-review.md',REPORT/'parent-feedback.md')
text=(REPORT/'plan-draft-v2.md').read_text(encoding='utf-8').replace('收益前方向草案 v2','收益前冻结计划')
text+='\n本轮共同预注册统计family为FIRE74-01..05五项。单项campaign原生holm_family=1仅因必要角色适配，不重置中央累计曝光/确认预算；如报告多重比较，以公共holm对五项原p合并作描述性校正，不用单项p或旧窗升级科学资格。此声明在任何目标与收益前冻结，未修改公共引擎。\n'
(REPORT/'plan.md').write_text(text,encoding='utf-8')
write_json(REPORT/'freeze-approval.json',{'approved_before_targets_and_returns':True,'parent_message':'父最终方向/来源核验已通过，按v2进入正式冻结及原生目标预检；共同统计family5，首账复盘后等父反馈再执行其余四。','parent_receipt_ref':reference(REPORT/'receipts/parent-final-direction-check.json'),'parent_feedback_ref':reference(REPORT/'parent-feedback.md'),'plan_ref':reference(REPORT/'plan.md'),'targets_generated':False,'returns_observed':False})
write_json(OUT/'phase-direction-wait-ended.json',stage_session(ledger(),span_id=read_json(OUT/'phase-direction-wait.json')['span_id']))
write_json(OUT/'phase-target.json',stage_session(ledger(),phase='frozen_targets_and_preflight'))
print('FIRE74 directionaccepted andcommonfamily5 frozen; targetphase begins',flush=True)
