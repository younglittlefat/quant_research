# 金债负协方差时分散避险风险：收益前冻结计划

黄金与十年国债受不同冲击驱动，近63日协方差为负时两者各半可能降低组合脆弱性；协方差估计漂移或黄金ETF交易成本可使频繁再平衡反而受损。

T收盘用518880黄金与511260十年国债近63日小数总收益样本协方差；严格为负时原始黄金/国债各半，否则全511260。简单必要控制始终511260并事前声明holding。两角色乘真实Base总仓，分别以原44资产同63日协方差向下封顶。

历史应用：AER224-05测试股金负相关时各半、AER226-01再求股金最小方差，成本失败；AER226-07和AER227-02为金债或商品的相对趋势进入。这里问黄金与国债两个避险资产自身在负协方差状态是否有分散价值，非旧股金相关或金债趋势改阈值；相关性家族已知，作为灵活项。

可推翻结果：若负协方差状态没有实际黄金新买，或对固定十年债及真实Base的三情景净收益、风险、费用不支持，不能把风险模型内的分散视为可执行收益。

609 exposed official sessions 2021-07-01..2023-12-29;50000 CNY empty start. Actual deployed daily44-carrier Base in every normal/cost/delay cohort. Each candidate/control uses the same BaseGross each formation and its own down-only trailing63 full-universe covariance cap; no scale-up or ex-post volatility matching. Every formation is a T-close daily native decision because input statistics and the risk cap can change daily; T+1 native raw open normal5bps and cost20bps, T+2 delay5bps, 100-share lots and minimum5CNY commission. Require all44 return-library columns finite over actual trailing63 risk window and all currently active Base plus nine mechanism source carriers observed, otherwise actual Base target fallback. No first-vintage or exact opening-capacity certification. Original12 target/effective interventions,42 active return days,1pp MDE at80% power, risk/net/stress/PIT/capacity and future confirmation unchanged. Actual event_blocks_v2 target count is independent from filled events and power. Descriptive9-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven coefficient, window or carrier scan; five implemented candidates with complete reviews are the minimum stop. All609-day outcomes from prior rounds already exposed, so this is only further historical development.
