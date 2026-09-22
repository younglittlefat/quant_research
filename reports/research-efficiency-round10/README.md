# Round10交付入口

需求、进展、逐候选结果及与前轮的研究质量比较统一维护在[Round10文档](../../docs/research-efficiency-round10-requirements.md)。本目录只放本次工程与父任务核验原件，候选详细报告保留各自中央task的`reports/<run_id>/candidates/`目录。

- `entry.json`：入场旧规范存档和最初中央只读库存，FSTA拼写错误已在后续回执更正，原件保留。
- `receipts/engineering.json`：122项相关测试最终通过状态、源码及失败/成功XML归档引用。
- `receipts/lane-preparation.json`：合入main后五lane同经济合同运行时接续和预检。
- `receipts/fire-snapshot-real-check.json`、`fire-snapshot-runtime.json`：FIRE真实快照分离问题的零账户复现、修复、25项定向回归及五lane后续运行时接续；趋势58保留原执行版本。
- 后续各lane验收、实际实现与前驱检查、worktree保全回执继续放`receipts/`；研究者自行归档账户，父任务只读核验不重复回测。

父任务总时钟在开发worktree的`artifacts/research-efficiency-round10/timing.jsonl`，保留原开始时间。最终归档前收齐该时钟；最初设置与读取的未计时部分保持未知。
