# TS91-02 · cash_start_2021

Service run `e3bd0c7cd847419eaf3f5264b34920ff`, archive `1968232e318b106b2c3967adaf5041c34bae8210ea2b85ecebd1f71cb40a7393`.

**公式**　每 20 会话，以 M(120)>ln(1.15) 且 M(60)>0 的 ETF 按 M(120) 入场三席；旧席在 M(120)>0 且 F(h)>0 时按 F(h) 优先续留，余席按同一入场分数补齐。

Net return 6.8213%. Instrument PnL in CNY {'159863.SZ': 1925.2156625625048, '159967.SZ': 449.4786668750007, '510410.SH': 3463.3683189000017, '512400.SH': -785.3640439750027, '512670.SH': -9212.338148999996, '512690.SH': 2741.165799500006, '512810.SH': 175.28454450000527, '515210.SH': 1515.3461483000003, '515220.SH': 5916.5098207000065, '515700.SH': 3141.6408428000013, '516150.SH': -2509.04359524999}.

Maximum drawdown -27.2837%. Calendar-year PnL in CNY {2021: 6821.2640159125385}.

Mean exposure 99.4378%, filled orders 28, fees 230.56 CNY, slippage 1678.62 CNY.

Direct control TS91-02-control net return -2.8780%. Double-cost return 4.9997%. Delayed return 2.8393%.

Continuous-account diagnostics C1=flagged, C2=observed, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. F(h)=Σ[V(s)sign(r(s))]/ΣV(s)，s=t−h+1,…,t，平日 sign=0。h=60，C1 为 54、66。两臂均要求完整 121 个 P、h 个 V 及 ΣV>0。control 仅移除续留优先，逐格按同一入场规则重选。失去优先权的旧席仍可按入场规则取得席位。共同长窗正趋势底线使净买压无法无限保留长窗亏损的头寸。三席保留父项的集中度，实际不足三席时仍有可能满仓。按两臂实际账拆出续留与由此被替换标的，在目标分歧开始至下一次目标形成之间按原股数归因毛损益、费用和现金；连续与早段分别汇总，执行延迟按实际成交归属。任一段续留毛利差 ≤0、早段未胜同格全池、或双成本净差倒挂，均不支持“跨期保住毛利”。
