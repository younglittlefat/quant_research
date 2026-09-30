# 宽基回撤预算的黄金储备：收益前冻结计划

AER230-04按宽基价格回撤连续缩减权益后把余额留现金，三情景不胜固定半仓且新规则现金均重71.863%。若黄金ETF价格在股票回撤阶段保留购买力，替换现金余量可能改善资金效率；黄金本身会下跌，更多交易和风险封顶可抵消收益。

T收盘用159919近63日总收益序列从1累乘，dd=末值/max(1,窗口最大值)-1；股票原始份额clip(1+dd/0.15,0,1)，其余给518880黄金。必要控制精确AER230-04最终v3：同一股票份额，余量现金。真实Base同日总目标仓为基数，双方各受完整44 ETF近63日协方差向下封顶。股票和黄金动态new_trade，父股票动态new_trade。15%是前驱冻结预算，不扫邻值。

历史应用：精确父AER230-04年化普通/成本/延迟-2.310/-4.365/-2.881%，三情景输固定半仓权益/现金；本项只改变风险垫余量的经济载体，从零收益现金到可涨跌黄金，不宣称已识别黄金避险因果。AER225-04的水下持续时间选单一股/金资产与连续回撤份额不同。

可推翻结果：若黄金必要载体在新规则段无正目标或整手持有，或黄金替代现金后三情景收益风险和费用相对精确父及真实Base不支持，则该冻结储备实现不成立；不能据此否定所有黄金缓冲。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use the same Base gross target each formation and independently apply the down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 native raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum 5 CNY commission. All 44 return-library columns must be finite in the actual 63-session risk window, with all ten selected source carriers and active Base instruments observed; otherwise Base fallback. For item04, retained raw_amount is ETF secondary-market trading value (thousand CNY), not constituent volume, fund inflow or size-segment capital transfer; available at T close. Original 12 substantive target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window was previously exposed and is development, not independent OOS.
