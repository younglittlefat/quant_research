# TS93-04 · cash_start_2026

Service run `06c1170fc6144fc29278e6dafda5ec09`, archive `92569f72b14eb9068b7c1791596a95de2fa40a76afa32e9d60a58af07752bf6b`.

**公式**　每 20 会话，在 M(W)>0 的完整截面，按过去 W 个日对数涨跌中累计上涨占绝对涨跌总量的比重降序取一席。

Net return -32.7996%. Instrument PnL in CNY {'159206.SZ': -3778.435509799974, '159309.SZ': -3615.1944533250125, '159326.SZ': -12087.540975300008, '159981.SZ': 2751.377520500006, '159985.SZ': -2711.8337282749853, '513400.SH': -1684.2061081999923, '515050.SH': 6145.771991625021, '515450.SH': 1176.8394712749894, '561580.SH': 1310.6324214000101, '563230.SH': 7717.16206170003, '588710.SH': -28024.13404245}.

Maximum drawdown -53.2909%. Calendar-year PnL in CNY {2026: -32799.56135084992}.

Mean exposure 98.8114%, filled orders 21, fees 511.67 CNY, slippage 4263.29 CNY.

Direct control TS93-04-control net return -29.6285%. Double-cost return -36.2375%. Delayed return -43.1709%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. G=Σmax(r,0)，L=Σmax(−r,0)，分数 G/(G+L)。同窗对照按 M(W)；两臂均要求 G+L>0。有涨无跌时分数恰为 1，同分照常处理。此式与 G/L 单调等价，免去任选 ε 或给无负日资产无穷分。也满足 2×分数−1=Σr/Σ|r|，因此 U16 登记为既有有符号路径效率家族变体。它度量收益方向的一致程度，不能用来证明收益分布三阶偏度。旧实现用 63 日截面中位数或市场单元过滤；本项以 ETF 自身得分直接选一席。核满分并列、与裸涨幅的席位重合、少数大涨日贡献及双成本净差。若低噪路径只能降低振幅却无 C3 净增量，则复利改善假设失败。[旧路径效率](../../../../src/quant_research_signals/trend.py) · [市场单元过滤](../../../../src/quant_research_signals/trend_offensive_protection.py)

## 实际机制与账表

两臂在 12 个形成格中异选 10 格。异选区间候选、对照净损益分别为 -35827.72、-30236.01 元。全期候选相对毛利差 -2148.10 元，节省的佣金和滑点 -1022.94 元，实际净利差 -3171.04 元。候选年双边换手 22.607 倍，对照 16.114 倍。

与涨幅对照同席或共同持币 2 格。满分资产超过一只的形成格有 0 个。前三大上涨日占全部正日净损益 16.52%。

同期实盘、被动账户、压力情景及连续全段体检见[总报告](../../README.md)。
