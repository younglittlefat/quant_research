# TS93-04 · cash_start_2024

Service run `19f348ffcf91484fb29c80d122b4b3b5`, archive `efc75d0e71dbb15dadddd02fbe739365e7073849993da3fb47c4d3c414f15a69`.

**公式**　每 20 会话，在 M(W)>0 的完整截面，按过去 W 个日对数涨跌中累计上涨占绝对涨跌总量的比重降序取一席。

Net return -3.9480%. Instrument PnL in CNY {'159519.SZ': -3214.691592000001, '159730.SZ': -2866.1661976499827, '159831.SZ': -878.9661404999829, '511090.SH': -1743.787587324979, '511130.SH': -1137.8740589999843, '512070.SH': 0.0, '513030.SH': 2459.8212668750266, '513090.SH': -921.4812452999872, '513650.SH': 4355.179305750034}.

Maximum drawdown -16.4016%. Calendar-year PnL in CNY {2024: -3947.9662491498584}.

Mean exposure 90.3081%, filled orders 17, fees 509.61 CNY, slippage 4246.25 CNY.

Direct control TS93-04-control net return -3.8446%. Double-cost return -7.9749%. Delayed return -11.5362%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. G=Σmax(r,0)，L=Σmax(−r,0)，分数 G/(G+L)。同窗对照按 M(W)；两臂均要求 G+L>0。有涨无跌时分数恰为 1，同分照常处理。此式与 G/L 单调等价，免去任选 ε 或给无负日资产无穷分。也满足 2×分数−1=Σr/Σ|r|，因此 U16 登记为既有有符号路径效率家族变体。它度量收益方向的一致程度，不能用来证明收益分布三阶偏度。旧实现用 63 日截面中位数或市场单元过滤；本项以 ETF 自身得分直接选一席。核满分并列、与裸涨幅的席位重合、少数大涨日贡献及双成本净差。若低噪路径只能降低振幅却无 C3 净增量，则复利改善假设失败。[旧路径效率](../../../../src/quant_research_signals/trend.py) · [市场单元过滤](../../../../src/quant_research_signals/trend_offensive_protection.py)

## 实际机制与账表

两臂在 13 个形成格中异选 13 格。异选区间候选、对照净损益分别为 -3947.97、-3844.59 元。全期候选相对毛利差 889.20 元，节省的佣金和滑点 -992.58 元，实际净利差 -103.38 元。候选年双边换手 16.752 倍，对照 12.961 倍。

与涨幅对照同席或共同持币 0 格。满分资产超过一只的形成格有 0 个。前三大上涨日占全部正日净损益 16.18%。

同期实盘、被动账户、压力情景及连续全段体检见[总报告](../../README.md)。
