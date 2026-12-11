from common import *
from quant_research.adapters.storage import write_json,read_json
m=read_json(OUT/'analysis/FIRE76-01/metrics.json');by={r['role']:r for r in m['roles']};assert by['candidate']['annual_return']<min(by[r]['annual_return']for r in ('control','parent','extra','reverse','base:candidate'))
write_json(REPORT/'candidates/FIRE76-01/judgment.json',{
 'mechanism':'本次为自身方向与共同二次幅度的同mask中心化混合三阶矩。来源审计验证其含beta×peer三阶矩和余项；正peer和负peer均参与，不能称纯下跌保险或已去beta。低beta、低自身方差和自身偏度只是必要控制，无一作为新候选。旧自身偏度/部分行业beta失败判断未被这组新共同三阶矩证据推翻。',
 'findings':'普通净年化3.746%低于低beta7.107%、低方差8.633%、自身偏度4.961%及reverse8.512%。同暴露原值低方差的股票净贡献明显更好；候选虽少付3,065.36元费税，净利润仍少223,018.91元，差额不能由成本节省挽救。原净财富中股票贡献86,854.71、两国债65,047.28元，财富提高不等共同尾部风险保护。共同预热占首121会话；新规则848会话年化1.564%，低beta5.332%、低方差7.049%、自身偏度2.924%、Base18.353%，结论并非靠预热掩盖。',
 'risk':'共同二次幅度得分的方向在本窗口没有提供回撤保护：候选全期回撤17.725%、波动11.108%，均高于必要低beta/低方差控制和Base。2025相对Base差20.206pp；2022全年的小收益优势同时有更高风险且包含预热，不作独立确认。T+2年化仅2.220%，低于T+1的3.746%，真实执行时点敏感。',
 'controls':'低beta、低方差、自身偏度三项必要控制的普通/双费/T+2/提款/双费提款年化都高于候选，反向普通也更高；候选相对Base五情景全部落后。此处连局部增量优势也未观察到，不把其他控制的低风险证据记作候选成功。目标对各参照15/17形成不同，全部21非Base角色公共参与检查通过；新规则实际成交与目标差分列。真实正数量最大13槽（candidate_delay），零估值正持股行0；控制/额外控制的强卖按原账分别列，不能泛化候选零强卖为所有角色零。普通提款含已付财富1,127,011.93元明显低于Base1,667,574.25元，净实付覆盖27.781%低于Base71.264%；候选和双费无原生/固定8万储备不足、无未满足提款，并不证明可替代Base。',
 'decision':'关闭当前原值正共偏度精确定义的升级路径；当前账户可执行但组合价值、机制增量、尾部保护及提款财富均不足。保留真实每日Base；这只否定当前实现，不否定所有共同三阶矩模型。',
 'unresolved':'共同因子偏度的线性beta分量、自身偏度与行业/选择关系未被因果识别；Base资产池、黄金腿、每日配置和现金暴露不同。已暴露当前修订来源及2019/首发PIT/独立样本缺口不变。',
 'minimum_evidence':'若未来另获授权并出现真正未暴露、首发可用且完整的共同尾部来源，可以事前固定一个能区分线性与余项经济含义的必要对照及同cohort账户；当前旧窗口不改公式、窗口或方向追逐reverse赢家。'})
print('First complete actual-book economic judgment written',flush=True)
