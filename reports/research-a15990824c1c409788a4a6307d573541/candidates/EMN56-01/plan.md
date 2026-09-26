# EMN56-01 投资后现金估值

经营现金扣除购建长期资产现金支出后，再与流通市值比较，检验低估值是否被投资需求吞噬。

historical_improvement / variant。公式 `(n_cashflow_act-c_pay_acq_const_fiolta)/(circ_mv*10000)`；必要父/去机制控制 `n_cashflow_act/(circ_mv*10000)`。

E53-14原文指出现金未扣投资。按实际资本支出现金扣除，而非EMN55覆盖比同比；它仍非股权自由现金流，因为没有分离维持性投资、净借款及归母份额。

若扣投资后不能胜同池CFO收益率且无风险收益改善，则该现金桥接实现被削弱；不否定所有现金价值。

2已有改进(投资后现金估值、盈利现金条件低无形资产)+2独立探索(路径持续性、隔夜压力/日内承接)+1灵活客户融资桥；至少5个不同完整比较，全部实际账户/失败逐项复盘；第一项先复盘，原EMN42 Base、100万元、501会话、原科学门不变。

{'formations': 25, 'minimum_eligible_pool': 1375, 'source_observations': 6355, 'event_unit': 'unique company/fiscal-period/actual maximum source announcement', 'nonnull_rows': 47593, 'window': 'financial latest same-year report age 0..550; momentum 100 complete observations t-119..t-20; overnight/intraday 20 complete observations t-19..t', 'units': 'financial CNY; circ_mv 10000 CNY; all return logs dimensionless; percent signs never confused with fractions', 'missing_policy': 'NaN or nonfinite excluded before rank for every role; no zero-fill, no backfill, positive denominators; economic sign filters are explicit mechanisms.'}
