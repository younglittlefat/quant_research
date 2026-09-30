# 成长风格相对趋势参与：收益前冻结计划

AER233-01连续最小方差把成长持续纳入并三情景输固定红利，成长亏损抵消红利贡献。若成长只在自身上涨且超过红利时参与，或可保留成长强势段，同时避免低方差权重机械持有弱势成长；相对趋势可能反转或频繁换仓。

T收盘以159915创业板成长与510880红利过去63日复利收益判断：成长收益>0且>红利时各50%，否则100%红利。必要直接父为AER233-01连续两资产最小方差：成长份额clip((红利方差-协方差)/(成长方差+红利方差-2协方差),0.1,0.9)，分母近零为0.5。双方乘真实Base当日总目标，各自按44资产63日协方差向下封顶，无杠杆或事后风险配平。

历史应用：直接父AER233-01的成长真实平均仓位10.152%，普通年化-3.329%，相对固定红利-3.953pp。风险协方差不能识别成长持续下行。本项改变决策驱动为相对正趋势的条件参与，同时保留红利防御锚，不靠邻近方差窗口或阈值优化；以精确直接父检验改进。

可推翻结果：若成长条件不能生成整手新买或目标实质等同于父，或三情景对精确最小方差父、固定红利历史强参照和Base没有支持，则该冻结条件参与机制不成立。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use same Base gross target each formation and independently apply down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum CNY5 commission. All 44 return-library columns must be finite in the actual 63-session risk window, with eight selected source carriers and active Base instruments observed; otherwise Base fallback. Relative ETF prices are proxies, not observed capital flow, credit, opening depth or live fund NAV premium. Original 12 target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window is exposed development, not independent OOS.
