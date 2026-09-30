# 国债久期切换须跨过双边交易摩擦：收益前冻结计划

AER232-02按五年与十年债相对水下损失每日切换，87次主导切换令20bps年化大幅落后静态债券。若只有足以补偿双边交易摩擦的回撤差才换久期，可以保留资本保护意图而减少噪声交易；过高迟滞也可能错过真正利率转折。

从近63个T收盘已知总收益以窗口起点1累乘，计算511010五年和511260十年国债ETF当前回撤。必要直接父精确AER232-02：十年回撤严格比五年深时全五年，否则全十年。候选在新规则开始持十年并记住上次选择；仅当另一债券当前回撤比所持债券浅超过h=2×[0.0017+max(0.0003,5/(50000×当日Base目标总仓))]时切换，否则继续持有原债。17bps为20bps压力情景每笔不利滑点，3bps比例佣金与每笔最低5元取较高者；当前Base总仓为1，故按5万元名义额的事前门槛为双边40bps。实际风险封顶、成交名义额和整手费用仍以原生账为准，门槛只作事前近似。两角色按真实Base当日总目标和44资产近63日协方差分别只向下封顶，原生账户仍精算全部整手、佣金、费用。

历史应用：AER232-02相对静态五/十年各半三情景年化-3.262/-11.884/-3.426pp，191笔普通成交、3874.77元费用，20bps费用13917.91元；长债机会成本也不能被费用单独解释。此次不改63日损失观察或债券池，而在决策层加入事前可解释的双边摩擦迟滞，与原频繁切换父及真实Base比较，补看固定十年债强参照。

可推翻结果：若两个债券风险封顶后不能一手参与、没有真实动态切换，或减少的成交和费用不足以改善对直接父与固定十年债的净收益风险，则具体迟滞实现失败。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use same Base gross target each formation and independently apply down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and 3bps commission minimum CNY5 plus 2/17bps adverse slippage. All 44 return-library columns must be finite in the actual 63-session risk window, with eleven selected source carriers and active Base instruments observed; otherwise Base fallback. ETF prices, raw high/low range and sector correlation are observable proxies, not live spread, order-book depth, independent sector cash flows, or first-publication PIT. Original 12 target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. Five different full comparisons with every backtested attempt economically reviewed are the minimum stop. The 609-day historical window is exposed development, not independent OOS.
