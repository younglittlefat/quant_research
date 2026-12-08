# TS93-04 · cash_start_2022

Service run `5d9c238c2ec24f0da1f0c598b607b845`, archive `6724df1c2b0c2ea7bdb4639dac9d60b8da5c0a3f82a95919e049ff8c76012f26`.

**公式**　每 20 会话，在 M(W)>0 的完整截面，按过去 W 个日对数涨跌中累计上涨占绝对涨跌总量的比重降序取一席。

Net return -31.1759%. Instrument PnL in CNY {'159855.SZ': -19080.417131999984, '159863.SZ': -4062.87691582498, '159930.SZ': -7350.142165624991, '159937.SZ': -259.7398334999855, '159980.SZ': -7333.357362024989, '159985.SZ': 15305.104530275014, '513360.SH': -9954.754165124992, '516110.SH': 1910.505768500012, '518800.SH': -350.2379737499941}.

Maximum drawdown -35.0598%. Calendar-year PnL in CNY {2022: -31175.915249074893}.

Mean exposure 99.0577%, filled orders 23, fees 552.69 CNY, slippage 4605.13 CNY.

Direct control TS93-04-control net return -31.1994%. Double-cost return -35.1019%. Delayed return -27.1007%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. G=Σmax(r,0)，L=Σmax(−r,0)，分数 G/(G+L)。同窗对照按 M(W)；两臂均要求 G+L>0。有涨无跌时分数恰为 1，同分照常处理。此式与 G/L 单调等价，免去任选 ε 或给无负日资产无穷分。也满足 2×分数−1=Σr/Σ|r|，因此 U16 登记为既有有符号路径效率家族变体。它度量收益方向的一致程度，不能用来证明收益分布三阶偏度。旧实现用 63 日截面中位数或市场单元过滤；本项以 ETF 自身得分直接选一席。核满分并列、与裸涨幅的席位重合、少数大涨日贡献及双成本净差。若低噪路径只能降低振幅却无 C3 净增量，则复利改善假设失败。[旧路径效率](../../../../src/quant_research_signals/trend.py) · [市场单元过滤](../../../../src/quant_research_signals/trend_offensive_protection.py)

## 实际机制与账表

两臂在 13 个形成格中异选 6 格。异选区间候选、对照净损益分别为 -15976.07、-17927.71 元。全期候选相对毛利差 1261.50 元，节省的佣金和滑点 -1237.97 元，实际净利差 23.53 元。候选年双边换手 23.187 倍，对照 17.127 倍。

与涨幅对照同席或共同持币 7 格。满分资产超过一只的形成格有 0 个。前三大上涨日占全部正日净损益 10.23%。

同期实盘、被动账户、压力情景及连续全段体检见[总报告](../../README.md)。
