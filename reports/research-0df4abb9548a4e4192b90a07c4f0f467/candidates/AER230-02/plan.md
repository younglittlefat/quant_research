# 名义长债亏损时有色期货价格风险分担：收益前冻结计划

AER228-05仅在金债样本协方差为负时加黄金，暴露稀少且输固定长债。若十年国债ETF价格近20日下跌、同时有色金属期货ETF价格上涨，两个可交易价格可能反映对名义久期不利而对工业金属有利的冲击；有色期货并非CPI、煤价或实际通胀，需求衰退及滚动损耗可使这一价格对冲失败。

T收盘511260十年国债ETF近20日复利总收益严格<0且159980有色金属期货ETF近20日复利总收益严格>0时，候选原始159980/511260各半，否则全511260；必要控制精确复现AER228-05的518880黄金ETF与511260近63日样本协方差<0时各半、否则全511260。各自用真实Base当日总目标仓与44资产63日协方差向下风险封顶。159980和债券都按动态new_trade声明。

历史应用：AER228-05三情景收益+2.432/+0.818/+2.965%，虽然胜真实Base，仍输固定511260的+2.912/+2.437/+3.248%，对固定债仅6个目标/5个成交事件。本项改为可证伪的名义久期价格亏损与有色期货价格正向共现，不是替换黄金代码或微调协方差阈值；精确旧机制作强控制，固定债历史机会成本亦报告。官方2023Q2联接报告只核159980身份，不提供PIT首发和价格因果。

可推翻结果：若债券亏损与有色上涨共现未带来真实有色新买，或三情景相对精确父、固定债历史参照及真实Base无法补偿风险和成本，则仅否定该冻结价格共现对冲。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use the same Base gross target each formation and independently apply the down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 native raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum 5 CNY commission. All 44 return-library columns must be finite in the actual 63-session risk window, with selected source carriers and active Base instruments observed; otherwise Base fallback. Original 12 substantive target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window was previously exposed and is development, not independent OOS.
