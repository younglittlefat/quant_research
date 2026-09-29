# 按水下持续时间而非波动幅度选择载体：收益前冻结计划

价格长期低于自身前高会冻结资本，即使单日波动较低也可能持续亏损。比较权益A、权益B、黄金的近63日水下持续比例是否提供与简单低波选择不同的退出和回避信息。

对159915、159919、518880各自近63日小数总收益自1累乘，逐日比较当期财富与截至当日最高财富，选择低于历史高点日数占比最小者（平手代码升序）；100%原始权重。必要同池控制选择近63日样本标准差最低者。候选/控制用相同真实Base总仓位及各自44资产63日协方差向下封顶。

历史应用：AER224-04最小单次平方损失占比输给同池最小波动，且平方损失占比忽略总亏损。这里测量处于水下的持续时长而非单次损失集中度或波动大小，经济问题是资本修复；相关风险选择家族并非新颖。AER223-05双国债最小波动低于固定债，不能直接外推到三只风险载体。

可推翻结果：若水下持续选择未改变真实持仓，或对同池最小波动和Base在费用/延迟后同时缺净收益风险价值，则仅否定此时长规则；现金/资产池差另解释。

609 exposed official sessions 2021-07-01..2023-12-29;50000 CNY empty start. Actual deployed daily44-carrier Base in every normal/cost/delay cohort. Each candidate/control uses the same BaseGross each formation and its own down-only trailing63 full-universe covariance cap; no scale-up or ex-post volatility matching. Every formation is a T-close daily native decision because input statistics and the risk cap can change daily; T+1 native raw open normal5bps and cost20bps, T+2 delay5bps, 100-share lots and minimum5CNY commission. All44 return-library columns finite and all currently active Base plus four mechanism source carriers observed for full63 days, otherwise actual Base target fallback. No first-vintage or exact opening-capacity certification. Original12 target/effective interventions,42 active return days,1pp MDE at80% power, risk/net/stress/PIT/capacity and future confirmation unchanged. Actual event_blocks_v2 target count is independent from filled events and power. Descriptive9-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven coefficient, window or carrier scan; five implemented candidates with complete reviews are the minimum stop.
