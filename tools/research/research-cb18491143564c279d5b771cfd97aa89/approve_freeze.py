from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
from datetime import datetime,timezone
parent=Path('D:/git/quant-research-fire-ten-20261002-parent/reports/fire-ten-rounds-20261002');refs=[]
for p in (parent/'round-04-final-direction-review.md',parent/'receipts/round-04/final-direction-check.json'):
    digest=file_hash(p);dest=REPORT/'receipts'/('parent-'+p.name);dest.write_bytes(p.read_bytes());assert file_hash(dest)==digest;CentralStore().stage_object(p,expected=digest);refs.append({'path':str(dest),'sha256':digest,'original':str(p)})
(REPORT/'parent-feedback.md').write_text('''# FIRE72 收益前父审读

收益前父要求：01明确时间箭头及符号同时变，同号同期控制识别滞后增量；02回查40原页同年五字段及精确上一年资产和每可用日，现金增加仍含融资/汇率；03最终mask后重算pair；04补同日全日负方差控制及恒等式，负gap日为额外源条件；05原分母替换退回，改reported信用借还日相关后加入原CNY相关控制。融资不闭合逐45异常原哈希/日期/字段匹配，原因未知。元数据保守formation day并记录全部原字段日期；真实数量槽14；原生reserve flag与固定8万分列。

父独立NAS核全部45融资原行、17财报共同池和6份早期SQL原文，24refs归档回读，通过实际最终policy_v3/sources_v3/study/v4审读后正式放行冻结/prepare；先首项完整比较与即时经济复盘，再余4项，常规步骤不需重等授权。具体父原件见receipts中同哈希副本。旧初稿/源/辅助失败均保留，不抹除。
''',encoding='utf8')
t=(REPORT/'direction-draft-v4.md').read_text(encoding='utf8').replace('# FIRE72 收益前方向草案 v2','# FIRE72 最终冻结研究计划').replace('此草案仍未调用候选排名/目标/收益，等待父方向放行。','父已在目标/收益前核最终代码与来源并正式放行；冻结时仍无候选排名/目标/收益。')
(REPORT/'plan.md').write_text(t,encoding='utf8')
write_json(REPORT/'freeze-approval.json',{'approved_before_targets_and_returns':True,'observed_at_utc':datetime.now(timezone.utc).isoformat(),'authorization':'Parent explicit final direction release in collaboration message; no user reconfirmation needed','parent_refs':refs,'plan_ref':{'path':str(REPORT/'plan.md'),'sha256':file_hash(REPORT/'plan.md')},'zero_candidate_accounts_before_freeze':True,'zero_targets_before_freeze':True})
print('Explicit parent approval and exact source refs saved; final plan heading corrected without overwriting draft',flush=True)
