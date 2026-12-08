# TS91-02 · cash_start_2022

Service run `8de42a5773584a7899acee6ad2cb4827`, archive `d9dd1481a629abb248e2301c2433adb5cf4d6469aeecbf0f3d7e6496f2935545`.

**公式**　每 20 会话，以 M(120)>ln(1.15) 且 M(60)>0 的 ETF 按 M(120) 入场三席；旧席在 M(120)>0 且 F(h)>0 时按 F(h) 优先续留，余席按同一入场分数补齐。

Net return -17.5030%. Instrument PnL in CNY {'159766.SZ': -3002.0638899999967, '159852.SZ': 209.80249920000267, '159864.SZ': -3178.608266149994, '159930.SZ': -1716.614173499994, '159980.SZ': -8965.068267099992, '159981.SZ': -334.87797394999916, '159985.SZ': 3261.9262419250044, '512810.SH': -6110.205615675, '513360.SH': 6398.090105000005, '515220.SH': 205.63446735000866, '516780.SH': -3745.798997499996, '516970.SH': -525.1996490249944}.

Maximum drawdown -30.4364%. Calendar-year PnL in CNY {2022: -17502.983519424946}.

Mean exposure 99.3091%, filled orders 42, fees 300.58 CNY, slippage 2184.51 CNY.

Direct control TS91-02-control net return -16.5085%. Double-cost return -19.6673%. Delayed return -7.0659%.

Continuous-account diagnostics C1=flagged, C2=observed, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. F(h)=Σ[V(s)sign(r(s))]/ΣV(s)，s=t−h+1,…,t，平日 sign=0。h=60，C1 为 54、66。两臂均要求完整 121 个 P、h 个 V 及 ΣV>0。control 仅移除续留优先，逐格按同一入场规则重选。失去优先权的旧席仍可按入场规则取得席位。共同长窗正趋势底线使净买压无法无限保留长窗亏损的头寸。三席保留父项的集中度，实际不足三席时仍有可能满仓。按两臂实际账拆出续留与由此被替换标的，在目标分歧开始至下一次目标形成之间按原股数归因毛损益、费用和现金；连续与早段分别汇总，执行延迟按实际成交归属。任一段续留毛利差 ≤0、早段未胜同格全池、或双成本净差倒挂，均不支持“跨期保住毛利”。
