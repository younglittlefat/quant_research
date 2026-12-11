from pathlib import Path
import sys
ROOT=Path.cwd().resolve();RUN='research-1583e8987c014d4fa4baabee11314095'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN/'candidates/AER235-05'
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import read_json,write_json
p=REPORT/'analysis.json';a=read_json(p);audit=read_json(REPORT/'mechanism-audit.json')
current=read_json(ART/'candidates/AER235-05/evaluation/development-review.json')
fixed=read_json(ART/'candidates/AER235-04/evaluation/development-review.json')
assert audit['raw_formation']['branch_difference_days']==198
assert audit['native_normal']['information']['dominant_holding_changes']==169
values={s:current['roles']['information:'+s]['metrics']['annual_return'] for s in ('normal','cost','delay')}
red={s:fixed['roles']['matched:'+s]['metrics']['annual_return'] for s in ('normal','cost','delay')}
assert [round(100*x,3) for x in red.values()]==[.982,-.901,-1.379]
gaps=[round(100*(values[s]-red[s]),3) for s in ('normal','cost','delay')]
assert gaps==[-4.34,-10.898,-3.023],gaps
a['decision']=(
 '低开日内收复规则在546个风险就绪日仅106日选沪深300、440日选红利；原生新规则持有宽基105日、红利440日，'
 '两腿真实新买。相对收盘正收益价格控制普通/20bps/T+2年化+2.499/+6.162/+2.303pp，'
 '但普通候选年化−3.358%，对真实Base−3.982pp。候选成交386笔/费用4220.41元，控制604笔/6295.94元；'
 '候选更偏红利（新规则均重25.081%对16.143%）且少换仓，正差无法独立归因于低开收复路径。'
 '更关键的是同轮AER235-04的固定全红利原生matched，按相同609日/5万元/原Base风险下封顶及三种执行，年化+0.982/−0.901/−1.379%；'
 '本候选分别落后4.340/10.898/3.023pp。固定红利历史AER233-01同口径也报告相同数值，但这只是跨轮强参照，'
 '不能冒充本05的预注册第四角色。原始开收盘报价路径仅T收盘后已知，不能当订单流需求或复权收益。'
 '本实现更像低频红利偏置仍输简单静态持有；不升级研究Base或生产。若未来重开，需独立预注册同规则且同时保持收盘价格控制、'
 '固定红利、真实Base，在5万元整手、20bps/T+2下核净收益、实际路径成交、回撤及原事件/功效、PIT首发、开盘容量和未来确认门。')
write_json(p,a)
print('AER235-05 decision refined; fixed-red gaps pp',gaps)
