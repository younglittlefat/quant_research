# Round8：陈旧运行版本拦截和冻结计划接续

发现的问题：标准 campaign 入口未调用中心账本已有的运行版本 preflight。修复中央 runtime 登记后，即使经济合同、数据、代码和原计划完全相同，版本编号递增也会让既有计划的严格比较失败。

本次修改（源码提交 `14e01c4`，基于 `cd09439`）：

- `continuity/session.py`：取得真实 state 后立即执行既有 `ledger._preflight(state)`，在候选 targets 或收益执行前拦截陈旧代码、环境或 Base 原件。
- `continuity/campaign_delivery.py`：`contract_binding` 可显式传入完整 frozen plan。先验证旧版本确实存在且对应原 SHA；仅当前与旧 mandate SHA 相等、binding 除版本编号外完全一致、当前 preflight 通过时，保留原 binding。
- `runner.py`：续跑全计划严格比较前调用上述入口。原 code_files、source_identities、cohort、费用和其他字段继续原比较；不修改 plan、首项结果或失败原件。

验证：最终 campaign、resume、session 三组共 **37 项通过**，36.38 秒；其中新增 7 项。陈旧 runtime 在 targets 前被挡；同口径版本刷新后继续第二项，首项 targets 未再调用、原 plan 和首项 result 字节不变、原第二项失败原件保持；经济合同、来源、代码、cohort 变化或刷新后 runtime 再失配均拒绝。

这是公共流程修补，不自动迁移本轮已经冻结的计划。代码真正发生变化的旧计划仍不能凭版本刷新接续；父任务须等当前五条 lane 都完成后再合入，当前研究中的一次性版本修正另留原件和操作回执。无生产变化，无正式 lane 中心写入，无新增账本、schema 或迁移框架。

源码、最终 XML 和计时已按 `receipt.json` 归档并异目录回读；本临时 worktree 由父任务完成保全撤销。
