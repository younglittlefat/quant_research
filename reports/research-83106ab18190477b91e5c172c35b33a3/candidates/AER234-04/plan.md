# 盘中振幅冲击的次日风控：收益前冻结计划

当沪深300ETF日内最高与最低报价差突然扩张，收盘涨跌未必充分反映当日风险与次日执行不确定性；减半风险仓位可能减少左尾。盘中振幅只是ETF报价范围，不直接观测订单簿深度或资金流。

T收盘159919原始raw_high/raw_low-1超过此前20个交易日相同比率中位数的2倍，则候选次日原始159919半仓，否则全仓。必要控制以同日|raw_close/raw_pre_close-1|超过此前20日同指标中位数2倍时半仓，否则全仓；保持同载体、同半仓动作，隔离盘中振幅对收盘幅度的增量。两者同Base总目标及44资产63日协方差下封顶。原始同日高低价只在收盘后观察，不代表独立复权总收益。

历史应用：中心关键词intraday range未命中登记文档，检索有界。AER233-05高开回落检验开盘与收盘方向的拒绝，本项只看盘中极值范围相对近期常态的扩张，可能在收盘近零时触发；驱动是报价波动冲击而非涨跌方向或相邻高开阈值。

可推翻结果：若原始高低报价缺值/时点不合法、风险封顶后目标及整手无差，或相对收盘幅度控制与Base三情景无收益风险增量，则该冻结振幅风控失败。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use same Base gross target each formation and independently apply down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum CNY5 commission. All 44 return-library columns must be finite in the actual 63-session risk window, with eight selected source carriers and active Base instruments observed; otherwise Base fallback. Relative ETF prices are proxies, not observed capital flow, credit, opening depth or live fund NAV premium. Original 12 target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window is exposed development, not independent OOS.
