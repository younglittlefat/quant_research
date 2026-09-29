# 负相关股金分散时按协方差求最小方差权重：收益前冻结计划

AER224-05在股金负相关时固定各半，普通回撤改善而20bps净收益转弱。负相关的经济价值依赖两资产自身风险，条件最小方差权重可能以较少无效权益暴露改善风险收益，但频繁调整也可能增加成本。

精确AER224-05父：159919与518880近20日Pearson相关<0时各半，否则在两者中持近63日样本标准差较低者。候选仅在负相关状态把各半改为无卖空最小方差股权w=clip((Var金-Cov股金)/(Var股+Var金-2Cov股金),0,1)，黄金1-w；方差/协方差取近63日小数总收益，非负相关分支与父完全相同。各自再按真实Base当期总仓及44资产近63日协方差向下封顶。

历史应用：AER224-05普通对等权控制+0.204pp、T+2+1.259pp，但20bps-0.627pp且原功效4.862%；费用及现金差不能解释为纯相关性alpha。这里保留其状态识别，只改变负相关状态的风险配置目标；必要控制精确AER224-05，不扫相关阈值或新窗口。AER225-05股金趋势配置失败属于不同状态规则，不为本项提供确认。

可推翻结果：若负相关状态没有真实目标/成交差、或新增权重普通/成本/延迟净值及回撤不优于精确父和真实Base，则此条件风险配置无组合价值；资产暴露与现金差继续限制因果归因。

609 exposed official sessions 2021-07-01..2023-12-29;50000 CNY empty start. Actual deployed daily44-carrier Base in every normal/cost/delay cohort. Each candidate/control uses the same BaseGross each formation and its own down-only trailing63 full-universe covariance cap; no scale-up or ex-post volatility matching. Every formation is a T-close daily native decision because input statistics and the risk cap can change daily; T+1 native raw open normal5bps and cost20bps, T+2 delay5bps, 100-share lots and minimum5CNY commission. All44 return-library columns finite and all currently active Base plus five mechanism source carriers observed for full63 days, otherwise actual Base target fallback. No first-vintage or exact opening-capacity certification. Original12 target/effective interventions,42 active return days,1pp MDE at80% power, risk/net/stress/PIT/capacity and future confirmation unchanged. Actual event_blocks_v2 target count is independent from filled events and power. Descriptive9-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven coefficient, window or carrier scan; five implemented candidates with complete reviews are the minimum stop.
