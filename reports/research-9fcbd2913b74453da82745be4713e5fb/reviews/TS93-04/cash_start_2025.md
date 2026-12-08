# TS93-04 · cash_start_2025

Service run `a4825d1daa854690b138b700dc5e5625`, archive `9d30bb9fb7c5bb51214d17ccc15b49dd713f01e06ac20bf832aa0102dc137338`.

**公式**　每 20 会话，在 M(W)>0 的完整截面，按过去 W 个日对数涨跌中累计上涨占绝对涨跌总量的比重降序取一席。

Net return 6.7668%. Instrument PnL in CNY {'159502.SZ': 797.1523644000174, '159796.SZ': 5424.349748649995, '159834.SZ': 6649.310530100009, '159994.SZ': 5436.771855375005, '511090.SH': -3681.2539545249947, '513020.SH': -17742.22053975001, '513830.SH': -116.51012099998366, '513880.SH': 0.0, '518680.SH': -1818.751252500002, '520550.SH': 1406.1355195500132, '563020.SH': 2529.1305391000083, '563230.SH': 7882.654132499994}.

Maximum drawdown -21.3843%. Calendar-year PnL in CNY {2025: 6766.768821900051}.

Mean exposure 89.2105%, filled orders 21, fees 557.61 CNY, slippage 4646.12 CNY.

Direct control TS93-04-control net return 15.0459%. Double-cost return 1.4061%. Delayed return -8.0405%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. G=Σmax(r,0)，L=Σmax(−r,0)，分数 G/(G+L)。同窗对照按 M(W)；两臂均要求 G+L>0。有涨无跌时分数恰为 1，同分照常处理。此式与 G/L 单调等价，免去任选 ε 或给无负日资产无穷分。也满足 2×分数−1=Σr/Σ|r|，因此 U16 登记为既有有符号路径效率家族变体。它度量收益方向的一致程度，不能用来证明收益分布三阶偏度。旧实现用 63 日截面中位数或市场单元过滤；本项以 ETF 自身得分直接选一席。核满分并列、与裸涨幅的席位重合、少数大涨日贡献及双成本净差。若低噪路径只能降低振幅却无 C3 净增量，则复利改善假设失败。[旧路径效率](../../../../src/quant_research_signals/trend.py) · [市场单元过滤](../../../../src/quant_research_signals/trend_offensive_protection.py)

## 实际机制与账表

两臂在 13 个形成格中异选 12 格。异选区间候选、对照净损益分别为 4208.79、12257.58 元。全期候选相对毛利差 -6537.40 元，节省的佣金和滑点 -1741.74 元，实际净利差 -8279.14 元。候选年双边换手 20.660 倍，对照 12.969 倍。

与涨幅对照同席或共同持币 1 格。满分资产超过一只的形成格有 0 个。前三大上涨日占全部正日净损益 17.40%。

同期实盘、被动账户、压力情景及连续全段体检见[总报告](../../README.md)。
