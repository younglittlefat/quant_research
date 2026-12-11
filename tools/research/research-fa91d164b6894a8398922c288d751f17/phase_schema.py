from common import *
import json
from quant_research.core.experiment import canonical_hash
l=MySQLResearchLedger(LANE,workspace=ROOT)
a=session.stage_session(l,span_id=read_json(ART/'reading-span.json')['span_id']);write_json(ART/'reading-span-closed.json',a)
for x in a['alerts']:session.record_review(l,trigger=canonical_hash(x),reason='精确近期原账及五不同来源草案已经完成，parent方向待审；源单位链和真实Base已核齐，继续完整账户有明确可证伪问题，不是隐藏预算停止。',gap='原首发PIT/开盘深度与独立未来确认仍缺；未生成候选目标收益。后续按五冻结设计完整三景。',alternative='复用现有合法留存源/原生引擎及控制，保首次失败日志与修正SHA；若机制未实际实现补不同经济问题，不新建平台。')
s=session.stage_session(l,phase='role_and_analysis_schema_preparation_during_parent_direction_review');write_json(ART/'schema-span.json',s);print(json.dumps({'closed':a,'started':s},ensure_ascii=False))
