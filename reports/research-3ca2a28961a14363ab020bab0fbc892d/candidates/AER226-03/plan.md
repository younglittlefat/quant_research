# 长趋势中短期回撤才进入权益：收益前冻结计划

持续上升资产的短期下跌可能提供回补价格，避免在强势末端买入；也可能是趋势反转开端。用长趋势与短回撤交集检验进入时点，而非旧自相关决定趋势或反转。

159919近63日复利总收益>0且近5日复利总收益<0时持159919，否则持511260；必要控制只要求159919近63日总收益>0，满足即持权益，否则国债。两者同Base总仓并各自按44资产63日协方差向下封顶，T收盘形成、T+1/T+2执行。

历史应用：AER224-03用收益序列一阶自相关决定追涨/反转，普通对控制-5.137pp；AER223-08双权益相对趋势成本与延迟弱。本项独立问同一权益的长趋势内回撤入场时点，不用一阶自相关或两权益领导者。已知趋势/反转家族，完整旧历史覆盖未知。

可推翻结果：若回撤入场没有可执行新买/目标差，或比长趋势简单控制在普通成本延迟少赚、多亏或风险更深，则本冻结入场时点失败；不扫5/63邻窗。

609 exposed official sessions 2021-07-01..2023-12-29;50000 CNY empty start. Actual deployed daily44-carrier Base in every normal/cost/delay cohort. Each candidate/control uses the same BaseGross each formation and its own down-only trailing63 full-universe covariance cap; no scale-up or ex-post volatility matching. Every formation is a T-close daily native decision because input statistics and the risk cap can change daily; T+1 native raw open normal5bps and cost20bps, T+2 delay5bps, 100-share lots and minimum5CNY commission. All44 return-library columns finite and all currently active Base plus five mechanism source carriers observed for full63 days, otherwise actual Base target fallback. No first-vintage or exact opening-capacity certification. Original12 target/effective interventions,42 active return days,1pp MDE at80% power, risk/net/stress/PIT/capacity and future confirmation unchanged. Actual event_blocks_v2 target count is independent from filled events and power. Descriptive9-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven coefficient, window or carrier scan; five implemented candidates with complete reviews are the minimum stop.
