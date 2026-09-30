# 股市压力下军工相对韧性与国债备用：收益前冻结计划

AER230-05在宽基价格压力日无条件用军工股替代国债，普通和20bps对国债控制占优但T+2反转。军工价格若在压力中仍相对宽基坚挺，股票风险承担可能更合理；相对强不保证未来收益，转向国债又可能牺牲军工弹性并增加成本。

T收盘159919近20日复利收益<0为宽基价格压力；压力且512660近20日复利收益高于159919时全持512660，压力但未相对领先时全持511260，其余全持159919。必要控制精确AER230-05：压力日无条件512660，其余159919。双方乘真实Base同日目标总仓并受完整44资产63日协方差向下封顶。三个候选必要资产与父两资产均按动态new_trade声明。

历史应用：直接父AER230-05候选对其国债必要控制三情景+1.380/+3.051/-1.544pp，延迟反转；该改进把无条件行业抗压假设变为可证伪的相对价格韧性假设，不是更改压力窗口或相邻阈值。512660为军工股票ETF；相对强度与公共采购/政策现金流无直接观测关系。

可推翻结果：若军工和国债备用未均实际新买，或与精确父及真实Base的三情景净值风险比较无稳定改进，则此相对韧性判据不足以支持策略；时滞与载体机会成本须单列。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use the same Base gross target each formation and independently apply the down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 native raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum 5 CNY commission. All 44 return-library columns must be finite in the actual 63-session risk window, with all ten selected source carriers and active Base instruments observed; otherwise Base fallback. For item04, retained raw_amount is ETF secondary-market trading value (thousand CNY), not constituent volume, fund inflow or size-segment capital transfer; available at T close. Original 12 substantive target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window was previously exposed and is development, not independent OOS.
