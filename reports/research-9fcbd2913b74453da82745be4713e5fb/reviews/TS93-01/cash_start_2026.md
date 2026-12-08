# TS93-01 · cash_start_2026

Service run `06c1170fc6144fc29278e6dafda5ec09`, archive `92569f72b14eb9068b7c1791596a95de2fa40a76afa32e9d60a58af07752bf6b`.

**公式**　每个会话先查旧席；仍在 E(t) 且未跌破此前 W 个收盘最低价则续持；空席或退出时，在 E(t) 中按正 M(60) 降序选一席。

Net return -20.5840%. Instrument PnL in CNY {'159218.SZ': 490.1699423250284, '159981.SZ': -4735.8493424499975, '513310.SH': 0.0, '588170.SH': -16338.311069500003}.

Maximum drawdown -43.5426%. Calendar-year PnL in CNY {2026: -20583.990469624972}.

Mean exposure 61.5585%, filled orders 5, fees 139.35 CNY, slippage 1160.64 CNY.

Direct control TS93-01-control net return -41.8893%. Double-cost return -21.5898%. Delayed return -23.1941%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 严格破位需要含 t 共 W+1 个完整正价且 P(t)<min P[t−W:t−1]，相等续持。旧席退池无条件退出，仍在池但通道价格缺失则保留并记不可判定。触发退出的旧席当格排除，下一会话可依同一入场规则重入。入场须有 61 个完整正价；两臂空仓均每日找一次，已占席且未退出即返回 prior，其他标的上涨、旧席 M(60) 转负均不触发重排。无合格者保持现金。直接对照同样每日监测，唯一差异是关闭破位事件，只在退池后让出旧席。把对照改为 20 日会同时改变空席首次入场和退池响应时间。 U16 为 TS89-01、TS90-05 通道持有家族重开，TS91-04 区间止损为近亲。R89 已用日频通道，R90 已用 40 日前低；这里改变空席领涨入场法并以同日历的被动续持隔离退出增量。记录破位、退池、缺价、再入、实际卖成时点、持期及异选段旧席/新席毛利。若触发后旧席反弹抵消所避跌幅和交易成本、净差未越 C3，或完全依赖单次崩盘，分别否定净增量或可重复性。收盘已发生的跌幅与隔夜跳空计入实账。[R89 公式](../../../trend-r89-proposal-draft-20261208/proposal-v2.md) · [R90 通道实现](../../../../src/quant_research_signals/dynamic_etf_continuation.py)

## 实际机制与账表

两臂在 223 个形成格中异选 180 格。异选区间候选、对照净损益分别为 -21846.11、-43151.40 元。全期候选相对毛利差 22330.20 元，节省的佣金和滑点 -1024.91 元，实际净利差 21305.29 元。候选年双边换手 5.348 倍，对照 1.070 倍。

旧席检查计数 {'hold': 219, 'break': 3}。按历史目标集合重入 0 次，实账卖成 2 笔。

同期实盘、被动账户、压力情景及连续全段体检见[总报告](../../README.md)。
