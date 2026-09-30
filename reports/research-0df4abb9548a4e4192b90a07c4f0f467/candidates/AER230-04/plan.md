# 宽基权益滚动回撤预算的连续风险垫：收益前冻结计划

宽基权益从近63日高点回撤后，等额股债仍持有相同权益风险；用事前15%价格回撤预算连续减少股票份额并移向国债，可能保护资本复原能力。该价格垫既非保险合约也不保证止损，回撤后反弹、逐日换仓及风险封顶可能使简单等额配置更优。

T收盘用159919近63日小数总收益自1累乘，当前财富相对窗口内含1的最高财富回撤dd<=0；原始权益份额clip(1+dd/0.15,0,1)，511260国债为余数。必要控制事前固定159919/511260各半。两角色均乘真实Base当日目标总仓、各自受44资产63日协方差向下封顶；动态两腿new_trade，静态控制两腿holding。15%预算在收益前固定，不扫描邻值。

历史应用：AER225-04用水下持续比例在权益/黄金三只中选一，AER226-05在权益机会期按逆波动分股债风险，两者不连续根据股票价格损失幅度设资本风险垫。本项研究连续权益份额与固定等额的组合价值，仍属于广义组合保险家族，不声称学术首创。

可推翻结果：若权益风险垫没有使目标和实际成交相对等额控制产生差异，或普通/20bps/T+2净收益回撤、现金和费用不足以支持，不能称价格回撤预算有效。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use the same Base gross target each formation and independently apply the down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 native raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum 5 CNY commission. All 44 return-library columns must be finite in the actual 63-session risk window, with selected source carriers and active Base instruments observed; otherwise Base fallback. Original 12 substantive target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window was previously exposed and is development, not independent OOS.
