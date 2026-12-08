# TS90-04 · cash_start_2025

Service run `d63f941efcf648d49e41c02c1a7d05c5`, archive `c2880ff8104317844166d8ede261b459a12bfe9134b54517efe7ae79bfaa0708`.

**公式**　每 40 会话，在 M(120)>0 的 ETF 中，按历史负日之后 h 会话的累计反应相对于负日冲击的比值 Q 降序取两席。

Net return 6.0779%. Instrument PnL in CNY {'159502.SZ': -186.292401750002, '159509.SZ': 0.0, '159529.SZ': 0.0, '159713.SZ': -11.42043209999565, '159887.SZ': -3306.847068000001, '159934.SZ': -1287.6040787749985, '513290.SH': -43.37132999999858, '513310.SH': 0.0, '513630.SH': 9448.905595474997, '513980.SH': -5443.405065349998, '516110.SH': -2176.3386875999913, '588260.SH': 9084.223482425012}.

Maximum drawdown -19.0606%. Calendar-year PnL in CNY {2025: 6077.850014325026}.

Mean exposure 75.0871%, filled orders 18, fees 259.88 CNY, slippage 2095.97 CNY.

Direct control TS90-04-control net return 1.6509%. Double-cost return 4.0166%. Delayed return 11.2655%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 固定 120 个已走完反应窗的起点 s=t−h−119,…,t−h；y(s)=ln[P(s+h)/P(s)]。给定集合 A，Q(A)=Σ_A y(s)/Σ_A |r(s)|。候选 A 为上述起点中 r(s)<0 者；对照 A 为全部起点。均要求至少 10 个负日起点、两个分母为正，按本臂 Q 排名，无额外 Q 正值门槛。h=5，C1 为 4、6。每次从该截面重排。唯一开关为计算同一响应比时是否以负日为条件。重叠响应只是分数的组成，不能把它们当成独立试验。R77-04 按宽基下跌日选逆市行业，R89-05 要求当下回撤再启动；这里测自身以往受压后的恢复能力，无当日回调入场要求。若普通净差落在噪声内、两压力任一倒挂，历史承接力的可交易预测解释失败。
