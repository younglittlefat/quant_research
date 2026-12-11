"""Interpret repaired duration books without modifying economic result."""
from pathlib import Path
import sys
ROOT=Path.cwd().resolve();RUN='research-1583e8987c014d4fa4baabee11314095'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN/'candidates/AER235-02-R2'
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import read_json,write_json
p=REPORT/'analysis.json';a=read_json(p)
review=read_json(ART/'candidates/AER235-02-R2/evaluation/development-review.json')
audit=read_json(REPORT/'mechanism-audit.json')
assert audit['raw_formation']['switch_days']==1
assert audit['native_normal']['information']['dominant_holding_changes']==1
assert audit['native_normal']['matched']['dominant_holding_changes']==87
role=review['roles']
assert role['information:normal']['filled_orders']==17 and role['matched:normal']['filled_orders']==191
a['controls_and_qualification'] += (' 关联修订发生在原四账户已暴露后：原十年债new_trade声明失败、R1目录零账户失败、R2只修声明和输出目录。'
    '原父与本轮matched由历史冻结代码在保留源609×44目标格重放核同，但原历史目标artifact字节未直比。')
a['decision'] = (
    '修订后候选普通/20bps/T+2对频繁切换父年化分别+3.054/+11.652/+3.164pp，普通对真实Base+1.154pp；'
    '普通费用254.23元对父3874.77元，20bps费用992.49元对13917.91元，成交17对191笔。'
    '这些结果支持“减少噪声交易费用”这一实现层解释，却不能证明迟滞阈值预测利率或双向久期轮动：'
    '546个风险就绪日仅2022-03-09从十年切五年一次，五年持有442日、十年103日，从未回切；'
    '父87次主导切换，候选还有更高现金均重20.738%对15.670%。五年债持有与手续费下降的贡献无法从本对照中完全分离。'
    '该规则属于已暴露样本后的实施声明修订，原四账户受阻与R1零账户均保留，不称新独立候选或收益前验证。'
    '即使原资格中心结果为样本不足，也不将正差升级为研究Base或生产。最小重开需独立预注册窗口中出现多次双向真实切换，'
    '同5万元整手及原费用下对频繁父、静态五年、静态十年和真实Base均核净收益/回撤/20bps/T+2，'
    '并满足原12事件、42活动日、1pp/80%功效、PIT首发、开盘容量与未来确认门。')
write_json(p,a)
print('AER235-02 repaired decision refined')
