# Round8 存储开发验收

完成 `CentralStore.latest_completed_session(lane)` 和 `archive_evidence(refs, workspace, progress=...)`。主任务负责在 session 结案接入后一个接口，并将阶段/数量输出到 stderr。

- 同 lane 的最新已完成 research 任务从现有 head/record 查询，排除 active、其他 lane 和 engineering_fixture；重新核对记录 SHA，无新表。
- 逐个验证所有不同本地路径及其声明 SHA，再按 SHA 归档去重。缺失本地原件时批量取回，批量登记后重新从 NAS 校验字节；缓存仅在本次调用内。
- 真实 MySQL fixture 中，3 个路径、2 份不同内容的归档使用 2 次连接；同内容的损坏副本、同路径冲突身份、缺失对象、下一次调用前被改动的本地/NAS 文件、登记后读回前被改动的对象均拒绝。
- 23 项不同相关测试通过：原存储及新增本地故障用例合计 22 项，真实 MySQL 新接口集成用例 1 项；最终无跳过或失败。全组 69.268 秒，新增实机 8.288 秒。早期基线的 opt-in 跳过不算通过。
- 正式 FIRE 记录只读查询找到了已完成的 `research-45483c7bfbbf429a84db1d2fe63ee8b1`，耗时约 0.23 秒、1 次连接；未修改 lane 账本。

原件、代码 SHA、XML 和计时见 `receipt.json` 的内容哈希归档及异目录回读。这里没有策略收益结论；五条 lane 的新研究由各自验收 agent 执行。

边界：本 helper 只负责证据归档，不替代研究资格/矩阵完整性检查。重复声明同一条路径按路径和 SHA 合并；不同路径不能凭同一 SHA 跳过本地损坏验证。归档耗时随文件规模变化，未承诺固定提速倍数。
