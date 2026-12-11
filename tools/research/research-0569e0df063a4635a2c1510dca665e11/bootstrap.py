from pathlib import Path
import json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.adapters.storage import write_json
R=Path(__file__).resolve().parents[3]
L='financial_sector_tactical_allocation'
RUN='research-0569e0df063a4635a2c1510dca665e11'
A=R/'artifacts/research-sessions'/RUN
l=MySQLResearchLedger(L,workspace=R)
scope='本轮补机制证据：两个历史实质改进（公司特有下行风险、下跌冲击强度归一化），两个独立探索（中期趋势一致性、价格路径效率），一个灵活尾部风险配置候选。固定1亿元、原月度PIT非银cohort及原14角色、真实Base；历史改进补直接父，独立项与Base去机制对照。至少5不同候选完整比较且所有实际尝试100%复盘，逐项解释后按原科学门结束；不要求找到替代，旧全窗曝光保持。'
session.prepare_session(l,resume=True,round_scope=scope)
write_json(A/'mandate.json',l.mandate(l.status()['state']))
write_json(A/'preflight.json',l.preflight())
span=session.stage_session(l,phase='history_source_design')
write_json(A/'reading-stage.json',span)
m=l.mandate(l.status()['state'])
print(json.dumps({'constraints':m['constraints'],'execution':m['execution'],'preflight':l.preflight()},ensure_ascii=False))
