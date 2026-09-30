# 五年与十年国债相对回撤管理：收益前冻结计划

AER230-03静态五/十年国债各半虽降低波动，却三情景输全十年债且减少长债贡献。若利率上行时长久期损失更深、回升时长久期收益更高，按相对水下损失选择久期或能保存上涨参与和下跌资本；此价格模式未直接观察收益率曲线。

T收盘分别用511010五年及511260十年国债ETF近63日总收益路径计算从窗口起点1累乘的当前回撤。十年债回撤严格比五年债深时原始全持五年债，否则全持十年债。必要控制精确AER230-03：两债原始各半静态梯形。双方乘真实Base当日目标总仓并经全44资产63日协方差向下封顶。动态两腿new_trade，控制两腿holding；无邻近阈值扫描。

历史应用：直接父AER230-03相对全十年债普通/成本/延迟-0.927/-1.013/-0.851pp，且只2目标、1实际有效成交。新机制由固定分散转为按长短久期相对已实现损失切换，检验避免长债下跌与保留长债回升是否能抵消交易和现金机会成本。

可推翻结果：若任一债券无整手买入，或条件配置对静态父及真实Base在三情景净值、风险和费用上无可靠改进，则该久期损失规则未获支持；收益率因果仍未知。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use the same Base gross target each formation and independently apply the down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 native raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum 5 CNY commission. All 44 return-library columns must be finite in the actual 63-session risk window, with all nine selected source carriers and active Base instruments observed; otherwise Base fallback. For item05, retained raw_amount is ETF secondary-market trading value (thousand CNY), not constituent volume, fund inflow or size-segment capital transfer; available at T close. Original 12 substantive target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window was previously exposed and is development, not independent OOS.
