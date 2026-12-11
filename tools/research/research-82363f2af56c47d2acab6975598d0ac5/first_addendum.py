from pathlib import Path
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
R=Path.cwd();run='research-82363f2af56c47d2acab6975598d0ac5';A=R/'artifacts/research-sessions'/run;P=R/'reports'/run;l=MySQLResearchLedger('adaptive_etf_rotation',workspace=R)
d=read_json(A/'active-designs-v2.json')['definitions'][0];p=P/'candidates/AER245-01/interpretive-addendum.md'
text='去除条件协方差择时后三情景净年化均微胜精确AER240-01，普通仅+0.007pp，不足原1pp效应。它削弱“此条件择时有必要净价值”的这个实现，却未否定所有相关性策略：候选成本/T+2回撤较父更深，仍对Base普通/T+2−0.403/−0.263pp，固定股金半仓原账普通/成本也较好。190笔对父186笔/Base157笔不是减少换手；费用较父低而买笔数增加，资产金额/风险cap、黄金暴露和最小费影响仍未隔离。组合分散降低普通波动/回撤可保留为配置线索，不能晋级或称独立预测。原事件/功效及PIT/开盘容量/部署全状态等价未满足，生产保持。最小重开为独立首发同袖股金/债收益、完整原生开盘及原事件/1pp80%门复验。来源计数：原freeze experiment.universe的8来源/14预核标签属旧模板错误，原字节保留；真实44回报列、36有报价、13本批直接机制来源，实际全609预核数见source-audit及actual-source-counts，继承Base实交易另计。此补充发生首项复盘之后、下一项执行之前，不重算账户，不将它塞回原冻结时钟。'
p.write_text(text+'\n',encoding='utf-8');state=l.status()['state'];old=state['trials'][d['trial_id']]['reflection'];l.reflect({**old,'trial_id':d['trial_id'],'explanation':text,'failure_boundary':text,'memory_application':old['memory_application']+' '+text,'learning_refs':old.get('learning_refs',[])+[session.reference(p),session.reference(P/'source-count-addendum.md')]})
print('first concrete addendum reflected before next candidate')