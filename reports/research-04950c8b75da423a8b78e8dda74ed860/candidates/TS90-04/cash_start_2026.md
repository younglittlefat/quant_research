# TS90-04 · cash_start_2026

Service run `b6cedae123484b3d8c4eef782a2e44dc`, archive `ae2958e3cd5c6c1e3a33b3c9dd2078b977ba50911536e4a4ad1c13e8df98d530`.

**公式**　每 40 会话，在 M(120)>0 的 ETF 中，按历史负日之后 h 会话的累计反应相对于负日冲击的比值 Q 降序取两席。

Net return -5.1785%. Instrument PnL in CNY {'159502.SZ': -574.050225, '159509.SZ': 0.0, '159511.SZ': 411.53089950000503, '159612.SZ': -2055.449597599997, '159906.SZ': -11317.090184399996, '513290.SH': 2117.283574700025, '513400.SH': -226.67389359999447, '518850.SH': -5181.679135849997, '560780.SH': 26701.403271375006, '562590.SH': -12941.418767199993, '563150.SH': -2112.4049894499976}.

Maximum drawdown -35.8062%. Calendar-year PnL in CNY {2026: -5178.549047524935}.

Mean exposure 89.8281%, filled orders 20, fees 294.92 CNY, slippage 2457.03 CNY.

Direct control TS90-04-control net return -6.5361%. Double-cost return -7.5101%. Delayed return -4.7279%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 固定 120 个已走完反应窗的起点 s=t−h−119,…,t−h；y(s)=ln[P(s+h)/P(s)]。给定集合 A，Q(A)=Σ_A y(s)/Σ_A |r(s)|。候选 A 为上述起点中 r(s)<0 者；对照 A 为全部起点。均要求至少 10 个负日起点、两个分母为正，按本臂 Q 排名，无额外 Q 正值门槛。h=5，C1 为 4、6。每次从该截面重排。唯一开关为计算同一响应比时是否以负日为条件。重叠响应只是分数的组成，不能把它们当成独立试验。R77-04 按宽基下跌日选逆市行业，R89-05 要求当下回撤再启动；这里测自身以往受压后的恢复能力，无当日回调入场要求。若普通净差落在噪声内、两压力任一倒挂，历史承接力的可交易预测解释失败。
