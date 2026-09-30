# 中央收尾补登记（AER235-02-R1）

首次执行中央 `closeout` 被拒绝，错误为 `continuity: new trials missing task deliveries`，列出的唯一 trial 是 `AER235-DURATION_COST_HURDLE-DEVELOPMENT-REPAIR1`。该 trial 已因漏建评价输出目录而以 `infrastructure_failure`/`blocked` 结束；失败时尚未写出目标 parquet，因此没有新增账户、收益或可做的经济比较。原[零账户失败记录](../candidates/AER235-02-R1/review-zero-account-failure.md)和 trial 回执保留。

补救仅把该原 trial 与既有失败报告关联，登记 `AER235-02-R1-zero-account`，`classification=variant`、`status=blocked`。没有补造账户、注册 comparison 或登记经济 review；中央 N/M/R 仍为 5/5/5，正式比较仍为 5 项。补登记脚本为 `tools/research/research-1583e8987c014d4fa4baabee11314095/complete_repair1_failure.py`。后续 R2 九账户结果及经济结论不受影响。