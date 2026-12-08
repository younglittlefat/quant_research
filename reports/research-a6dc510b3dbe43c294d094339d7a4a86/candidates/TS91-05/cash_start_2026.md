# TS91-05 · cash_start_2026

Service run `c2e1f5416aca4a1bbe6bcfe02cd2de19`, archive `7742155a243e27fcd0ef6de434739e6267ee5eb695c8d1bd61a8556e5190099f`.

**公式**　每 40 会话，在 M(h)>ln(1.15) 且 M(60)>0 的截面按 M(h)×R²(h) 降序取两席，无合格者持币。

Net return -14.2453%. Instrument PnL in CNY {'159326.SZ': -855.8402910749901, '159502.SZ': 1086.3595687500074, '159509.SZ': 0.0, '159695.SZ': -1803.3248022999978, '513290.SH': 3289.2009934000043, '513310.SH': 0.0, '515880.SH': 3033.4508084999943, '561330.SH': 8213.069428200002, '589020.SH': -27208.262469774992}.

Maximum drawdown -39.8419%. Calendar-year PnL in CNY {2026: -14245.346764299975}.

Mean exposure 62.1200%, filled orders 13, fees 184.54 CNY, slippage 1509.61 CNY.

Direct control TS91-05-control net return -20.9901%. Double-cost return -15.5195%. Delayed return -13.8863%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. x=0,…,h，y(x)=ln P(t−h+x)，以常数项和 x 作 OLS；R²=[Σ(x−均值x)(y−均值y)]²/[Σ(x−均值x)² Σ(y−均值y)²]。h=120，C1 取 108、132。两个分母均须正且 h+1 个价格有效。control 把 R² 权重置为 1，保留有效掩码、强入场门和同一截面的原始 M(h) 分数。拟合度自身不辨方向，方向由正端点及近段涨幅控制。强入场门是共有配置，收益差只检验截面排序。若两臂几乎同选则缺功效；若有分歧但普通差未越 C3，或任一压力倒挂，则否定路径平滑度提供可交易增量。列两臂所选路径的 R²、端点涨幅和持仓贡献，检查是否只集中于单一赢家。
