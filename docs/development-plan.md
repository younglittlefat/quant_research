# 开发计划与进展

本 worktree 从 2026-09-11 开始执行[趋势跟踪持续研究要求](trend-continuous-requirement.md)。真实 Base 恢复、现行配置核对、五个实际持仓驱动账户、50 只 ETF 的来源执行检查和 NAS 恢复均已完成；扣除一手成本超过实际本金的两只国债 ETF，48 只可进入研究设计。首个经济机制已预注册，现金零目标记录修复保留原失败后重跑。进度和来源边界见[趋势记录](../reports/trend-continuous-v1/README.md)，正式状态通过中心 handoff 恢复。

2026-09-11：当前工作为 adaptive ETF 框架复盘的八项改进，主 agent 实施、验证并本地提交。

需求及阶段验收统一维护在 [framework-hardening.md](framework-hardening.md)，设计依据是[框架复盘实施方案](../reports/aer-cohorts-v1/framework-retrospective.md)。M1 已提交，M2—M4 实现与最终验收见该记录；不在本页重复实验清单或可变测试数字。

真实研究仍因原 24 项计划额度用尽而 paused；代码维护、测试和历史分类补注不增加预算，也不启动候选回测。恢复前读取[当前 handoff](agent-handoff.md)和中心状态。

此前 Base 重建、来源修复与 A01／A02／A12 的结果保存在[研究复盘](../reports/aer-cohorts-v1/source-and-funding-review.md)。旧开发计划全文保存在[开发历史](development-history-20260911.md)，原 0.1—0.6 架构选择、失败及验收记录未删除。
