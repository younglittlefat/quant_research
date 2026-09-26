# EMN56-05 客户融资覆盖应收

客户预付融资与客户欠款应联合看；按收入衡量的净客户融资高，可能减少外部营运资本需求。

flexible / variant。公式 `(coalesce(contract_liab,adv_receipts)-accounts_receiv)/revenue`；必要父/去机制控制 `-accounts_receiv/revenue`。

客户融资减应收的当年收入标准化桥，不是总营运资本同比释放，也不是预收天数变化与CFO拼分；父为去客户融资的同单位应收负担。

若增加客户融资端未胜纯应收负担，或高值只是行业/困境暴露，则本客户侧桥不支持净收益改善。

2已有改进(投资后现金估值、盈利现金条件低无形资产)+2独立探索(路径持续性、隔夜压力/日内承接)+1灵活客户融资桥；至少5个不同完整比较，全部实际账户/失败逐项复盘；第一项先复盘，原EMN42 Base、100万元、501会话、原科学门不变。

{'formations': 25, 'minimum_eligible_pool': 1275, 'source_observations': 6047, 'event_unit': 'unique company/fiscal-period/actual maximum source announcement', 'nonnull_rows': 45014, 'window': 'financial latest same-year report age 0..550; momentum 100 complete observations t-119..t-20; overnight/intraday 20 complete observations t-19..t', 'units': 'financial CNY; circ_mv 10000 CNY; all return logs dimensionless; percent signs never confused with fractions', 'missing_policy': 'NaN or nonfinite excluded before rank for every role; no zero-fill, no backfill, positive denominators; economic sign filters are explicit mechanisms.'}
