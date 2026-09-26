# EMN56-04 隔夜压力后的日内承接

20日隔夜价格压力若由同段日内上涨承接，可能反映暂时卖压而非持续基本面恶化。

independent_exploration / unknown。公式 `-sum20(log(open/pre_close)), eligible only sum20(log(close/open))>0`；必要父/去机制控制 `-sum20(log(open/pre_close)) without intraday sign eligibility`。

用原始开盘/除权昨收和收盘/开盘分解交易时段；无成交额权重、无5/60到20/120窗口替换。历史查询有界，未证明首创。父控制去掉日内承接筛选，匹配/反向保留筛选。

若承接条件不胜无条件隔夜反转或成本/风险恶化，则未支持暂时压力吸收；20日历史模式并不保证当日开盘成交。

2已有改进(投资后现金估值、盈利现金条件低无形资产)+2独立探索(路径持续性、隔夜压力/日内承接)+1灵活客户融资桥；至少5个不同完整比较，全部实际账户/失败逐项复盘；第一项先复盘，原EMN42 Base、100万元、501会话、原科学门不变。

{'formations': 25, 'minimum_eligible_pool': 158, 'source_observations': 48461, 'event_unit': 'unique company/formation-session price-path observation with complete fixed lookback; overlapping paths are not independent events', 'nonnull_rows': 48461, 'window': 'financial latest same-year report age 0..550; momentum 100 complete observations t-119..t-20; overnight/intraday 20 complete observations t-19..t', 'units': 'financial CNY; circ_mv 10000 CNY; all return logs dimensionless; percent signs never confused with fractions', 'missing_policy': 'NaN or nonfinite excluded before rank for every role; no zero-fill, no backfill, positive denominators; economic sign filters are explicit mechanisms.'}
