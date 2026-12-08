# TS90-02 · cash_start_2021

Service run `91b0fc6d2116465b9af1d6a2fa563461`, archive `06bd02425472fb5dd18b3e12e35eac3ceed17bf066c965806b6ba5c2aa79606e`.

**公式**　每 20 会话，沿 TS89-03 的量价分数 S 入场三席；续留仅要求最近 h 会话按成交额加权的上涨日与下跌日净余额 F>0，先按 F 续留，再以 S 补空。

Net return 14.1762%. Instrument PnL in CNY {'159801.SZ': 5622.51956810001, '159808.SZ': 762.2675928000067, '159824.SZ': 9136.659232800002, '159855.SZ': 2367.0913347750084, '510630.SH': 2380.0847031999974, '512560.SH': -8882.504262599998, '512690.SH': 6149.880665250001, '515210.SH': 5256.98318187501, '515700.SH': -4993.906583749994, '561800.SH': -3622.832399899993}.

Maximum drawdown -23.2523%. Calendar-year PnL in CNY {2021: 14176.24303255005}.

Mean exposure 99.2927%, filled orders 27, fees 219.99 CNY, slippage 1466.77 CNY.

Direct control TS90-02-control net return 13.1814%. Double-cost return 12.5141%. Delayed return 12.5462%.

Continuous-account diagnostics C1=observed, C2=observed, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. u(s)=min(3,V(s)/median[V(s−20)…V(s−1)])，S=Σu(s)r(s)/Σu(s)，两和均取最近 20 会话。入场需 M(20)>0 且 S>0。F=ΣV(s)sign(r(s))/ΣV(s)，最近 h=60 会话，平日贡献零，各分母须正。C1 取 h=54、66。F≤0 的旧席失去优先权，可以凭同一入场规则重新赢得席位；F 衡量成交额所伴随的价格方向，不能识别投资者身份。对照全程只按 S 入场与换仓，仍计算同一完整 F 窗口。TS77-03 的扩量入场、TS89-03 的短期量价裸排均未检验“入选后直至分布转负才让位”的主张。若旧席价损超过成本节省或 50 bps 下净差倒挂，则拒绝这项持有解释。
