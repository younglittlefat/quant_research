# FIRE47 继承参考校验事件

最终 `task-progress` 首次返回候选 N/M/R=5/5/5、`unbound_results=[]`，但旧参考 `completed=1872`、`reviewed=1871`，整体 `ready=false`。唯一格 `I12A3_c5_adv_participation_staged_execution/2021-01-04__2025-12-31/delay` 报 `reference review metrics differ`。真实失败回执保存在 `receipts/task-progress-reference-failure.json`，本轮没有重算或覆盖任何旧参考格。

只读逐SHA复现：manifest 登记和实际均为 `ce3fd1f28ef3f7bfcb8f4f023fd6dc9a1416e217eb69ffe977dff3da95fccc4e`；review 均为 `3c23f6a0ebbeb1d3957ad60628c1cf807d5ff3353ffc634bfb9b05cec58abe1d`；daily_equity.parquet 登记与实际均为 `949655199f0c0c81b40c7890dd1365616752969e4525316c3713a5c5e891323b`。账户1212行、账号与review关联一致。当前 `metrics(daily.daily_return)` 的 `annual_return=0.13307003271560292`；冻结review为 `0.13307003271560314`，仅相差 `-2.220446049250313e-16`。波动、回撤、Sharpe、累计收益与会话数精确相等。原生账户及原review都未损坏，精确浮点字典比较触发误报；不可把ready=false改写成通过。

本研究责任者不修改公共校验器、生产或冻结历史字节。父任务已收到原件SHA和差值，必要的最小工程修复须单独完成并验证后，本run才重新运行整体task-progress和closeout。此处保留首次失败与后续实际回执，不能冒充一次即通过。