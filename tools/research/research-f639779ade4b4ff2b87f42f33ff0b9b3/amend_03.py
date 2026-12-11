"""Tie sector-dispersion interpretation to actual execution before economic review."""
from pathlib import Path
import json
p = Path('reports/research-f639779ade4b4ff2b87f42f33ff0b9b3/candidates/AER236-03/analysis.json')
a = json.loads(p.read_text(encoding='utf-8'))
a['hypothesis'] += ' 546个风险可算日里，离散状态217日选择六行业篮子，329日回宽基；这解释的是篮子进入/退出，而不是再平衡因子。'
a['pnl_drivers'] += ' 静态篮子六行业在新规则段大多亏损，尤其512480.SH -2933.21元、512170.SH -1696.48元；候选避开部分行业亏损，但宽基持有本身亦承压。'
a['risk_and_regimes'] += ' 候选普通最大回撤-9.554%，静态篮子-17.453%；风险差伴随行业覆盖天数与实际现金变化，不能只归为离散度信号。'
a['cost_and_exposure'] += ' 候选217笔/1849.45元，静态篮子214笔/1455.75元，额外成本约393.70元；普通全期现金62.249%/62.344%接近，但新规则持仓结构并不接近。'
a['decision'] = ('离散度驱动的进入/退出相对固定六行业篮子在普通/成本/延迟三情景改善年化3.668/2.872/1.185pp，普通最大回撤从-17.453%缩至-9.554%；但候选普通年化-2.279%，仍落后真实Base 2.903pp。静态篮子行业亏损使宽基回避看似有利，额外手续费和不同时段资产暴露不能归为信号净alpha；原1pp/80%功效及PIT、开盘容量、未来确认均未达到，不认证。546日中的217篮子日和329宽基日为同一已暴露路径，不是独立事件。')
p.write_text(json.dumps(a, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')