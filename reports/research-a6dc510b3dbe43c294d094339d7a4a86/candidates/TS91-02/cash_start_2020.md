# TS91-02 · cash_start_2020

Service run `0ceebfd341534fb299888db6c6ec8b2b`, archive `bded5e9bbc1d373f3673f25eaac2ec7226f3c82cbebae12c5754ca036e78f339`.

**公式**　每 20 会话，以 M(120)>ln(1.15) 且 M(60)>0 的 ETF 按 M(120) 入场三席；旧席在 M(120)>0 且 F(h)>0 时按 F(h) 优先续留，余席按同一入场分数补齐。

Net return 85.7470%. Instrument PnL in CNY {'159949.SZ': 21678.683914200014, '159996.SZ': 1490.6408104999962, '512170.SH': 5544.561119999999, '512290.SH': 9003.175152025007, '512330.SH': 411.6150895500068, '512690.SH': 21571.9148388, '512760.SH': 11339.441428625007, '515700.SH': 14706.940009950004}.

Maximum drawdown -27.1577%. Calendar-year PnL in CNY {2020: 85746.97236365003}.

Mean exposure 99.3529%, filled orders 18, fees 188.40 CNY, slippage 1386.43 CNY.

Direct control TS91-02-control net return 85.5744%. Double-cost return 83.9512%. Delayed return 85.9879%.

Continuous-account diagnostics C1=flagged, C2=observed, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. F(h)=Σ[V(s)sign(r(s))]/ΣV(s)，s=t−h+1,…,t，平日 sign=0。h=60，C1 为 54、66。两臂均要求完整 121 个 P、h 个 V 及 ΣV>0。control 仅移除续留优先，逐格按同一入场规则重选。失去优先权的旧席仍可按入场规则取得席位。共同长窗正趋势底线使净买压无法无限保留长窗亏损的头寸。三席保留父项的集中度，实际不足三席时仍有可能满仓。按两臂实际账拆出续留与由此被替换标的，在目标分歧开始至下一次目标形成之间按原股数归因毛损益、费用和现金；连续与早段分别汇总，执行延迟按实际成交归属。任一段续留毛利差 ≤0、早段未胜同格全池、或双成本净差倒挂，均不支持“跨期保住毛利”。
