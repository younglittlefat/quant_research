# 股票左尾条件黄金储备：收益前冻结计划

AER231-01无条件黄金替代现金有组合改善，AER232-01总体负协方差门没有改善普通及延迟。平均协方差与股票受损日保护不同；若黄金只在近期股票最差日仍上涨，回撤储备才可能是保险。黄金尾部关系可能不稳定，留现金也有机会成本。

沿AER231-01用159919近63日回撤算权益原始份额clip(1+dd/0.15,0,1)。在同63日股票收益最差13天中，518880黄金收益算术均值>0才把余量投黄金，否则留现金。必要控制精确无条件黄金父：同股票份额且余量始终黄金。双方同真实Base当日目标总仓及完整44资产协方差下封顶；只观测T收盘已知收益，不称未来保险。

历史应用：AER232-01用全样本线性协方差过滤失败，且AER231-01正金贡献不证明尾险。本项明确换成股票左尾共同收益的条件风险保险，针对前驱未检验的亏损日保护而非相邻协方差阈值；同权益预算和精确父隔离储备角色。

可推翻结果：若左尾判据不改变实际黄金整手/现金，或相对无条件黄金父与Base三情景净值风险不能持续支持，则该冻结的左尾条件保险失败。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use the same Base gross target each formation and independently apply the down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 native raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum 5 CNY commission. All 44 return-library columns must be finite in the actual 63-session risk window, with all five selected source carriers and active Base instruments observed; otherwise Base fallback. For item04, retained raw_amount is ETF secondary-market trading value (thousand CNY), not constituent volume, fund inflow or size-segment capital transfer; available at T close. Item05 raw open/pre-close and close/open are original quote-shape proxies, not independently adjusted overnight total returns; corporate-action adjustment, news and flow are not inferred. Original 12 substantive target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window was previously exposed and is development, not independent OOS.
