# TS93-01 · cash_start_2023

Service run `2bdc2ff1668341349ab5ea1628dc65c2`, archive `ecd1dd6a14e8e8568cf950740e9043bae17805935cdd7d24e7f3079a8f92ae10`.

**公式**　每个会话先查旧席；仍在 E(t) 且未跌破此前 W 个收盘最低价则续持；空席或退出时，在 E(t) 中按正 M(60) 降序选一席。

Net return -18.0463%. Instrument PnL in CNY {'159509.SZ': 1049.8883736250036, '159890.SZ': 2616.8519370000176, '159985.SZ': -2852.69363399998, '512690.SH': -7211.133424250007, '513200.SH': -4884.05141349999, '513300.SH': -6765.150391649993}.

Maximum drawdown -31.3809%. Calendar-year PnL in CNY {2023: -18046.28855277495}.

Mean exposure 99.3174%, filled orders 11, fees 291.96 CNY, slippage 2432.43 CNY.

Direct control TS93-01-control net return -23.6080%. Double-cost return -20.2922%. Delayed return -22.3143%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 严格破位需要含 t 共 W+1 个完整正价且 P(t)<min P[t−W:t−1]，相等续持。旧席退池无条件退出，仍在池但通道价格缺失则保留并记不可判定。触发退出的旧席当格排除，下一会话可依同一入场规则重入。入场须有 61 个完整正价；两臂空仓均每日找一次，已占席且未退出即返回 prior，其他标的上涨、旧席 M(60) 转负均不触发重排。无合格者保持现金。直接对照同样每日监测，唯一差异是关闭破位事件，只在退池后让出旧席。把对照改为 20 日会同时改变空席首次入场和退池响应时间。 U16 为 TS89-01、TS90-05 通道持有家族重开，TS91-04 区间止损为近亲。R89 已用日频通道，R90 已用 40 日前低；这里改变空席领涨入场法并以同日历的被动续持隔离退出增量。记录破位、退池、缺价、再入、实际卖成时点、持期及异选段旧席/新席毛利。若触发后旧席反弹抵消所避跌幅和交易成本、净差未越 C3，或完全依赖单次崩盘，分别否定净增量或可重复性。收盘已发生的跌幅与隔夜跳空计入实账。[R89 公式](../../../trend-r89-proposal-draft-20261208/proposal-v2.md) · [R90 通道实现](../../../../src/quant_research_signals/dynamic_etf_continuation.py)

## 实际机制与账表

两臂在 241 个形成格中异选 207 格。异选区间候选、对照净损益分别为 -12850.72、-18412.40 元。全期候选相对毛利差 8006.90 元，节省的佣金和滑点 -2445.22 元，实际净利差 5561.68 元。候选年双边换手 11.097 倍，对照 1.014 倍。

旧席检查计数 {'hold': 235, 'break': 5}。按历史目标集合重入 0 次，实账卖成 5 笔。

同期实盘、被动账户、压力情景及连续全段体检见[总报告](../../README.md)。
