# 券商相对银行弱势的宽基风险信号：收益前冻结计划

券商业务更受资本市场交易和融资活跃度影响；若券商ETF相对银行ETF持续落后，可能提示宽基风险偏好收缩，提前降低沪深300暴露。银行和券商ETF价格只是行业股票价格代理，不直接观测银行信用、券商融资、资金流或监管行为。

T收盘计算512880券商与512800银行过去20日公司行动处理后复利收益。券商减银行差<-2个百分点时，候选次日原始159919半仓，否则全仓；必要去机制控制按159919自身20日收益<0半仓，否则全仓。信息ETF不交易，双方仅交易159919；同真实Base目标总仓及44资产63日协方差下封顶，阈值事前固定以避免把微小报价噪声当压力，不扫描。

历史应用：AER227-03在银行/券商之间选持仓，回答金融内部资产选择；本项用行业相对弱势作为宽基风险预算预警，不买卖银行或券商。AER233-03跨地域预警是市场传染，本项是行业结构风险，仍需以价格控制检验增量；历史有界不能证明首次。

可推翻结果：若行业载体不能在既有合同全窗观测、信号无实际目标/整手差，或对自身价格控制与Base三情景收益风险不足，则本实现不支持行业结构预警。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use same Base gross target each formation and independently apply down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum CNY5 commission. All 44 return-library columns must be finite in the actual 63-session risk window, with eight selected source carriers and active Base instruments observed; otherwise Base fallback. Relative ETF prices are proxies, not observed capital flow, credit, opening depth or live fund NAV premium. Original 12 target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window is exposed development, not independent OOS.
