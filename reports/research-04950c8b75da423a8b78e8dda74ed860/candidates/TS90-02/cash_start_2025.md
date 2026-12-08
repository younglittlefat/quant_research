# TS90-02 · cash_start_2025

Service run `d63f941efcf648d49e41c02c1a7d05c5`, archive `c2880ff8104317844166d8ede261b459a12bfe9134b54517efe7ae79bfaa0708`.

**公式**　每 20 会话，沿 TS89-03 的量价分数 S 入场三席；续留仅要求最近 h 会话按成交额加权的上涨日与下跌日净余额 F>0，先按 F 续留，再以 S 补空。

Net return 42.2575%. Instrument PnL in CNY {'159509.SZ': -6997.197359949992, '159660.SZ': 0.0, '159866.SZ': 6522.527702725007, '159994.SZ': 32554.022690175007, '513880.SH': -1373.6035042499961, '520500.SH': 11678.981708800004, '560850.SH': -2164.0724973999977, '562510.SH': 2036.865621375001}.

Maximum drawdown -25.4315%. Calendar-year PnL in CNY {2025: 42257.52436147503}.

Mean exposure 88.4619%, filled orders 16, fees 143.51 CNY, slippage 1049.97 CNY.

Direct control TS90-02-control net return 48.0216%. Double-cost return 41.0845%. Delayed return 39.7822%.

Continuous-account diagnostics C1=observed, C2=observed, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. u(s)=min(3,V(s)/median[V(s−20)…V(s−1)])，S=Σu(s)r(s)/Σu(s)，两和均取最近 20 会话。入场需 M(20)>0 且 S>0。F=ΣV(s)sign(r(s))/ΣV(s)，最近 h=60 会话，平日贡献零，各分母须正。C1 取 h=54、66。F≤0 的旧席失去优先权，可以凭同一入场规则重新赢得席位；F 衡量成交额所伴随的价格方向，不能识别投资者身份。对照全程只按 S 入场与换仓，仍计算同一完整 F 窗口。TS77-03 的扩量入场、TS89-03 的短期量价裸排均未检验“入选后直至分布转负才让位”的主张。若旧席价损超过成本节省或 50 bps 下净差倒挂，则拒绝这项持有解释。
