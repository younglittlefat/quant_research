# AER233 结案后用语勘误

已冻结、已在中央结案与 NAS 支持包引用的 `README.md`（SHA256 `c86ce50abc1e7ed8c5ff348dde7465c1b6a6ef0fee33acc2bdb3752e50e5f461`）中，“审计覆盖 565 名市场成员”应读为“审计并逐 SHA 验证来源 bundle 的 `inputs/market150/` 下 565 份文件”。`source_audit.py` 中的计数逐一遍历 bundle 文件名，变量 `market_members_verified` 是遗留字段名，不代表 565 只证券或 565 个市场成员。该处用语错误不影响 44 列收益库、609 日期、五个选定载体、原生账户或经济结论。保留冻结原文及 SHA，仅通过本勘误说明事实，不改写已结案引用。
