# 沪深300ETF二级成交额收缩的风险仓位：收益前冻结计划

ETF二级成交额收缩可能意味着交易参与变薄、开盘执行风险或后续价格冲击，提高现金可能保护权益资本；成交额只是日内成交价值，不是净流出或精确开盘容量。价格波动自身也可能解释风险。

T收盘159919原始二级成交额最近20日均值/此前20日均值<1时次日原始沪深300权益半仓，否则全仓。必要控制仅用同ETF已知价格波动：近20日样本波动>近63日样本波动时半仓，否则全仓。两角色同一交易资产、同一半仓动作、真实Base目标总仓及44资产63日协方差下封顶；金额单位千元，比例无单位，非成交净申购。

历史应用：AER231-04用中证500相对沪深300成交额扩张追参与，AER232-05在宽基跌时扩张成交额保留权益，均未证实信息增量。本项检验相反的流动性枯竭对权益仓位及现金缓冲的作用，并以价格波动压力为对照；不是给旧价格门换相邻阈值或声称成交额就是开盘深度。

可推翻结果：若成交额40日源有缺或收缩信号无实际整手仓位差，或三情景相对价格风险控制与Base净值风险不足，则具体流动性风险预算无支持。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use the same Base gross target each formation and independently apply the down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 native raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum 5 CNY commission. All 44 return-library columns must be finite in the actual 63-session risk window, with all five selected source carriers and active Base instruments observed; otherwise Base fallback. For item04, retained raw_amount is ETF secondary-market trading value (thousand CNY), not constituent volume, fund inflow or size-segment capital transfer; available at T close. Item05 raw open/pre-close and close/open are original quote-shape proxies, not independently adjusted overnight total returns; corporate-action adjustment, news and flow are not inferred. Original 12 substantive target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window was previously exposed and is development, not independent OOS.
