# TS90-04 · cash_start_2024

Service run `f5d6c0b95f164029bb77879667597648`, archive `32c5d3b28d7f70408d9520bf75fd66c991af4c6b33eef5107f7a76587f25d636`.

**公式**　每 40 会话，在 M(120)>0 的 ETF 中，按历史负日之后 h 会话的累计反应相对于负日冲击的比值 Q 降序取两席。

Net return 5.1075%. Instrument PnL in CNY {'159516.SZ': -1331.3841309999966, '159519.SZ': 2878.677569249999, '159529.SZ': 0.0, '159719.SZ': -3517.4241899999897, '159930.SZ': 604.8329421750045, '513050.SH': 9328.685500925007, '513880.SH': -6301.210871024996, '515220.SH': 3740.2957178000115, '515300.SH': -1902.1490543999948, '517180.SH': 3201.857256150016, '518680.SH': 1566.8708683250065, '518800.SH': -1122.1761340999874, '588260.SH': -2039.370079799996}.

Maximum drawdown -15.2981%. Calendar-year PnL in CNY {2024: 5107.505394300086}.

Mean exposure 99.3138%, filled orders 24, fees 360.12 CNY, slippage 2965.78 CNY.

Direct control TS90-04-control net return 14.5425%. Double-cost return 2.1217%. Delayed return 5.8352%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 固定 120 个已走完反应窗的起点 s=t−h−119,…,t−h；y(s)=ln[P(s+h)/P(s)]。给定集合 A，Q(A)=Σ_A y(s)/Σ_A |r(s)|。候选 A 为上述起点中 r(s)<0 者；对照 A 为全部起点。均要求至少 10 个负日起点、两个分母为正，按本臂 Q 排名，无额外 Q 正值门槛。h=5，C1 为 4、6。每次从该截面重排。唯一开关为计算同一响应比时是否以负日为条件。重叠响应只是分数的组成，不能把它们当成独立试验。R77-04 按宽基下跌日选逆市行业，R89-05 要求当下回撤再启动；这里测自身以往受压后的恢复能力，无当日回调入场要求。若普通净差落在噪声内、两压力任一倒挂，历史承接力的可交易预测解释失败。
