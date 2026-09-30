# 医疗权益与国债的异类现金流分担：收益前冻结计划

AER229-05把医疗与消费两个权益需求行业等额持有，医疗亏损且共受权益风险。将消费腿换为十年国债价格敞口，可能在医疗承压时以主权债现金流平衡回撤；相同本金下债券机会成本、风险封顶现金和交易费也可能使改进无效。

候选从首次可用63日风险窗口起，每个T收盘对512170医疗ETF原始配真实Base当日总目标仓的10%，511260十年国债ETF原始配90%。必要控制精确复现AER229-05的512170医疗与159928消费各半。两者分别按44资产63日协方差向下封顶；三腿均为事前holding型，实际账户核新规则正目标与持仓。

历史应用：AER229-05普通/20bps/T+2收益-3.789/-5.493/-2.535%，三情景输固定消费控制；医疗原生净贡献-2979.63元，消费-1213.13元，风险封顶后新规则段现金75.351%。本项改的是权益行业间分散为权益与主权债异类现金流配置，不用邻近状态过滤器；精确父策略作同日强控制。不能事前认定债券正收益等于医疗对冲因果。

可推翻结果：若医疗与国债整手持有未实施，或三情景对精确父和真实Base无组合收益风险改进，异类现金流配置在此冻结样本不成立；现金、债券机会成本需分别解释。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use the same Base gross target each formation and independently apply the down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 native raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum 5 CNY commission. All 44 return-library columns must be finite in the actual 63-session risk window, with selected source carriers and active Base instruments observed; otherwise Base fallback. Original 12 substantive target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window was previously exposed and is development, not independent OOS.

## 收益盲实施勘误

原始50/50冻结计划保持原路径和字节。首次目标检查证明511260一手不可执行；按上述10/90份额在任何候选账户与收益生成前重冻。这不是收益优化，也不额外计数；复盘须披露债券占比、现金、持仓及费用。

失败回执：`artifacts/research-sessions/research-0df4abb9548a4e4192b90a07c4f0f467/pre-return-lot-failure.json`。
