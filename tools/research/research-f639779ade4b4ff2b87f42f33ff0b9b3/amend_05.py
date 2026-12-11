"""Tie bond-relative-trend interpretation to switching and native costs."""
from pathlib import Path
import json
p=Path('reports/research-f639779ade4b4ff2b87f42f33ff0b9b3/candidates/AER236-05/analysis.json')
a=json.loads(p.read_text(encoding='utf-8'))
a['hypothesis'] += ' 546个风险就绪日选十年债437日、五年债109日；普通原生持仓主导切换58次，五年债109日实际成为主导，规则已实施。'
a['pnl_drivers'] += ' 新规则段五年债净贡献-1021.70元、十年债+1605.53元；固定十年债控制十年债+3828.80元。转换既错失十年债收益又产生滑点/佣金。'
a['cost_and_exposure'] += ' 普通候选131笔、2698.37元，固定十年债15笔、212.00元；新规则段候选额外费用2486.37元，固定债维持持仓不需再付新规则段费用。两者现金均重约8%，成本差主要由切换而非空仓。'
a['decision']=('过去63日五年/十年国债ETF总收益领先者切换已落实：109个五年债主导持有日、58次主导切换；但相对固定十年债普通/成本/延迟年化差-2.626/-8.690/-2.354pp。候选年化+0.286/-6.253/+0.895%，固定十年债+2.912/+2.437/+3.248%；高成本时切换费用将候选拉至显著负收益。五年债新规则段净贡献-1021.70元，固定十年债单腿+3828.80元；普通候选131笔/2698.37元，固定债15笔/212.00元。两者现金接近，不能用风险缩放或未执行解释差距。原功效门仍不足，历史已暴露，PIT、开盘容量和未来确认未证明；不认证择久期净价值。')
p.write_text(json.dumps(a,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')