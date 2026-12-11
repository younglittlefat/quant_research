from pathlib import Path
from quant_research.adapters.storage import read_json, write_json
root=Path.cwd().resolve();p=root/'reports/research-dbb40c97f2bd47c9bcc902bb4f8ed928/candidates/AER244-02/analysis.json'
a=read_json(p)
a['decision'] += (' 本次同源账户削弱“市场下跌日条件化比全日半方差更能保护组合”的增量判断：普通/成本分别比精确父低0.052/0.025pp，仅T+2高0.011pp；'
                  '普通两行业贡献差医疗-77.58元、消费+17.58元，现金75.239%对75.215%几乎相同，不能把微小损益归因于更少现金。'
                  '旧父相对Base乏力的判断得到加强；若未来独立首发共跌日且两行业原生整手能在固定风险袖下同时改善三情景净收益与坏期，并跨过原事件/功效门，才改变本次决定。')
write_json(p,a)
print('AER244-02 decision calibrated before review')
