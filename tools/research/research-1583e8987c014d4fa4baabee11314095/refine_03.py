from pathlib import Path
import sys
ROOT=Path.cwd().resolve();RUN='research-1583e8987c014d4fa4baabee11314095'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN/'candidates/AER235-03'
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import read_json,write_json
p=REPORT/'analysis.json';a=read_json(p);audit=read_json(REPORT/'mechanism-audit.json')
assert audit['raw_formation']['branch_difference_days']==357
assert audit['native_normal']['information']['dominant_holding_changes']==75
a['decision']=(
 '报价振幅路线真实选择510300的357个风险就绪日中有356个新规则持有日、75次主导载体变更，两只ETF均有实际新买；'
 '因此不是信号未落地。普通/20bps/T+2对固定159919净年化差为−1.652/−4.302/−0.966pp，'
 '普通成交209对66笔、费用2402.92对956.96元，20bps费用7835.38对3489.50元；'
 '新规则现金67.228%对67.397%、波动6.676%对6.666%，没有明显现金或风险水平优势来解释这些负差。'
 '高低价振幅只是已知收盘后的报价范围，不是可成交价差或开盘深度；原生费用模型并不会奖励较小振幅，'
 '所以本账证伪这一完整交易规则的净组合价值，却不能判定两只ETF真实盘口哪只更深。'
 '不在已暴露窗口扫描持有期或阈值。若重开，需独立预注册日期的真实开盘买卖价差/深度与可交易价格时间戳，'
 '先证明代理预测执行质量，再以相同原生整手、费用、Base及固定159919对照检验净收益/风险，'
 '并通过原功效、PIT、容量与未来确认门；当前不升级研究Base或生产。')
write_json(p,a)
print('AER235-03 decision refined')
