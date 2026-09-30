# 同指数ETF相对弱势风险信号：收益前冻结计划

159919和510300都跟踪沪深300，同一标的的ETF收益短时分歧可能包含载体特有交易压力；若自身基金相对同指数基金落后，降低159919仓位可能回避暂时冲击。分歧也可能来自分红、跟踪误差和持有人结构，不能称实时折溢价或套利。

T收盘计算159919与510300各自过去20日公司行动处理后的小数收益复利。当159919累计收益低于510300时，候选次日原始159919半仓，否则全仓；必要去机制控制仅按159919自身20日累计收益<0时半仓，否则全仓。两者交易资产均仅159919，同Base当日总目标及44资产63日协方差向下封顶；510300只为同指数参照，不交易。

历史应用：有界中心关键词same index ETF divergence未命中登记文档，不能证明全历史新颖。AER227-04是跨地域领先与资产选择，AER233-03是港股先跌的内地压力；本项是同指数两个交易载体间的相对价格弱势，比较对象为自身绝对走势，经济问题是载体特有压力是否有增量。

可推翻结果：若同指数身份或调整后收益时点不成立、无实际目标/整手差，或相对自身价格控制及Base三情景收益风险不足，则本定义不支持载体相对弱势信号。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use same Base gross target each formation and independently apply down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum CNY5 commission. All 44 return-library columns must be finite in the actual 63-session risk window, with eight selected source carriers and active Base instruments observed; otherwise Base fallback. Relative ETF prices are proxies, not observed capital flow, credit, opening depth or live fund NAV premium. Original 12 target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window is exposed development, not independent OOS.
