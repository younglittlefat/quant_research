# TS90-02 · cash_start_2026

Service run `b6cedae123484b3d8c4eef782a2e44dc`, archive `ae2958e3cd5c6c1e3a33b3c9dd2078b977ba50911536e4a4ad1c13e8df98d530`.

**公式**　每 20 会话，沿 TS89-03 的量价分数 S 入场三席；续留仅要求最近 h 会话按成交额加权的上涨日与下跌日净余额 F>0，先按 F 续留，再以 S 补空。

Net return 0.8661%. Instrument PnL in CNY {'159518.SZ': 92.30166100000406, '159805.SZ': 1126.937947450002, '159981.SZ': 58.54109572500738, '513310.SH': 11207.725812475, '520850.SH': -234.67445294999743, '563230.SH': -9700.989818949996, '588100.SH': -1683.7567096999903}.

Maximum drawdown -37.2653%. Calendar-year PnL in CNY {2026: 866.0855350500246}.

Mean exposure 99.4749%, filled orders 14, fees 118.64 CNY, slippage 911.47 CNY.

Direct control TS90-02-control net return 8.8337%. Double-cost return -0.0926%. Delayed return -9.5682%.

Continuous-account diagnostics C1=observed, C2=observed, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. u(s)=min(3,V(s)/median[V(s−20)…V(s−1)])，S=Σu(s)r(s)/Σu(s)，两和均取最近 20 会话。入场需 M(20)>0 且 S>0。F=ΣV(s)sign(r(s))/ΣV(s)，最近 h=60 会话，平日贡献零，各分母须正。C1 取 h=54、66。F≤0 的旧席失去优先权，可以凭同一入场规则重新赢得席位；F 衡量成交额所伴随的价格方向，不能识别投资者身份。对照全程只按 S 入场与换仓，仍计算同一完整 F 窗口。TS77-03 的扩量入场、TS89-03 的短期量价裸排均未检验“入选后直至分布转负才让位”的主张。若旧席价损超过成本节省或 50 bps 下净差倒挂，则拒绝这项持有解释。
