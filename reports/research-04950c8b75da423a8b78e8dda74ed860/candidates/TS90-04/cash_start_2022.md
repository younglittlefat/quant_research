# TS90-04 · cash_start_2022

Service run `908b009920334eb9af4c7678f21dee3b`, archive `3ec398850fc1c66efc139b109df31436e32182aa19d6f1274c03e9cd80a57f7a`.

**公式**　每 40 会话，在 M(120)>0 的 ETF 中，按历史负日之后 h 会话的累计反应相对于负日冲击的比值 Q 降序取两席。

Net return -21.1394%. Instrument PnL in CNY {'159867.SZ': -3353.7988608249934, '159930.SZ': 478.43874885000787, '159980.SZ': -5821.2029144499975, '159985.SZ': 5985.748742149997, '510410.SH': -3162.131647849994, '511180.SH': -3031.383832399994, '512810.SH': -9769.31329744999, '513360.SH': -257.98631917499745, '516510.SH': 74.17173330000351, '518800.SH': -2281.8945528750014}.

Maximum drawdown -26.7864%. Calendar-year PnL in CNY {2022: -21139.35220072496}.

Mean exposure 99.3808%, filled orders 22, fees 253.16 CNY, slippage 2031.19 CNY.

Direct control TS90-04-control net return -13.9657%. Double-cost return -23.1038%. Delayed return -16.1012%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 固定 120 个已走完反应窗的起点 s=t−h−119,…,t−h；y(s)=ln[P(s+h)/P(s)]。给定集合 A，Q(A)=Σ_A y(s)/Σ_A |r(s)|。候选 A 为上述起点中 r(s)<0 者；对照 A 为全部起点。均要求至少 10 个负日起点、两个分母为正，按本臂 Q 排名，无额外 Q 正值门槛。h=5，C1 为 4、6。每次从该截面重排。唯一开关为计算同一响应比时是否以负日为条件。重叠响应只是分数的组成，不能把它们当成独立试验。R77-04 按宽基下跌日选逆市行业，R89-05 要求当下回撤再启动；这里测自身以往受压后的恢复能力，无当日回调入场要求。若普通净差落在噪声内、两压力任一倒挂，历史承接力的可交易预测解释失败。
