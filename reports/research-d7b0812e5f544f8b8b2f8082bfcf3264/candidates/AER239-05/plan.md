# 中盘正向领先时直接承担中盘风格风险：收益前冻结计划

AER238-03把中盘跌且弱于沪深300当整体权益压力并退债，未取得改善。相反，中盘已上涨且相对宽基领先时直接持中盘可能捕捉风格扩散，但小盘风格波动和切换费可能更高。

T收盘计算510500中证500与159919沪深300近20日累计总收益；中证500严格为正且严格高于宽基时全持510500，否则全持159919。matched固定159919，两个角色乘真实Base总目标并受完整44列63日协方差各自仅向下封顶。

历史应用：AER238-03只把510500相对弱价当观测信号、没有买入中盘；AER231-04买中盘基于其成交额扩张且普通年化-4.501%。本项把价格风格领导直接转成实际中盘持仓，属于灵活变体而非新家族，不重判旧成交额逻辑。

可推翻结果：若中盘领先状态没有中盘新买/持有，或相对固定宽基及真实Base三情景净收益风险不支持，尤其高成本或T+2削弱，则仅本实现失败。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use same Base gross target each formation and independently apply down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and 3bps commission minimum CNY5 plus 2/17bps adverse slippage. 20bps total comprises proportional 3bps commission or CNY5 minimum, plus 17bps adverse slippage; actual account fees respect order notional and lots. All 44 return-library columns must be finite in the actual 63-session risk window, with eleven actually used mechanism source carriers and active Base instruments observed; otherwise Base fallback. Retained current-vintage daily ETF returns/quotes are available at T close, but first-publication PIT and exact opening order-book depth remain uncertified. ETF turnover breadth, return rank and covariance are observed proxies rather than independent sector cash flows, executable spreads or macro yields. Original 12 target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts differ from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. Five different full comparisons with every backtested attempt economically reviewed are the minimum stop. The 609-day historical window is exposed development, not independent OOS.
