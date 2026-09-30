# AER236-03：实施分母及固定宽基机会成本补充

原冻结复盘 `review.md` SHA256 `dcb508cadf5f1e65bf71b3afea69be6188d625e87f84f2b5dee6f585efbe0298` 保持原样。本补充不替换原预注册的静态六行业篮子控制，不改其收益或资格。

风险就绪的546个形成日里，信号有217日选择六行业篮子、329日选择宽基。普通账户执行时，六只行业ETF各有217个目标对齐应持日，但各仅实际持有189日，差28日。逐一核对六只载体的 `frozen_targets.parquet`、`holding_ledger.parquet` 与 `order_ledger.parquet`：每只在缺持的28日都有整手买入请求，成交均为零，原因均为 `policy_adjacent_reversal_cooldown`（相邻反向交易冷却），而不是未足一手、现金不足或T+2延迟。审计摘要 `artifacts/research-sessions/research-f639779ade4b4ff2b87f42f33ff0b9b3/qa/sector-gap-summary.json` SHA256 `3084543253ea232a75ee805baec29137e92f19c4fba27f62445d00914e0a854c`；原生参与回执也逐只记录217/189。217个信号日不可当成217个实持日或独立功效事件。

固定宽基机会成本另有前驱 AER235-03 的同609日、5万元、空仓起账、真实Base总仓与63日全资产协方差只向下封顶、100股整手、普通5bps/T+1、成本20bps/T+1、延迟5bps/T+2的原生 `matched` 账户。其冻结 `plan.md` SHA256 `e84503ed5d96d0fcba4cdc5f52d37f0aa2609c4bd11b46db4669309cf74349fa`、`review.md` SHA256 `e56df7465c60195c5246bb0ccdf1f8d0b5a384599dfea4ab0025db102478b96b` 报告固定159919.SZ年化约−2.011/−4.243/−3.089%；本项候选约−2.279/−5.118/−3.812%，历史描述性差约−0.268/−0.875/−0.723pp。旧试验并非本项的正式配对控制，不能把这一跨试验差值当新的配对功效或本项登记比较；但它提示“胜固定行业篮子”不等于“胜固定宽基”，更不能证明离散度择时净价值。