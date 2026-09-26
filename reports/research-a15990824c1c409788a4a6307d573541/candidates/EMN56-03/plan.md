# EMN56-03 分散路径动量

相同中期涨幅中，由较多同向交易日形成的趋势比少数跳涨更可能体现渐进信息吸收。

independent_exploration / variant。公式 `expm1(sum(log(close/pre_close)[t-119:t-20])) * abs(mean(sign(log(close/pre_close))[t-119:t-20]))`；必要父/去机制控制 `expm1(sum(log(close/pre_close)[t-119:t-20]))`。

保留120减20的中期窗口，加入已发生路径正负日差的幅度；不是调窗口。它是已知动量家族内独立选题，不宣称新母机制；父为相同返回链定义的端点动量。

若路径加权不胜端点动量或风险更差，否定本持续性实现；不能据参数不同认为有新alpha。

2已有改进(投资后现金估值、盈利现金条件低无形资产)+2独立探索(路径持续性、隔夜压力/日内承接)+1灵活客户融资桥；至少5个不同完整比较，全部实际账户/失败逐项复盘；第一项先复盘，原EMN42 Base、100万元、501会话、原科学门不变。

{'formations': 25, 'minimum_eligible_pool': 1393, 'source_observations': 47644, 'event_unit': 'unique company/formation-session price-path observation with complete fixed lookback; overlapping paths are not independent events', 'nonnull_rows': 47644, 'window': 'financial latest same-year report age 0..550; momentum 100 complete observations t-119..t-20; overnight/intraday 20 complete observations t-19..t', 'units': 'financial CNY; circ_mv 10000 CNY; all return logs dimensionless; percent signs never confused with fractions', 'missing_policy': 'NaN or nonfinite excluded before rank for every role; no zero-fill, no backfill, positive denominators; economic sign filters are explicit mechanisms.'}
