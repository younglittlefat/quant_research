"""Tie AER236-02 interpretation to its realised native path before review."""
from pathlib import Path
import json
p = Path('reports/research-f639779ade4b4ff2b87f42f33ff0b9b3/candidates/AER236-02/analysis.json')
a = json.loads(p.read_text(encoding='utf-8'))
a['hypothesis'] += ' 546个风险可算日仅36日原始振幅超过阈值；18?%并非冲击频率，实际黄金成为最大持仓仅14日。'
a['hypothesis'] = a['hypothesis'].replace('18?%', '36/546')
a['pnl_drivers'] += ' 新规则段黄金净贡献-312.21元；红利父参照相应资产贡献-1140.61元，宽基候选-2270.85元、父参照-2125.63元。黄金替红利的相对改善不是黄金绝对盈利。'
a['risk_and_regimes'] += ' 候选普通最大回撤-11.374%，红利父参照-12.674%，但高成本-16.048%，延迟-12.083%；相对优势在路径和执行条件中收窄。'
a['cost_and_exposure'] += ' 新规则段候选现金67.004%、父参照67.538%，黄金平均权重1.257%、父参照红利1.059%；标的更换伴随风险封顶与整手导致真实暴露不等。'
a['controls_and_qualification'] += ' 固定黄金全天候强参照是计划中的附加检验，原九账户只含震荡红利父参照；未补账前不得声称震荡触发优于固定黄金。'
a['decision'] = ('黄金替换震荡日红利在普通/成本/延迟三情景分别改善年化0.588/0.518/0.138pp，但候选年化仍为-2.396/-5.552/-3.938%，普通落后真实Base 3.019pp；对父参照的改善主要来自避开红利损失，不能推断冲击择时有效。36个原始冲击日对应黄金主导仅14日，现金与费用同时变化；原1pp/80%功效不足，结论为不认证。固定黄金强参照待同cohort原生附加账户核验，历史窗口已暴露，PIT/开盘容量/未来确认缺口持续。')
p.write_text(json.dumps(a, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')