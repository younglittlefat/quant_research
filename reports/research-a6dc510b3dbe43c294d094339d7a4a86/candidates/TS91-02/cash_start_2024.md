# TS91-02 · cash_start_2024

Service run `97a8ddfc740b446bae6d67fe6a580b17`, archive `33c6f7efaa09425db55e246dcf1887caf95f45d92aaad526841e59b18dff2c6f`.

**公式**　每 20 会话，以 M(120)>ln(1.15) 且 M(60)>0 的 ETF 按 M(120) 入场三席；旧席在 M(120)>0 且 F(h)>0 时按 F(h) 优先续留，余席按同一入场分数补齐。

Net return -2.6787%. Instrument PnL in CNY {'159509.SZ': 5492.750969100013, '159866.SZ': -3258.3849873750014, '159994.SZ': -3230.376865800001, '513090.SH': -1096.7497492999996, '513520.SH': -3376.8853499500005, '513730.SH': 3801.4645864500053, '515220.SH': 3508.1854874500077, '516860.SH': -1862.2284330000007, '517520.SH': -1169.6171067499981, '588200.SH': -1486.8160700250003}.

Maximum drawdown -19.9570%. Calendar-year PnL in CNY {2024: -2678.6575191999764}.

Mean exposure 84.4374%, filled orders 23, fees 200.71 CNY, slippage 1499.55 CNY.

Direct control TS91-02-control net return -10.8202%. Double-cost return -4.0940%. Delayed return 3.1709%.

Continuous-account diagnostics C1=flagged, C2=observed, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. F(h)=Σ[V(s)sign(r(s))]/ΣV(s)，s=t−h+1,…,t，平日 sign=0。h=60，C1 为 54、66。两臂均要求完整 121 个 P、h 个 V 及 ΣV>0。control 仅移除续留优先，逐格按同一入场规则重选。失去优先权的旧席仍可按入场规则取得席位。共同长窗正趋势底线使净买压无法无限保留长窗亏损的头寸。三席保留父项的集中度，实际不足三席时仍有可能满仓。按两臂实际账拆出续留与由此被替换标的，在目标分歧开始至下一次目标形成之间按原股数归因毛损益、费用和现金；连续与早段分别汇总，执行延迟按实际成交归属。任一段续留毛利差 ≤0、早段未胜同格全池、或双成本净差倒挂，均不支持“跨期保住毛利”。
