# 同指数ETF按近期报价振幅选择交易载体：收益前冻结计划

两只沪深300ETF跟踪同类指数，但二级市场交易过程可不同；较窄的近期原始日内报价范围可能对应较少执行不确定性。频繁换载体的费用或跟踪差可能超过这种潜在好处；高低价范围不是买卖价差或开盘深度。

T收盘分别计算159919及510300过去20个交易日原始raw_high/raw_low-1的中位数；候选原始全持较小者，平局持159919。必要去机制控制始终原始全持159919并按holding声明。双方使用真实Base同日目标总仓及完整44资产近63日协方差只向下封顶。指标在T收盘已知，仅T+1/T+2原始开盘执行，原生费用模型不会随报价振幅自动改变。

历史应用：AER234-03研究同指数20日相对收益弱势时削减159919仓位，三情景对自身价格控制为负；这不回答在保持沪深300方向敞口时选择哪只ETF。AER231-04比较不同指数ETF成交额与价格趋势，不是同指数报价范围路线。本项检验载体执行选择的组合价值，不能由价格代理声称真实价差改善；有界中央检索未证明全历史首次。

可推翻结果：若两只ETF身份或报价时点不合法、实际不切换/一手不成交，或对固定159919控制和真实Base三情景净收益风险没有优势，则报价范围路线不获支持。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use same Base gross target each formation and independently apply down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and 3bps commission minimum CNY5 plus 2/17bps adverse slippage. All 44 return-library columns must be finite in the actual 63-session risk window, with eleven selected source carriers and active Base instruments observed; otherwise Base fallback. ETF prices, raw high/low range and sector correlation are observable proxies, not live spread, order-book depth, independent sector cash flows, or first-publication PIT. Original 12 target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. Five different full comparisons with every backtested attempt economically reviewed are the minimum stop. The 609-day historical window is exposed development, not independent OOS.
