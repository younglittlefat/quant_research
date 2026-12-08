# TS93-01 · cash_start_2022

Service run `5d9c238c2ec24f0da1f0c598b607b845`, archive `6724df1c2b0c2ea7bdb4639dac9d60b8da5c0a3f82a95919e049ff8c76012f26`.

**公式**　每个会话先查旧席；仍在 E(t) 且未跌破此前 W 个收盘最低价则续持；空席或退出时，在 E(t) 中按正 M(60) 降序选一席。

Net return -14.9630%. Instrument PnL in CNY {'159855.SZ': -19683.524145599986, '159985.SZ': 22672.7235171, '513360.SH': -6829.7893140749875, '516110.SH': -7022.643332775, '561910.SH': -4099.804323999993}.

Maximum drawdown -30.4844%. Calendar-year PnL in CNY {2022: -14963.037599349966}.

Mean exposure 99.5184%, filled orders 11, fees 278.66 CNY, slippage 2321.58 CNY.

Direct control TS93-01-control net return -6.6951%. Double-cost return -17.3282%. Delayed return -23.3380%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 严格破位需要含 t 共 W+1 个完整正价且 P(t)<min P[t−W:t−1]，相等续持。旧席退池无条件退出，仍在池但通道价格缺失则保留并记不可判定。触发退出的旧席当格排除，下一会话可依同一入场规则重入。入场须有 61 个完整正价；两臂空仓均每日找一次，已占席且未退出即返回 prior，其他标的上涨、旧席 M(60) 转负均不触发重排。无合格者保持现金。直接对照同样每日监测，唯一差异是关闭破位事件，只在退池后让出旧席。把对照改为 20 日会同时改变空席首次入场和退池响应时间。 U16 为 TS89-01、TS90-05 通道持有家族重开，TS91-04 区间止损为近亲。R89 已用日频通道，R90 已用 40 日前低；这里改变空席领涨入场法并以同日历的被动续持隔离退出增量。记录破位、退池、缺价、再入、实际卖成时点、持期及异选段旧席/新席毛利。若触发后旧席反弹抵消所避跌幅和交易成本、净差未越 C3，或完全依赖单次崩盘，分别否定净增量或可重复性。收盘已发生的跌幅与隔夜跳空计入实账。[R89 公式](../../../trend-r89-proposal-draft-20261208/proposal-v2.md) · [R90 通道实现](../../../../src/quant_research_signals/dynamic_etf_continuation.py)

## 实际机制与账表

两臂在 241 个形成格中异选 87 格。异选区间候选、对照净损益分别为 2459.23、4244.40 元。全期候选相对毛利差 -6347.20 元，节省的佣金和滑点 -1920.73 元，实际净利差 -8267.93 元。候选年双边换手 11.058 倍，对照 2.999 倍。

旧席检查计数 {'hold': 235, 'break': 5}。按历史目标集合重入 1 次，实账卖成 5 笔。

同期实盘、被动账户、压力情景及连续全段体检见[总报告](../../README.md)。
