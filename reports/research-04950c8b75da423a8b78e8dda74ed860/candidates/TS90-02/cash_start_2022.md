# TS90-02 · cash_start_2022

Service run `908b009920334eb9af4c7678f21dee3b`, archive `3ec398850fc1c66efc139b109df31436e32182aa19d6f1274c03e9cd80a57f7a`.

**公式**　每 20 会话，沿 TS89-03 的量价分数 S 入场三席；续留仅要求最近 h 会话按成交额加权的上涨日与下跌日净余额 F>0，先按 F 续留，再以 S 补空。

Net return -24.9214%. Instrument PnL in CNY {'159766.SZ': -2151.091037725002, '159767.SZ': -2023.830206999998, '159867.SZ': -3550.1726600000025, '159941.SZ': -1715.0711812499928, '159980.SZ': -8503.363145249996, '159985.SZ': 2652.041543999996, '510630.SH': 1612.060179350004, '512660.SH': -3211.466411249997, '512880.SH': -2875.4722624250007, '512980.SH': -8147.029016099996, '513030.SH': -2042.8920706249937, '513360.SH': 5034.890345000003}.

Maximum drawdown -36.7536%. Calendar-year PnL in CNY {2022: -24921.395923274973}.

Mean exposure 99.4579%, filled orders 33, fees 233.40 CNY, slippage 1574.50 CNY.

Direct control TS90-02-control net return -24.9294%. Double-cost return -26.3608%. Delayed return -21.2523%.

Continuous-account diagnostics C1=observed, C2=observed, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. u(s)=min(3,V(s)/median[V(s−20)…V(s−1)])，S=Σu(s)r(s)/Σu(s)，两和均取最近 20 会话。入场需 M(20)>0 且 S>0。F=ΣV(s)sign(r(s))/ΣV(s)，最近 h=60 会话，平日贡献零，各分母须正。C1 取 h=54、66。F≤0 的旧席失去优先权，可以凭同一入场规则重新赢得席位；F 衡量成交额所伴随的价格方向，不能识别投资者身份。对照全程只按 S 入场与换仓，仍计算同一完整 F 窗口。TS77-03 的扩量入场、TS89-03 的短期量价裸排均未检验“入选后直至分布转负才让位”的主张。若旧席价损超过成本节省或 50 bps 下净差倒挂，则拒绝这项持有解释。
