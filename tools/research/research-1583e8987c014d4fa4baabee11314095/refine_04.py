from pathlib import Path
import sys
ROOT=Path.cwd().resolve();RUN='research-1583e8987c014d4fa4baabee11314095'
REPORT=ROOT/'reports'/RUN/'candidates/AER235-04'
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import read_json,write_json
p=REPORT/'analysis.json';a=read_json(p);audit=read_json(REPORT/'mechanism-audit.json')
assert audit['raw_formation']['concentration_days']==300
assert audit['native_normal']['information']['dominant_holding_changes']==45
a['decision']=(
 '六行业相关性规则在546个风险就绪日有300日选择红利、246日选择沪深300，原生两腿真实新买且45次主导切换，状态确实落地。'
 '普通和T+2对固定红利年化+1.174/+3.154pp，但20bps转为−0.531pp；普通最大回撤−10.143%比固定红利−10.058%略深、'
 '波动6.278%高于5.712%，因此本账没有实现假设中的更低回撤。'
 '候选普通成交152对61、费用1735.00对828.73元；20bps费用5766.99对3087.09元，交易摩擦可改变优势方向。'
 '候选在新规则段沪深300平均权重18.055%、红利14.032%，固定控制红利31.827%；收益差包含宽基/红利风格暴露与风险封顶，'
 '不能将六只重叠行业ETF的15对相关系数解释为独立资金流或防御alpha。1pp设计功效对控制普通仅2.232%，原资格门失败。'
 '本轮不更改20/63日窗口或扫描阈值；最小重开需独立预注册窗口、固定红利与固定宽基双强控制、真实成交和20bps/T+2，'
 '并核重叠成分及原始数据首发时点、开盘容量与原12事件/42活动日/80%功效及未来确认。当前不升级研究Base或生产。')
write_json(p,a)
print('AER235-04 decision refined')
