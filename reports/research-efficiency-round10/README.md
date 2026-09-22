# Round10交付入口

需求、进展、逐候选结果及与前轮的研究质量比较统一维护在[Round10文档](../../docs/research-efficiency-round10-requirements.md)。本目录只放本次工程与父任务核验原件，候选详细报告保留各自中央task的`reports/<run_id>/candidates/`目录。

- `entry.json`：入场旧规范存档和最初中央只读库存，FSTA拼写错误已在后续回执更正，原件保留。
- `receipts/engineering.json`：122项相关测试最终通过状态、源码及失败/成功XML归档引用。
- `receipts/lane-preparation.json`：合入main后五lane同经济合同运行时接续和预检。
- `receipts/fire-snapshot-real-check.json`、`fire-snapshot-runtime.json`：FIRE真实快照分离问题的零账户复现、修复、25项定向回归及五lane后续运行时接续；趋势58保留原执行版本。
- 三lane验收、实际实现与前驱检查、worktree保全回执放`receipts/`；趋势58/FIRE45/AER221各5/5/5，父原账核验通过。研究者自行归档账户，父任务只读核验不重复回测。
- `completion.json`及`receipts/final-parent-verification.json`：三task原时钟的串行顺序、结案与原件回读、生产调度SHA、父汇总NAS包和中央发布。后续开发目录保全与文档最终状态追加在housekeeping回执，旧completion及其文档版本保持。

父任务总时钟在开发worktree的`artifacts/research-efficiency-round10/timing.jsonl`，保留原开始时间。最终归档前收齐该时钟；最初设置与读取的未计时部分保持未知。

全部收尾已完成：原总时钟已封存，三个研究与一个开发worktree均完成NAS归档、异目录回读并保全撤销，R3依赖保留。五lane最终main预检通过。开发测试/时钟保全见`receipts/development-retirement.json`，最终检查见`receipts/final-main-check.json`；最新文档与中央追加版本见[housekeeping.json](housekeeping.json)，原completion及其冻结报告保持不变。
