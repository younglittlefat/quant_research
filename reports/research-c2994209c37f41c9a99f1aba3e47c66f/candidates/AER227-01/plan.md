# 债券相对压力时股息权益替代久期避险：收益前冻结计划

AER226-04在普通费用下对简单权益机会规则有正差，但成本情景为负、仍略输Base延迟；债券压力日全转长债可能错过股息权益现金流。保留原信号，在被否决的权益机会日改持已准入股息ETF，检验其风险与额外费用。

直接父AER226-04：159915近20日复利收益>511260，且511010近20日收益<=511260则持159915，否则511260。候选仅在权益>511260而511010>511260的原压力否决日改持510880，其余逐日同父。各角色乘真实Base总仓并独立以44资产近63日协方差向下封顶。

历史应用：直接父AER226-04普通+2.921%、成本-3.005%、延迟+1.502%，事件/功效不足；AER225-03黄金避险增量为负。此改进更换压力状态持仓经济来源，不是给原债门加相邻确认阈值。必要控制精确直接父目标，风险与现金仍可能不同。

可推翻结果：若压力日股息目标或实际整手买入不足，或三情景净收益风险相对原父与真实Base不能同时改善，不支持这一替代行动；成本、功效、PIT和独立确认仍按原门。

609 exposed official sessions 2021-07-01..2023-12-29;50000 CNY empty start. Actual deployed daily44-carrier Base in every normal/cost/delay cohort. Each candidate/control uses the same BaseGross each formation and its own down-only trailing63 full-universe covariance cap; no scale-up or ex-post volatility matching. Every formation is a T-close daily native decision because input statistics and the risk cap can change daily; T+1 native raw open normal5bps and cost20bps, T+2 delay5bps, 100-share lots and minimum5CNY commission. All44 return-library columns finite and all currently active Base plus eleven mechanism source carriers observed for full63 days, otherwise actual Base target fallback. No first-vintage or exact opening-capacity certification. Original12 target/effective interventions,42 active return days,1pp MDE at80% power, risk/net/stress/PIT/capacity and future confirmation unchanged. Actual event_blocks_v2 target count is independent from filled events and power. Descriptive9-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven coefficient, window or carrier scan; five implemented candidates with complete reviews are the minimum stop. All609-day outcomes from prior rounds already exposed, so this is only further historical development.
