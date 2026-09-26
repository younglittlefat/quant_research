# 本轮股票收益前边界修复

本修复属于 2026-09-26 全五 lane 研究中实际遇到的工程问题，不另立优化轮次，不改变科学资格或生产。股票 task `research-a15990824c1c409788a4a6307d573541` 当时没有 workload 和账户；原失败 plan、delivery-summary、代码及日志保留。

1. 股票原 cohort 为 2024-03-26 开始的 501 个会话，真实首形成日是前一交易日 2024-03-25。原实现校验把形成日必须在账户区间内作为条件，导致合法 T+1 形成被拒。新版仅 v2 允许经真实 market.calendar 证明、恰为账户首日前一交易日且同时存在于冻结目标和 decisions 的信号。要求账户 calendar 是 market 的连续切片；保存完整市场日历哈希；持仓周期与 T+1/T+2 实际参与按该前置信号对齐。v1、非相邻日、无真实目标/日历、错节奏仍拒绝，零目标退出后的残仓不能充当参与。
2. 股票 04 在收益前发现私有实现额外剔除行业股票数少于 14 的行业，2024-06-25 只剩 7 个行业，行业最多 7 个名额无法填满原定 50 个。原经济定义并未要求至少 14 股行业。代理另存修正版，按每行业 min(7, floor(n/2)) 保证独立匹配；公式、50 名额、2% 单股权重、行业上限、财务时点、费用、cohort 和科学门保留。此修正改变可用池和行业残差分布，必须在股票报告披露，不声称目标字节未变。
3. 原零账户 campaign repair 已允许 code_files 修正，但 research_policy 的整体比较连 provider_ref 的源码 SHA 都锁定。现仅把 provider_ref、private_dependencies 视为代码引用，要求新旧同名声明、每个引用严格为 Python path/sha256 并逐件核验；新旧源码均纳入 NAS 证据。其余政策及所有 experiment、角色、资金、cohort、Base、中央经济条款仍严格一致。已有 workload、账户或执行事件的旧 campaign 仍不能用 repair 抹除。代码引用正确不能自动证明公式正确，仍需研究者的差异审查和目标验证。

验证：先在原日期实现上重现失败（1 failed/9 deselected），修复后 71 项相关测试通过；加入代码引用边界后，对受影响文件控制字符扫描、py_compile，再运行完整定向集合，77 passed in 60.28s。77 包含先前 71，不能相加为 148。新增覆盖 T+1/T+2 首交易、零退出、v2 双期摘要、八类非法日期/声明、纯代码更正保全，以及经济政策改变、引用夹带政策、缺源、非 Python 源码和撤销声明等拒绝。测试使用 fixture，不跑经济账户。

兼容性：按已封存 SHA 从 NAS 异目录恢复 AER224/FIRE48/趋势61 的 15 个比较、258 个角色，逐一重建实际参与和 v2 摘要，原 economic review 验证不变，经济账户重算 0。回执见 receipts/implementation-calendar-compatibility.json。最初辅助验证器 verify_calendar_fix.py 误把已经搬移的旧路径当作仍存在，未传 frozen_refs，报缺失；v2 改为读旧封存 manifest SHA 恢复，原脚本保留。这个辅助调用失败不是账户遗失，也未改写旧证据。

公共运行时变化限定 continuity/implementation.py 和 continuity/campaign_delivery.py。五 lane 在无 lease/pending 条件下续接同一经济 mandate，并验证资金、累计消耗、历史曝光、trials、确认和轮次不变；回执另存 receipts/implementation-calendar-runtime.json。前三条 completed task 不改；股票继续原 task；FSTA 用该运行时新建 task。原 setup 的旧运行时不覆盖。生产调度哈希另在最终收口核对。
