# TS93-01 · cash_start_2021

Service run `da7c59d490f84d1ab0b182aa92d84171`, archive `9cfb3738402cf0d1278161ac5acba4b618a468808ec965030e4f92d9e6caabb0`.

**公式**　每个会话先查旧席；仍在 E(t) 且未跌破此前 W 个收盘最低价则续持；空席或退出时，在 E(t) 中按正 M(60) 降序选一席。

Net return -37.3855%. Instrument PnL in CNY {'159839.SZ': -7895.8455821000025, '159843.SZ': -437.4422879999977, '159863.SZ': -8077.407657025002, '515210.SH': 1301.674847199999, '515220.SH': -11173.636219199981, '515700.SH': -11102.797447699995}.

Maximum drawdown -39.9951%. Calendar-year PnL in CNY {2021: -37385.45434682498}.

Mean exposure 99.2453%, filled orders 13, fees 306.36 CNY, slippage 2552.39 CNY.

Direct control TS93-01-control net return 34.3837%. Double-cost return -39.4320%. Delayed return -34.1460%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 严格破位需要含 t 共 W+1 个完整正价且 P(t)<min P[t−W:t−1]，相等续持。旧席退池无条件退出，仍在池但通道价格缺失则保留并记不可判定。触发退出的旧席当格排除，下一会话可依同一入场规则重入。入场须有 61 个完整正价；两臂空仓均每日找一次，已占席且未退出即返回 prior，其他标的上涨、旧席 M(60) 转负均不触发重排。无合格者保持现金。直接对照同样每日监测，唯一差异是关闭破位事件，只在退池后让出旧席。把对照改为 20 日会同时改变空席首次入场和退池响应时间。 U16 为 TS89-01、TS90-05 通道持有家族重开，TS91-04 区间止损为近亲。R89 已用日频通道，R90 已用 40 日前低；这里改变空席领涨入场法并以同日历的被动续持隔离退出增量。记录破位、退池、缺价、再入、实际卖成时点、持期及异选段旧席/新席毛利。若触发后旧席反弹抵消所避跌幅和交易成本、净差未越 C3，或完全依赖单次崩盘，分别否定净增量或可重复性。收盘已发生的跌幅与隔夜跳空计入实账。[R89 公式](../../../trend-r89-proposal-draft-20261208/proposal-v2.md) · [R90 通道实现](../../../../src/quant_research_signals/dynamic_etf_continuation.py)

## 实际机制与账表

两臂在 242 个形成格中异选 145 格。异选区间候选、对照净损益分别为 -27143.98、41895.00 元。全期候选相对毛利差 -69189.30 元，节省的佣金和滑点 -2579.86 元，实际净利差 -71769.16 元。候选年双边换手 12.991 倍，对照 1.010 倍。

旧席检查计数 {'hold': 235, 'break': 6}。按历史目标集合重入 1 次，实账卖成 6 笔。

同期实盘、被动账户、压力情景及连续全段体检见[总报告](../../README.md)。
