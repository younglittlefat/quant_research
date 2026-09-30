# 宽基权益滚动回撤预算的连续风险垫：收益盲整手修订计划

宽基权益从近63日高点回撤后，固定半仓权益仍承担相同的股票价格风险；按事前15%价格回撤预算连续减少股票份额、把余额保留现金，可能保护资本复原能力。现金没有债券收益，风险封顶还可能进一步提高现金比率；反弹错失与逐日换仓可使固定半仓权益更优。

T收盘用159919近63日小数总收益自1累乘，当前财富相对窗口内含1的最高财富回撤dd<=0；原始权益份额clip(1+dd/0.15,0,1)，其余保持现金。必要控制原始固定159919权益50%、现金50%。两角色均以真实Base当日总目标仓为权重基数、各自受44资产63日协方差向下封顶；候选159919声明动态new_trade，控制159919声明holding。15%预算在收益前固定，不扫描邻值。

历史应用：AER225-04用水下持续比例在权益/黄金三只中选一，AER226-05在权益机会期按逆波动分股债风险，两者不连续根据股票价格损失幅度设资本风险垫。本项研究连续权益份额与固定等额的组合价值，仍属于广义组合保险家族，不声称学术首创。 收益盲整手勘误：原股债垫的首正长债目标约3974元，低于一手约11504元；将余额改为现金是可执行资本保全问题，不是择优收益结果。

可推翻结果：若权益风险垫没有使目标和实际成交相对固定半仓权益/半仓现金控制产生差异，或普通/20bps/T+2净收益回撤、现金机会成本和费用不足以支持，不能称价格回撤预算有组合价值。

原股债冻结计划、v2目标失败和原字节均保留；此版仍无账户与候选收益。现金是明确的机会成本，不把旧国债收益解释移用到此版。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use the same Base gross target each formation and independently apply the down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 native raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum 5 CNY commission. All 44 return-library columns must be finite in the actual 63-session risk window, with selected source carriers and active Base instruments observed; otherwise Base fallback. Original 12 substantive target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window was previously exposed and is development, not independent OOS.
