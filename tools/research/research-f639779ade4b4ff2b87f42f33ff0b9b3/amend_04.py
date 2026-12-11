"""Tie downside-risk-budget interpretation to realised exposure and costs."""
from pathlib import Path
import json
p=Path('reports/research-f639779ade4b4ff2b87f42f33ff0b9b3/candidates/AER236-04/analysis.json')
a=json.loads(p.read_text(encoding='utf-8'))
a['hypothesis'] += ' 546个风险就绪日倒数下行RMS权重持续变化，宽基原始权重均值49.150%、范围34.252%至70.242%；并非固定五五开，也不是546个独立信号事件。'
a['pnl_drivers'] += ' 新规则段候选宽基净贡献-1351.37元、红利+701.83元；固定各半宽基-848.57元、红利+472.74元。增加的红利收益不足以抵消宽基更大损失与额外费用。'
a['cost_and_exposure'] += ' 新规则段候选宽基/红利平均权重17.946%/16.609%，固定各半控制16.750%/17.156%；候选现金65.432%、控制66.080%。候选原生普通92笔/949.83元、控制90笔/922.31元。'
a['decision']=('按近63日下行RMS倒数连续配权对固定宽基/红利各半的普通/成本/延迟年化差为-0.229/-0.413/-0.041pp；候选普通年化-0.759%，也落后真实Base 1.383pp。规则已通过实际持仓而非仅目标检验，但风险预算使宽基均持增至17.946%、红利降至16.609%，宽基净损失更大，额外费用27.52元；对本窗口而言连续调整没有超过简单各半。目标/有效成交/功效分母不同，原1pp/80%功效不足，历史已暴露，PIT/开盘容量及未来确认未证明，不认证。')
p.write_text(json.dumps(a,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')