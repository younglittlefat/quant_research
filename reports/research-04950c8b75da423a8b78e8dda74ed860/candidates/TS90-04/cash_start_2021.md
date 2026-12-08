# TS90-04 · cash_start_2021

Service run `91b0fc6d2116465b9af1d6a2fa563461`, archive `06bd02425472fb5dd18b3e12e35eac3ceed17bf066c965806b6ba5c2aa79606e`.

**公式**　每 40 会话，在 M(120)>0 的 ETF 中，按历史负日之后 h 会话的累计反应相对于负日冲击的比值 Q 降序取两席。

Net return 2.3760%. Instrument PnL in CNY {'159806.SZ': -9999.984109499992, '159982.SZ': 4305.278964000006, '159985.SZ': -1251.748133124997, '511180.SH': 256.0773307500009, '512100.SH': -2378.030169374999, '512810.SH': 2983.741858125003, '513500.SH': 3881.2039379000043, '515030.SH': 3805.1582492000125, '515210.SH': 4298.344451000004, '516070.SH': -4353.443577524996, '516960.SH': 829.4180186250093}.

Maximum drawdown -16.4483%. Calendar-year PnL in CNY {2021: 2376.016820075056}.

Mean exposure 99.5346%, filled orders 23, fees 310.39 CNY, slippage 2475.59 CNY.

Direct control TS90-04-control net return -13.0987%. Double-cost return -0.1744%. Delayed return 0.6765%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 固定 120 个已走完反应窗的起点 s=t−h−119,…,t−h；y(s)=ln[P(s+h)/P(s)]。给定集合 A，Q(A)=Σ_A y(s)/Σ_A |r(s)|。候选 A 为上述起点中 r(s)<0 者；对照 A 为全部起点。均要求至少 10 个负日起点、两个分母为正，按本臂 Q 排名，无额外 Q 正值门槛。h=5，C1 为 4、6。每次从该截面重排。唯一开关为计算同一响应比时是否以负日为条件。重叠响应只是分数的组成，不能把它们当成独立试验。R77-04 按宽基下跌日选逆市行业，R89-05 要求当下回撤再启动；这里测自身以往受压后的恢复能力，无当日回调入场要求。若普通净差落在噪声内、两压力任一倒挂，历史承接力的可交易预测解释失败。
