# 盘中振幅冲击时以红利替代闲置现金：收益前冻结计划

AER234-04盘中振幅减半沪深300在普通和高成本情景胜收盘幅度控制，却在T+2反转且长期现金超过60%。若冲击主要损害高贝塔宽基而非所有股票现金流，把撤出部分换成红利ETF可能降低闲置资本机会成本；红利也可能同步下跌。

T收盘对159919沪深300ETF计算当日原始raw_high/raw_low-1；严格高于此前20日同指标中位数2倍时，候选原始配置159919=0.5、510880红利=0.5，否则159919=1。必要直接父精确AER234-04原振幅信号：冲击时159919=0.5、余额现金，否则159919=1。两者以真实Base同日目标总仓放大，并各自受完整44资产近63日协方差风险上限仅向下缩放。收盘后才观测信号，执行T+1/T+2开盘。

历史应用：AER234-04原生普通/高成本/T+2年化-2.049/-4.536/-3.575%，相对收盘幅度控制+1.635/+2.141/-0.504pp；普通现金61.898%，费用1066.32元。此次不重选振幅阈值，而改变被撤出宽基仓位的经济去向，与精确旧信号现金父比，另用已曝光固定红利历史强参照判断红利本身的机会成本。风险封顶、仓位和费用混淆必须通过原账披露。

可推翻结果：若红利一手及新信号买入未实现、目标等同旧现金父，或三情景对父/真实Base未改善净收益风险，则该具体红利替代实现不成立。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use same Base gross target each formation and independently apply down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and 3bps commission minimum CNY5 plus 2/17bps adverse slippage. All 44 return-library columns must be finite in the actual 63-session risk window, with eleven selected source carriers and active Base instruments observed; otherwise Base fallback. ETF prices, raw high/low range and sector correlation are observable proxies, not live spread, order-book depth, independent sector cash flows, or first-publication PIT. Original 12 target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. Five different full comparisons with every backtested attempt economically reviewed are the minimum stop. The 609-day historical window is exposed development, not independent OOS.
