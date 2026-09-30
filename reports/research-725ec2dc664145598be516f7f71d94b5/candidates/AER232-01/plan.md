# 黄金储备仅在近期股金负协方差时启用：收益前冻结计划

AER231-01以黄金ETF替代宽基回撤预算留下的现金，黄金净贡献为正但现金减少、费用增加且普通/T+2仍弱于Base。若黄金储备的组合用途是对冲股票损失，只有近期两者负协方差时配置黄金或可减少无效保险；协方差会失稳，现金机会成本也可能更高。

沿用AER231-01的159919近63日回撤和15%权益预算，股票原始份额clip(1+dd/0.15,0,1)。在同63日159919与518880日收益样本协方差<0时，将余额投入518880；否则余额留现金。必要控制精确AER231-01：同样权益份额、余额始终投入黄金。双方用真实Base同日总仓并经44资产63日协方差向下封顶；两资产动态new_trade。负协方差是对冲定义而非事后收益拟合。

历史应用：直接父AER231-01三情景均胜现金父但普通/T+2仍输Base，黄金相对现金的组合价值与保险有效性未分清。本项在保持股票预算不变下，让有实际负协方差的黄金承担储备，其余保留现金；只是动态保险假设，不将历史正贡献推断为稳定避险因果。

可推翻结果：若收益盲目标未产生黄金整手参与，或三情景与精确父及真实Base的风险净值不支持、现金机会成本吞没保险收益，则该冻结的条件黄金储备不成立。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use the same Base gross target each formation and independently apply the down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 native raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum 5 CNY commission. All 44 return-library columns must be finite in the actual 63-session risk window, with all nine selected source carriers and active Base instruments observed; otherwise Base fallback. For item05, retained raw_amount is ETF secondary-market trading value (thousand CNY), not constituent volume, fund inflow or size-segment capital transfer; available at T close. Original 12 substantive target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window was previously exposed and is development, not independent OOS.
