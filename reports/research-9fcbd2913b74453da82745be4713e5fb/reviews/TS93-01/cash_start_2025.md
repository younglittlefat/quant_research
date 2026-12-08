# TS93-01 · cash_start_2025

Service run `a4825d1daa854690b138b700dc5e5625`, archive `9d30bb9fb7c5bb51214d17ccc15b49dd713f01e06ac20bf832aa0102dc137338`.

**公式**　每个会话先查旧席；仍在 E(t) 且未跌破此前 W 个收盘最低价则续持；空席或退出时，在 E(t) 中按正 M(60) 降序选一席。

Net return -12.2881%. Instrument PnL in CNY {'159502.SZ': 694.9929262500082, '159529.SZ': 0.0, '515880.SH': -7397.981958499999, '520500.SH': 0.0, '562880.SH': -3236.1081768749746, '588990.SH': -2349.0419506749995}.

Maximum drawdown -30.4757%. Calendar-year PnL in CNY {2025: -12288.139159799965}.

Mean exposure 47.3488%, filled orders 7, fees 193.43 CNY, slippage 1611.31 CNY.

Direct control TS93-01-control net return 63.2884%. Double-cost return -13.8378%. Delayed return 53.2267%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 严格破位需要含 t 共 W+1 个完整正价且 P(t)<min P[t−W:t−1]，相等续持。旧席退池无条件退出，仍在池但通道价格缺失则保留并记不可判定。触发退出的旧席当格排除，下一会话可依同一入场规则重入。入场须有 61 个完整正价；两臂空仓均每日找一次，已占席且未退出即返回 prior，其他标的上涨、旧席 M(60) 转负均不触发重排。无合格者保持现金。直接对照同样每日监测，唯一差异是关闭破位事件，只在退池后让出旧席。把对照改为 20 日会同时改变空席首次入场和退池响应时间。 U16 为 TS89-01、TS90-05 通道持有家族重开，TS91-04 区间止损为近亲。R89 已用日频通道，R90 已用 40 日前低；这里改变空席领涨入场法并以同日历的被动续持隔离退出增量。记录破位、退池、缺价、再入、实际卖成时点、持期及异选段旧席/新席毛利。若触发后旧席反弹抵消所避跌幅和交易成本、净差未越 C3，或完全依赖单次崩盘，分别否定净增量或可重复性。收盘已发生的跌幅与隔夜跳空计入实账。[R89 公式](../../../trend-r89-proposal-draft-20261208/proposal-v2.md) · [R90 通道实现](../../../../src/quant_research_signals/dynamic_etf_continuation.py)

## 实际机制与账表

两臂在 242 个形成格中异选 182 格。异选区间候选、对照净损益分别为 -10877.57、64699.00 元。全期候选相对毛利差 -74048.50 元，节省的佣金和滑点 -1528.07 元，实际净利差 -75576.57 元。候选年双边换手 7.004 倍，对照 0.996 倍。

旧席检查计数 {'hold': 236, 'break': 4, 'left_pool': 1}。按历史目标集合重入 0 次，实账卖成 3 笔。

同期实盘、被动账户、压力情景及连续全段体检见[总报告](../../README.md)。
