# TS90-02 · cash_start_2020

Service run `9cdf292f54cd40279ebae6dd7614c81a`, archive `bf6b1eda0d8d2260603374b062b812a37744a28b25d2abb55658d16ac771921b`.

**公式**　每 20 会话，沿 TS89-03 的量价分数 S 入场三席；续留仅要求最近 h 会话按成交额加权的上涨日与下跌日净余额 F>0，先按 F 续留，再以 S 补空。

Net return 45.7657%. Instrument PnL in CNY {'159985.SZ': 1222.9089141500021, '512000.SH': -3959.939478599995, '512400.SH': 5305.980784350005, '512480.SH': 9222.854996250011, '512690.SH': 27416.015492600003, '513030.SH': -1910.6716631999927, '513520.SH': -189.30239999999685, '515030.SH': 11060.06122979999, '515600.SH': -2402.164288649996}.

Maximum drawdown -24.7959%. Calendar-year PnL in CNY {2020: 45765.74358670003}.

Mean exposure 99.4298%, filled orders 21, fees 199.12 CNY, slippage 1527.23 CNY.

Direct control TS90-02-control net return -8.5707%. Double-cost return 43.7911%. Delayed return 44.7961%.

Continuous-account diagnostics C1=observed, C2=observed, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. u(s)=min(3,V(s)/median[V(s−20)…V(s−1)])，S=Σu(s)r(s)/Σu(s)，两和均取最近 20 会话。入场需 M(20)>0 且 S>0。F=ΣV(s)sign(r(s))/ΣV(s)，最近 h=60 会话，平日贡献零，各分母须正。C1 取 h=54、66。F≤0 的旧席失去优先权，可以凭同一入场规则重新赢得席位；F 衡量成交额所伴随的价格方向，不能识别投资者身份。对照全程只按 S 入场与换仓，仍计算同一完整 F 窗口。TS77-03 的扩量入场、TS89-03 的短期量价裸排均未检验“入选后直至分布转负才让位”的主张。若旧席价损超过成本节省或 50 bps 下净差倒挂，则拒绝这项持有解释。
