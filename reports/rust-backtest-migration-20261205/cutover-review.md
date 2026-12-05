# Rust 回测服务一期切换审查

2026-12-05。本次一期范围为趋势、FIRE、AER 和红利四条研究线；FSTA、EMN 及其他入口列入二期。本文记录正常切换所需条件和已完成的工程事实，不授权切换现役实例。中断恢复、检查点恢复、失败重试恢复及相关演练不在本次范围。[迁移需求](../../docs/research-framework/rust-backtest-service-requirements-20261205.md) · [本轮记录](README.md)

## 正常切换所需条件

[Python 队列](../../src/quant_research_backtest_service/jobs.py)从整个活动队列选择作业，没有按构建区分；[Python worker](../../src/quant_research_backtest_service/worker.py)选中作业后才校验计划构建，不匹配时会写失败事件。[Rust worker](../../rust/backtest-service/src/worker.rs)在领取前拒绝未支持或错构建的作业，保持原状态，但不自动跳过队头。唯一锁保证同一队列只有一个 owner，不能单独解决不同构建的派发问题。

正常接替前须暂停所有会创建或改变活动作业的入口，持受保护的部署互斥及原队列锁核验 `queued`、`replaying`、`verifying`、`sealing` 均为空，再交接唯一 owner；四条研究线的计划、构建和完整 runner 先分别准入。旧构建的失败或未完成记录保留原状态，不纳入本次作业。签发结果必须绑定原计划和完整角色，并核对实际归档字节。

[现有 `activate.ps1`](../../ops/backtest_service/activate.ps1)停旧 API 并查询活动作业，但本地运营入口仍能直接写队列；仅停 API 和一次计数不足以排除切换间隙的新作业。[现有启动脚本](../../ops/backtest_service/start.ps1)及[安装宿主](../../ops/backtest_service/host.py)固定执行 Python。原生发布物仍需受保护的停写、排空、唯一 owner 和无窗口启动入口；在这些条件以及工程隔离验证完成前不切换。

## 检查点与计时的既有事实

Rust 工程代码的[检查点](../../rust/backtest-service/src/worker_checkpoint.rs)采用不可覆盖 v2 文件，[队列](../../rust/backtest-service/src/queue.rs)通过带 `checkpoint_committed` 的事件记录已提交引用。现有[趋势计时工具](../../ops/backtest_service/trend_round_timings.py)仍按固定 v1 文件名和 claims 读取，不能直接解释 v2 文件及其新增事件；本次不实施检查点恢复或相关演练。未知 CPU 或阶段时间保持 `null`，不填零。

## 已完成的工程事实

历史 Windows 工程 fixture `qr_bt_eng_rust_t_948a766abce2_` 包含锁竞争、失锁拒写、断连接续及事件一致性检查；其专用表已清理，相关检查本次不再重复。隔离 NAS/MySQL 归档 fixture `qr_bt_eng_rust_a_1f29b0e173dd_` 已验证并发同哈希、目录冲突、内容篡改拒绝及 SMB hard-link，相关对象和目录保留。此前 `qr_bt_eng_rust_a_bf703d242267_` 的并发注册失败记录也保留；针对锁升级风险的修复在新 fixture 通过，但服务器诊断权限不足，不能断言原失败已证实为死锁。

只读工程盘点扫描了标准目录中的 125 个安装、10 个活动指针和 46 个匹配任务；逐级句柄检查显示其中 36 个不同归档根与本轮独立工程根不重合，身份结果摘要为 `5370a6fd928662acabf7880b91c735fef616459ae0cb6a0cc55eb61a6f4fa0ca`。原始盘点文件 SHA-256 为 `c1b5c726642f9b882f048ccb908121c05f1a7fc5cf1db027f708a1b19ce0ac05`。扫描外安装、手动实例、其他用户、服务端别名及运行期间的路径保护尚未证明，工程隔离 gate 仍关闭。

这些工程事实不代表四条研究线的完整 runner、独立核验、受保护签发或正式权限已经完成。当前不开展中断恢复、重试恢复或回切演练。
