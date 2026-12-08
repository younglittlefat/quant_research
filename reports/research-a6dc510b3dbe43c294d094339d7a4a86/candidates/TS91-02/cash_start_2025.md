# TS91-02 · cash_start_2025

Service run `890b52cf2c4443ea99b98a285cedac39`, archive `ba5846f233e84fe9ca2a7ebbfd5f569ca71d3ba52bedc8a7de4b1fa54fe02f2a`.

**公式**　每 20 会话，以 M(120)>ln(1.15) 且 M(60)>0 的 ETF 按 M(120) 入场三席；旧席在 M(120)>0 且 F(h)>0 时按 F(h) 优先续留，余席按同一入场分数补齐。

Net return 21.7859%. Instrument PnL in CNY {'159546.SZ': -1082.2886732000002, '159567.SZ': 14444.202508300003, '159671.SZ': 1513.1707500000086, '159751.SZ': 5502.031285000004, '513090.SH': -4365.49045187498, '515880.SH': 4593.9008810500045, '516860.SH': -2950.582720049995, '518850.SH': 3708.5473869500092, '561910.SH': 422.41940420000435}.

Maximum drawdown -23.0636%. Calendar-year PnL in CNY {2025: 21785.910370375055}.

Mean exposure 99.4132%, filled orders 24, fees 223.28 CNY, slippage 1705.50 CNY.

Direct control TS91-02-control net return 34.1224%. Double-cost return 19.6977%. Delayed return 25.1896%.

Continuous-account diagnostics C1=flagged, C2=observed, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. F(h)=Σ[V(s)sign(r(s))]/ΣV(s)，s=t−h+1,…,t，平日 sign=0。h=60，C1 为 54、66。两臂均要求完整 121 个 P、h 个 V 及 ΣV>0。control 仅移除续留优先，逐格按同一入场规则重选。失去优先权的旧席仍可按入场规则取得席位。共同长窗正趋势底线使净买压无法无限保留长窗亏损的头寸。三席保留父项的集中度，实际不足三席时仍有可能满仓。按两臂实际账拆出续留与由此被替换标的，在目标分歧开始至下一次目标形成之间按原股数归因毛损益、费用和现金；连续与早段分别汇总，执行延迟按实际成交归属。任一段续留毛利差 ≤0、早段未胜同格全池、或双成本净差倒挂，均不支持“跨期保住毛利”。
