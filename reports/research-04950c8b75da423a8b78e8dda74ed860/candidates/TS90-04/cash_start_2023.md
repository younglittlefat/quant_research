# TS90-04 · cash_start_2023

Service run `7f65bcf4eca84203bfa1202979a55df1`, archive `502589b4abc6bc294b74426295a9d5a32ae35019d626d090a1489e375bd3cc2a`.

**公式**　每 40 会话，在 M(120)>0 的 ETF 中，按历史负日之后 h 会话的累计反应相对于负日冲击的比值 Q 降序取两席。

Net return -9.0959%. Instrument PnL in CNY {'159612.SZ': 789.1169917750065, '159632.SZ': -893.4129930249946, '159890.SZ': 8476.135861550003, '159980.SZ': -876.0658488749837, '159981.SZ': -235.9149452999951, '159985.SZ': -8766.190515524988, '515220.SH': 348.2638483499949, '515450.SH': -2170.160615699988, '516010.SH': -5759.104959824997, '518680.SH': -8.579812500000003}.

Maximum drawdown -18.9147%. Calendar-year PnL in CNY {2023: -9095.912989074943}.

Mean exposure 99.1852%, filled orders 21, fees 292.92 CNY, slippage 2400.69 CNY.

Direct control TS90-04-control net return 2.7950%. Double-cost return -11.4354%. Delayed return -6.5337%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 固定 120 个已走完反应窗的起点 s=t−h−119,…,t−h；y(s)=ln[P(s+h)/P(s)]。给定集合 A，Q(A)=Σ_A y(s)/Σ_A |r(s)|。候选 A 为上述起点中 r(s)<0 者；对照 A 为全部起点。均要求至少 10 个负日起点、两个分母为正，按本臂 Q 排名，无额外 Q 正值门槛。h=5，C1 为 4、6。每次从该截面重排。唯一开关为计算同一响应比时是否以负日为条件。重叠响应只是分数的组成，不能把它们当成独立试验。R77-04 按宽基下跌日选逆市行业，R89-05 要求当下回撤再启动；这里测自身以往受压后的恢复能力，无当日回调入场要求。若普通净差落在噪声内、两压力任一倒挂，历史承接力的可交易预测解释失败。
