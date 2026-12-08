# TS90-02 · cash_start_2023

Service run `7f65bcf4eca84203bfa1202979a55df1`, archive `502589b4abc6bc294b74426295a9d5a32ae35019d626d090a1489e375bd3cc2a`.

**公式**　每 20 会话，沿 TS89-03 的量价分数 S 入场三席；续留仅要求最近 h 会话按成交额加权的上涨日与下跌日净余额 F>0，先按 F 续留，再以 S 补空。

Net return 6.7129%. Instrument PnL in CNY {'159841.SZ': -3370.3503335250034, '159985.SZ': 3145.9298157500043, '159998.SZ': 5539.648306500005, '513200.SH': -4278.019059999996, '513360.SH': 3553.6474783999993, '513530.SH': 3303.7173435000027, '560980.SH': -1181.6672249999926}.

Maximum drawdown -10.5731%. Calendar-year PnL in CNY {2023: 6712.90632562502}.

Mean exposure 99.5488%, filled orders 17, fees 147.56 CNY, slippage 1008.13 CNY.

Direct control TS90-02-control net return -2.9324%. Double-cost return 5.7359%. Delayed return 5.2471%.

Continuous-account diagnostics C1=observed, C2=observed, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. u(s)=min(3,V(s)/median[V(s−20)…V(s−1)])，S=Σu(s)r(s)/Σu(s)，两和均取最近 20 会话。入场需 M(20)>0 且 S>0。F=ΣV(s)sign(r(s))/ΣV(s)，最近 h=60 会话，平日贡献零，各分母须正。C1 取 h=54、66。F≤0 的旧席失去优先权，可以凭同一入场规则重新赢得席位；F 衡量成交额所伴随的价格方向，不能识别投资者身份。对照全程只按 S 入场与换仓，仍计算同一完整 F 窗口。TS77-03 的扩量入场、TS89-03 的短期量价裸排均未检验“入选后直至分布转负才让位”的主张。若旧席价损超过成本节省或 50 bps 下净差倒挂，则拒绝这项持有解释。
