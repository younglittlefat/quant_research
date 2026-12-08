# TS90-02 · cash_start_2024

Service run `f5d6c0b95f164029bb77879667597648`, archive `32c5d3b28d7f70408d9520bf75fd66c991af4c6b33eef5107f7a76587f25d636`.

**公式**　每 20 会话，沿 TS89-03 的量价分数 S 入场三席；续留仅要求最近 h 会话按成交额加权的上涨日与下跌日净余额 F>0，先按 F 续留，再以 S 补空。

Net return -4.0039%. Instrument PnL in CNY {'159570.SZ': 3842.2825371000063, '159608.SZ': -4123.894483099998, '159707.SZ': -3640.3854836999917, '159857.SZ': -4061.855715399992, '159866.SZ': 587.1478236000034, '159994.SZ': -1614.0069574499971, '512880.SH': -1582.5485801999926, '513290.SH': 823.2523280500078, '517090.SH': 5766.092294599997}.

Maximum drawdown -13.2942%. Calendar-year PnL in CNY {2024: -4003.916236499957}.

Mean exposure 88.7521%, filled orders 22, fees 176.03 CNY, slippage 1205.79 CNY.

Direct control TS90-02-control net return -14.2225%. Double-cost return -5.1924%. Delayed return -2.5898%.

Continuous-account diagnostics C1=observed, C2=observed, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. u(s)=min(3,V(s)/median[V(s−20)…V(s−1)])，S=Σu(s)r(s)/Σu(s)，两和均取最近 20 会话。入场需 M(20)>0 且 S>0。F=ΣV(s)sign(r(s))/ΣV(s)，最近 h=60 会话，平日贡献零，各分母须正。C1 取 h=54、66。F≤0 的旧席失去优先权，可以凭同一入场规则重新赢得席位；F 衡量成交额所伴随的价格方向，不能识别投资者身份。对照全程只按 S 入场与换仓，仍计算同一完整 F 窗口。TS77-03 的扩量入场、TS89-03 的短期量价裸排均未检验“入选后直至分布转负才让位”的主张。若旧席价损超过成本节省或 50 bps 下净差倒挂，则拒绝这项持有解释。
