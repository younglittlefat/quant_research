# 港股早期预警的黄金桥接：收益前冻结计划

AER233-03港股先跌时减半沪深300，相对本地价格压力控制改善，但普通收益仍低于Base且现金机会成本未排除。若风险不是所有资产同步下跌，早期预警时把撤出的半仓置于黄金可能保存防御并减少纯现金拖累；黄金也可能在同一冲击中下跌。

T收盘以159920恒生ETF和159919沪深300ETF过去20日复利收益判断：港股<0且内地>=0时，候选原始权重159919=0.5、518880黄金=0.5，否则159919=1；必要直接父为AER233-03原规则同一预警下159919=0.5且余量现金，其他日159919=1。两者按真实Base当日总目标乘权重，并各自以完整44资产63日协方差仅向下封顶。黄金是可交易避险资产，不保证危机收益；信息T收盘后才用于T+1/T+2。

历史应用：直接父AER233-03出现普通+2.004pp对本地风险控制但-1.722pp对Base，并有约64%全期现金。本项保持预警和沪深300权重不变，改动资金去向为黄金桥接，检验现金机会成本与黄金避险贡献；不是把原始400个状态日当成有效事件，也不扫减仓比例。黄金暴露、费用及风险封顶使纯信号因果仍有限。

可推翻结果：若黄金整手/持有无法合法执行，或对精确港股预警现金父和真实Base三情景净收益风险无稳定改善，则冻结的黄金桥接实现不获支持。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use same Base gross target each formation and independently apply down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum CNY5 commission. All 44 return-library columns must be finite in the actual 63-session risk window, with eight selected source carriers and active Base instruments observed; otherwise Base fallback. Relative ETF prices are proxies, not observed capital flow, credit, opening depth or live fund NAV premium. Original 12 target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window is exposed development, not independent OOS.
