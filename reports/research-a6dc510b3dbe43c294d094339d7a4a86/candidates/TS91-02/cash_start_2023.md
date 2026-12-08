# TS91-02 · cash_start_2023

Service run `1a01609ae3614721959d78598d45b6e9`, archive `e98b4d86319cdcaa61ac5eeb048baa0ecc3e8e399b4d4e85d76f5cafcaf1ed0f`.

**公式**　每 20 会话，以 M(120)>ln(1.15) 且 M(60)>0 的 ETF 按 M(120) 入场三席；旧席在 M(120)>0 且 F(h)>0 时按 F(h) 优先续留，余席按同一入场分数补齐。

Net return -2.8910%. Instrument PnL in CNY {'159869.SZ': -2601.313968399996, '159980.SZ': -584.0438992499953, '159985.SZ': -5692.952518324997, '513300.SH': 3403.4536617750023, '513360.SH': 1845.5821038749905, '515220.SH': -48.73189499999421, '516510.SH': 787.0106115250028}.

Maximum drawdown -25.5042%. Calendar-year PnL in CNY {2023: -2890.995903799986}.

Mean exposure 99.3859%, filled orders 25, fees 189.20 CNY, slippage 1287.70 CNY.

Direct control TS91-02-control net return -14.9671%. Double-cost return -4.1714%. Delayed return -4.3223%.

Continuous-account diagnostics C1=flagged, C2=observed, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. F(h)=Σ[V(s)sign(r(s))]/ΣV(s)，s=t−h+1,…,t，平日 sign=0。h=60，C1 为 54、66。两臂均要求完整 121 个 P、h 个 V 及 ΣV>0。control 仅移除续留优先，逐格按同一入场规则重选。失去优先权的旧席仍可按入场规则取得席位。共同长窗正趋势底线使净买压无法无限保留长窗亏损的头寸。三席保留父项的集中度，实际不足三席时仍有可能满仓。按两臂实际账拆出续留与由此被替换标的，在目标分歧开始至下一次目标形成之间按原股数归因毛损益、费用和现金；连续与早段分别汇总，执行延迟按实际成交归属。任一段续留毛利差 ≤0、早段未胜同格全池、或双成本净差倒挂，均不支持“跨期保住毛利”。
