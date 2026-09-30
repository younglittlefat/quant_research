# 成长与红利股票风格的已实现波动分配：收益前冻结计划

159915创业板成长风格与510880红利股票风格在风险重估时波动可能分离。按近期已实现波动持较稳定风格可减少跌幅，但低波动可能错过成长反弹，两个风格仍相关且ETF不能直接观察未来风险溢价。

T收盘计算159915与510880各自近20个已知日收益的样本标准差，原始全持较低波动ETF，平局选创业板。必要控制用同两只ETF原始各半静态持有，隔离波动排序相对简单风格分散的增量。双方按真实Base当日总目标及完整44资产63日协方差向下封顶；动态两腿new_trade、控制两腿holding。

历史应用：AER227-03银行/券商相对价格领先和AER229-05医疗/消费静态双行业回答不同问题；本项以跨风格风险差决定持仓，对固定成长/红利组合检验风险调整配置，而非更换一个赢家行业或调整旧阈值。

可推翻结果：若较低波动几乎固定为一腿而另一腿无整手参与，或三情景对静态同池控制及Base的净值、回撤、费用无改善，则该冻结的风格风险分配不成立。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use the same Base gross target each formation and independently apply the down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 native raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum 5 CNY commission. All 44 return-library columns must be finite in the actual 63-session risk window, with all nine selected source carriers and active Base instruments observed; otherwise Base fallback. For item05, retained raw_amount is ETF secondary-market trading value (thousand CNY), not constituent volume, fund inflow or size-segment capital transfer; available at T close. Original 12 substantive target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window was previously exposed and is development, not independent OOS.
