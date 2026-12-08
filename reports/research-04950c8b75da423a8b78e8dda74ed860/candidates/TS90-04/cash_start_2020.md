# TS90-04 · cash_start_2020

Service run `9cdf292f54cd40279ebae6dd7614c81a`, archive `bf6b1eda0d8d2260603374b062b812a37744a28b25d2abb55658d16ac771921b`.

**公式**　每 40 会话，在 M(120)>0 的 ETF 中，按历史负日之后 h 会话的累计反应相对于负日冲击的比值 Q 降序取两席。

Net return 58.6338%. Instrument PnL in CNY {'159806.SZ': 18515.532039000005, '159949.SZ': 11094.316107525012, '159996.SZ': 21.4596563999973, '510630.SH': -4338.0665737499985, '512170.SH': 6548.032142224999, '512290.SH': 7844.612470450001, '512670.SH': 6283.966694399995, '512760.SH': 14552.12866905002, '513050.SH': 588.2483267500106, '513100.SH': 1733.7730347000006, '513500.SH': -4210.209038000001}.

Maximum drawdown -31.2224%. Calendar-year PnL in CNY {2020: 58633.793528750044}.

Mean exposure 98.9504%, filled orders 23, fees 398.51 CNY, slippage 3295.50 CNY.

Direct control TS90-04-control net return 90.8698%. Double-cost return 54.3758%. Delayed return 49.9884%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 固定 120 个已走完反应窗的起点 s=t−h−119,…,t−h；y(s)=ln[P(s+h)/P(s)]。给定集合 A，Q(A)=Σ_A y(s)/Σ_A |r(s)|。候选 A 为上述起点中 r(s)<0 者；对照 A 为全部起点。均要求至少 10 个负日起点、两个分母为正，按本臂 Q 排名，无额外 Q 正值门槛。h=5，C1 为 4、6。每次从该截面重排。唯一开关为计算同一响应比时是否以负日为条件。重叠响应只是分数的组成，不能把它们当成独立试验。R77-04 按宽基下跌日选逆市行业，R89-05 要求当下回撤再启动；这里测自身以往受压后的恢复能力，无当日回调入场要求。若普通净差落在噪声内、两压力任一倒挂，历史承接力的可交易预测解释失败。
