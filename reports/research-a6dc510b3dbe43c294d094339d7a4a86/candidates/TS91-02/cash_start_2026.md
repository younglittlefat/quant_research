# TS91-02 · cash_start_2026

Service run `c2e1f5416aca4a1bbe6bcfe02cd2de19`, archive `7742155a243e27fcd0ef6de434739e6267ee5eb695c8d1bd61a8556e5190099f`.

**公式**　每 20 会话，以 M(120)>ln(1.15) 且 M(60)>0 的 ETF 按 M(120) 入场三席；旧席在 M(120)>0 且 F(h)>0 时按 F(h) 优先续留，余席按同一入场分数补齐。

Net return 10.7775%. Instrument PnL in CNY {'159501.SZ': 0.0, '159502.SZ': -250.48035389999723, '159509.SZ': 0.0, '159671.SZ': 1857.2142975750053, '512010.SH': 648.2274823750035, '513290.SH': 2900.3642814000023, '513310.SH': -6904.280390700002, '515880.SH': 16218.396086275001, '560780.SH': 497.13116800000626, '560860.SH': -1829.1243644749975, '588710.SH': 7794.491892325013, '588810.SH': -10154.42154}.

Maximum drawdown -36.7419%. Calendar-year PnL in CNY {2026: 10777.518558875036}.

Mean exposure 69.1250%, filled orders 24, fees 225.07 CNY, slippage 1713.71 CNY.

Direct control TS91-02-control net return 5.5308%. Double-cost return 9.0327%. Delayed return 11.2968%.

Continuous-account diagnostics C1=flagged, C2=observed, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. F(h)=Σ[V(s)sign(r(s))]/ΣV(s)，s=t−h+1,…,t，平日 sign=0。h=60，C1 为 54、66。两臂均要求完整 121 个 P、h 个 V 及 ΣV>0。control 仅移除续留优先，逐格按同一入场规则重选。失去优先权的旧席仍可按入场规则取得席位。共同长窗正趋势底线使净买压无法无限保留长窗亏损的头寸。三席保留父项的集中度，实际不足三席时仍有可能满仓。按两臂实际账拆出续留与由此被替换标的，在目标分歧开始至下一次目标形成之间按原股数归因毛损益、费用和现金；连续与早段分别汇总，执行延迟按实际成交归属。任一段续留毛利差 ≤0、早段未胜同格全池、或双成本净差倒挂，均不支持“跨期保住毛利”。
